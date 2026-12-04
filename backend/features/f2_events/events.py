"""F2 — event intelligence and notifications.

Two stages, kept apart so that every persona sees the same facts:

1. Detection (persona-independent). `EventLog.at(tl, position)` keeps one reducer state per match and advances it
   incrementally, recording the factual events each replay event reveals: lifecycle (start, innings, phases, final
   over, result), involvement (batter arrival, opening over, bowler introduction and return, quota), wickets with
   their recorded fielders, batting and bowling milestones, partnerships and exceptional overs. An event at position
   p is derived only from replay events 0..p; seeking backwards rebuilds the state and keeps the (prefix-identical)
   event list. Situations (KI-037) are tracked in the same pass from the M4 trigger observations
   (`features.triggers.observe`, no historical queries): each has a stable id and a lifecycle (new, materially
   changed, ended), so an ongoing situation is reported once, a material change (required-rate band, escalation)
   is reported again only after a cooldown, and a situation that starts and ends inside a skipped interval is still
   recorded because detection runs on every replay event.
2. Decision (per persona). `decide_all()` rates match significance (routine / notable / important / critical) and
   user relevance (low / general / indirect / direct) separately, chooses notify / feed / record under the alert
   mode and explicit event preferences, and holds back routine and notable alerts that follow a recent alert
   (cooldown; important and critical events are never held back). `notifications()` groups the events revealed in
   (since, position] by delivery, and consolidates them into one notification when the replay jumped or played fast.

The backend keeps no persona history: the browser holds `since` (last notified position) and the delivered ids.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass, field

from features.triggers import observe
from shared.cricket.config import balls_to_overs_display
from shared.cricket.conventions import run_rate
from shared.cricket.state import MatchState
from shared.history.matching import context_from_state

SIGNIFICANCE = ("routine", "notable", "important", "critical")
RELEVANCE = ("low", "general", "indirect", "direct")

# ---- policy (provisional, uncalibrated; FEED_POLICY_VERSION in f5_feed covers F2 and F5) ------------------------
FORMAT_EVENTS = {
    # rrr_step / rrr_demanding / rrr_severe: required-rate bands for chase situations (runs per over);
    # cooldown_balls: legal balls before a changed situation or a routine/notable alert may interrupt again.
    "t20": dict(big_over=18, huge_over=24, late_wicket_balls=12, rrr_step=2.0, rrr_demanding=9.0, rrr_severe=12.0,
                cooldown_balls=12),
    "odi": dict(big_over=15, huge_over=20, late_wicket_balls=30, rrr_step=1.0, rrr_demanding=7.0, rrr_severe=8.5,
                cooldown_balls=30),
}
BATTING_MILESTONES = {50: "important", 100: "critical", 150: "critical", 200: "critical"}
APPROACHING = 5                       # "approaching 50" from 45, "approaching 100" from 95
BOWLING_MILESTONES = {3: "important", 4: "important", 5: "critical", 6: "critical"}
PARTNERSHIP_MILESTONES = {50: "notable", 100: "important", 150: "important", 200: "critical"}
MILESTONE_TYPES = frozenset({"batting_milestone", "bowling_milestone"})
PLAYER_LEVEL = frozenset({"batter_arrival", "opening_over", "bowler_introduction", "bowler_return", "quota_complete",
                          "approaching_milestone", "batting_milestone", "bowling_milestone", "substitution"})
# Trigger categories reported as situations (the final over is already a factual F2 event).
SITUATION_CATEGORIES = frozenset({"match.chase", "match.progression.wicket_cluster", "match.progression.rapid_scoring",
                                  "match.progression.scoring_restriction", "player.bowling.pressure"})
# Balanced mode (M6-V, KI-038): contextual follow-ups need direct relevance; repeated involvement stays in Detailed
BALANCED_DIRECT_ONLY = frozenset({"situation", "wicket_over"})
BALANCED_TRACKED_SKIP = frozenset({"quota_complete", "approaching_milestone", "bowler_return"})
MAX_INDIVIDUAL_NOTIFICATIONS = 3      # more notification groups than this in one interval are consolidated
CONSOLIDATED_ITEMS = 5                # lower-ranked items beyond this are counted; important+ items are always listed
CONSOLIDATED_MAX_ITEMS = 12
EVENT_LOG_MATCHES = 32                # bounded: per-match reducer state + event list


# ============================================================================================================
# 1. Detection
# ============================================================================================================
@dataclass
class _Log:
    state: MatchState
    pos: int = -1                     # position the state is at
    detected: int = -1                # last position whose events are recorded
    events: list[dict] = field(default_factory=list)
    situations: dict = field(default_factory=dict)   # situation tracker; always at `detected`
    lock: threading.Lock = field(default_factory=threading.Lock)

    def advance(self, tl, position: int) -> None:
        if position < self.pos:       # seek back: rebuild the state; recorded events are prefix-identical, keep them
            self.state, self.pos = MatchState(tl.data), -1
        for p in range(self.pos + 1, position + 1):
            ev = tl.events[p]
            if p > self.detected:
                self.events += _detect(self.state, tl, p, ev, self.situations)
                self.detected = p
            else:
                self.state.apply(ev)
            self.pos = p


class EventLog:
    """Bounded per-match event detection. `at()` yields the reducer state at the cursor and the events up to it; the
    match lock is held while the caller reads the state."""

    def __init__(self, max_matches: int = EVENT_LOG_MATCHES):
        self._logs: OrderedDict[str, _Log] = OrderedDict()
        self._lock = threading.Lock()
        self.max_matches = max_matches

    @contextmanager
    def at(self, tl, position: int):
        mid = tl.data.match["match_id"]
        with self._lock:
            log = self._logs.get(mid)
            if log is None:
                log = self._logs[mid] = _Log(MatchState(tl.data))
                while len(self._logs) > self.max_matches:
                    self._logs.popitem(last=False)
            self._logs.move_to_end(mid)
        with log.lock:
            log.advance(tl, position)
            yield log.state, [e for e in log.events if e["position"] <= position]


def detect_all(tl, position: int) -> list[dict]:
    """Uncached detection from a fresh state (used by tests to prove prefix determinism)."""
    st, out, sits = MatchState(tl.data), [], {}
    for p in range(position + 1):
        out += _detect(st, tl, p, tl.events[p], sits)
    return out


def _detect(st: MatchState, tl, p: int, ev, sits: dict) -> list[dict]:
    """Apply one replay event and return the factual events and situation changes it reveals."""
    pre = _before(st, tl, ev)
    st.apply(ev)
    out: list[dict] = []

    def add(typ, sig, text, players=(), teams=(), key="", title=None):
        out.append(_event(st, p, ev, typ, sig, text, players, teams, key, title))

    m, i = tl.data.match, st.cur
    if ev.kind == "start":
        t = m["team_names"]
        toss = (f" {t.get(m['toss_winner_team_id'])} won the toss and chose to {m['toss_decision']}."
                if m["toss_winner_team_id"] else "")
        starters = [pid for pid, r in st.roster.items() if r["inferred_starter"]]
        add("match_start", "notable", f"{t[m['team1_id']]} v {t[m['team2_id']]} at {m['venue_source_name']}.{toss} "
            "Playing XIs inferred from the source.", starters, [m["team1_id"], m["team2_id"]],
            title=f"{t[m['team1_id']]} v {t[m['team2_id']]} begins")
    elif ev.kind == "innings_start":
        target = f", target {i.target_runs}" if i.target_runs is not None else ""
        add("innings_start", "notable", f"Innings {i.number}: {_tn(m, i.batting_team_id)} batting{target}.",
            teams=[i.batting_team_id, i.bowling_team_id])
    elif ev.kind == "stage":
        _stage_events(st, tl, ev, pre, add)
    elif ev.kind == "delivery":
        _delivery_events(st, tl, ev, pre, add)
    elif ev.kind == "innings_end":
        text = next((n["text"] for n in st.notes if n["type"] == "innings_end"), f"Innings {i.number} closes.")
        add("innings_end", "important", text, teams=[i.batting_team_id, i.bowling_team_id],
            title=f"{_tn(m, i.batting_team_id)} {i.runs}/{i.wickets}: innings {i.number} closed")
    elif ev.kind == "end":
        r = st.result or {}
        add("result", "critical", f"Result: {r.get('text', 'recorded')}.",
            [p["player_id"] for p in r.get("player_of_match", [])], [m["team1_id"], m["team2_id"]])
    if ev.kind in ("stage", "delivery", "innings_start", "innings_end", "end"):
        out += _situations(st, tl, p, ev, sits)
    return out


def _before(st: MatchState, tl, ev) -> dict:
    i = st.cur
    if ev.kind == "stage":
        return {"over": None if i is None else i.current_over}
    if ev.kind != "delivery":
        return {}
    d = tl.data.deliveries[ev.innings][ev.seq - 1]
    b, bw, p = i.batters.get(d["batter_id"]), i.bowlers.get(d["bowler_id"]), i.partnership
    return {"bat_runs": b.runs if b else 0, "bowl_wkts": bw.wickets if bw else 0, "part_runs": p["runs"] if p else 0}


def _stage_events(st, tl, ev, pre, add) -> None:
    i, m = st.cur, tl.data.match
    for n in st.notes:
        pid = n.get("player_id")
        if n["type"] == "new_batter":
            add("batter_arrival", "routine", n["text"], [pid], [i.batting_team_id], pid)
        elif n["type"] == "first_over":
            opening = ev.over_index == 0
            add("opening_over" if opening else "bowler_introduction", "notable" if opening else "routine",
                f"{st.name(pid)} opens the bowling." if opening else n["text"], [pid], [i.bowling_team_id], pid)
        elif n["type"] == "new_spell":
            add("bowler_return", "routine", n["text"], [pid], [i.bowling_team_id], pid)
        elif n["type"] == "substitution":
            add("substitution", "notable", n["text"], [x for x in (n["player_in"], n["player_out"]) if x],
                [n["team_id"]], n["player_in"] or "")
    if pre["over"] == ev.over_index:
        return
    ph, prev = st.cfg.phase_for_over(ev.over_index), None if pre["over"] is None else st.cfg.phase_for_over(pre["over"])
    if ph and prev and ph.key != prev.key:
        add("phase_change", "routine", f"{ph.key.capitalize()} phase ({ph.label.lower()}) begins: "
            f"{_tn(m, i.batting_team_id)} {i.runs}/{i.wickets}.", teams=[i.batting_team_id, i.bowling_team_id], key=ph.key)
    if ev.over_index == i.max_legal_balls // st.bpo - 1:
        chasing = i.target_runs is not None and i.runs < i.target_runs
        need = (f": {i.target_runs - i.runs} needed from {i.max_legal_balls - i.legal_balls} balls" if chasing
                else f" of innings {i.number}")
        add("final_over", "important" if chasing else "notable", f"Final over{need}, {st.name(i.bowler)} to bowl.",
            [i.bowler], [i.batting_team_id, i.bowling_team_id],
            title=f"Final over: {i.target_runs - i.runs} needed" if chasing else f"Final over of innings {i.number}")


def _delivery_events(st, tl, ev, pre, add) -> None:
    i, d, cfg = st.cur, st.last_delivery, FORMAT_EVENTS[tl.data.match["format"]]
    bat, bowl = d["batter_id"], d["bowler_id"]
    teams = [i.batting_team_id, i.bowling_team_id]
    late = i.target_runs is not None and i.max_legal_balls - i.legal_balls <= cfg["late_wicket_balls"]
    for w in d["wickets"]:
        if w["is_batter_dismissal"]:
            text = next((n["text"] for n in st.notes if n["type"] == "wicket" and n["player_id"] == w["player_id"]), "")
            who = [w["player_id"], *([w["bowler_id"]] if w["bowler_id"] else []), *w["fielder_ids"]]
            out_b = i.batters.get(w["player_id"])
            add("wicket", "critical" if late else "important", text, who, teams, w["player_id"],
                title=f"Wicket: {st.name(w['player_id'])}" + (f" {out_b.runs} ({out_b.balls})" if out_b else "")
                + f", {i.runs}/{i.wickets}")
    b = i.batters[bat]
    crossed = [m for m in BATTING_MILESTONES if pre["bat_runs"] < m <= b.runs]
    if crossed:
        add("batting_milestone", BATTING_MILESTONES[crossed[-1]],
            f"{st.name(bat)} reaches {crossed[-1]} ({b.runs} off {b.balls}).", [bat], [i.batting_team_id], str(crossed[-1]))
    else:
        near = [m for m in (50, 100) if pre["bat_runs"] < m - APPROACHING <= b.runs < m]
        if near:
            add("approaching_milestone", "notable", f"{st.name(bat)} moves to {b.runs}, approaching {near[0]}.",
                [bat], [i.batting_team_id], str(near[0]))
    bw = i.bowlers[bowl]
    if bw.wickets > pre["bowl_wkts"] and bw.wickets in BOWLING_MILESTONES:
        add("bowling_milestone", BOWLING_MILESTONES[bw.wickets], f"{st.name(bowl)} takes wicket number {bw.wickets}: "
            f"{_figures(st, bw)}.", [bowl], [i.bowling_team_id], str(bw.wickets))
    p = i.partnership
    crossed = [m for m in PARTNERSHIP_MILESTONES if pre["part_runs"] < m <= p["runs"]]
    if crossed:
        a, c = p["batters"]
        add("partnership", PARTNERSHIP_MILESTONES[crossed[-1]], f"{st.name(a)} and {st.name(c)}: {p['runs']}-run "
            f"partnership ({p['legal_balls']} balls).", [a, c], [i.batting_team_id], f"{p['wicket']}:{crossed[-1]}")
    ov = i.overs[d["over_index"]]
    if d["legal"] and ov["legal_balls"] == st.bpo:
        if ov["runs"] >= cfg["big_over"]:
            add("big_over", "important" if ov["runs"] >= cfg["huge_over"] else "notable",
                f"{ov['runs']} runs from over {d['over_index'] + 1}, bowled by {st.name(ov['bowler_id'])}.",
                [ov["bowler_id"]], teams, str(d["over_index"]))
        if ov["wickets"] >= 2:
            add("wicket_over", "important", f"{ov['wickets']} wickets in over {d['over_index'] + 1} "
                f"({st.name(ov['bowler_id'])}).", [ov["bowler_id"]], teams, str(d["over_index"]))
    if d["legal"] and bw.legal_balls == st.cfg.bowler_quota_balls:
        add("quota_complete", "routine", f"{st.name(bowl)} completes their quota: {_figures(st, bw)}.", [bowl],
            [i.bowling_team_id], bowl)


TITLE_CHARS = 70


def _event(st, p, ev, typ, sig, text, players, teams, key, title=None) -> dict:
    i = st.cur
    title = title or (text if len(text) <= TITLE_CHARS else text[: TITLE_CHARS - 1].rstrip() + "…")
    return {"id": f"{ev.id}:{typ}" + (f":{key}" if key else ""), "position": p, "event_id": ev.id,
            "innings": None if i is None else i.number, "type": typ, "significance": sig, "title": title, "text": text,
            "player_ids": list(dict.fromkeys(x for x in players if x)), "team_ids": list(teams),
            "balls": None if i is None else i.legal_balls,
            "score": None if i is None else f"{i.runs}/{i.wickets} ({balls_to_overs_display(i.legal_balls, st.bpo)} ov)"}


def _tn(m: dict, tid: str) -> str:
    return m["team_names"].get(tid, tid)


def _figures(st, bw) -> str:
    return f"{bw.wickets}/{bw.runs} from {balls_to_overs_display(bw.legal_balls, st.bpo)} overs"


# ---- situations (KI-037): stable ids, lifecycle, materiality and cooldown ------------------------------------
def _situations(st: MatchState, tl, p: int, ev, sits: dict) -> list[dict]:
    """Situation changes revealed by one replay event. `sits` maps a situation key (the M4 trigger group key) to its
    tracker: active flag, the material state last reported, its significance and the legal balls at that report.

      new       first time the situation holds in a reportable form
      changed   a material change (band or escalation) after the cooldown, or any escalation of significance
      ended     the situation no longer holds after being reported (recorded for catch-up, never notified)
    An unchanged ongoing situation produces nothing, however many deliveries pass."""
    fmt = tl.data.match["format"]
    cfg = FORMAT_EVENTS[fmt]
    i = st.cur
    seen = {}
    if i is not None and not i.closed and st.status == "in_progress":
        ctx = context_from_state(tl, st)
        for key, ob in observe(st, ctx, set()).items():
            if ob.category in SITUATION_CATEGORIES:
                view = _situation_view(st, tl, key, ob.category, ob.snap(), cfg)
                if view:
                    seen[key] = view
    out = []
    balls = sum(x.legal_balls for x in st.innings)
    for key, v in seen.items():
        t = sits.setdefault(key, {"active": False, "reported": None, "sig": -1, "balls": None, "n": 0, "open": False})
        sig = SIGNIFICANCE.index(v["significance"])
        if not t["active"] and t.get("ended") and balls - t["balls"] >= cfg["cooldown_balls"]:
            t["reported"] = None                              # an episodic situation recurs: a new episode
        if t["reported"] is None:
            phase = "new" if v["band"] > 0 else None          # a chase that is not demanding is not a situation yet
        elif v["band"] != t["reported"] and (sig > t["sig"] or balls - t["balls"] >= cfg["cooldown_balls"]):
            phase = "changed"                                 # also covers a restart (next over) with a new band
        else:
            phase = None                                      # unchanged, or a change inside the cooldown
        t["active"] = True
        if phase:
            t.update(reported=v["band"], sig=sig, balls=balls, n=t["n"] + 1, open=True, ended=False)
            out.append(_situation_event(st, p, ev, key, t["n"], phase, v))
    for key, t in sits.items():
        if t["active"] and key not in seen:
            t["active"] = False
            if t["open"] and t["reported"] and t.get("ended_title"):   # pressure pauses between overs: no end record
                t.update(open=False, ended=True)
                t["n"] += 1
                out.append(_situation_event(st, p, ev, key, t["n"], "ended",
                                            {"significance": "routine", "subject": t.get("subject", "team"),
                                             "title": t.get("ended_title", "Situation ended"),
                                             "text": t.get("ended_title", "Situation ended") + ".",
                                             "players": t.get("players", []), "teams": t.get("teams", [])}))
    for key, v in seen.items():
        sits[key].update(subject=v["subject"], ended_title=v["ended_title"], players=v["players"], teams=v["teams"])
    return out


def _situation_view(st, tl, key: str, category: str, snap: dict, cfg: dict) -> dict | None:
    """Reportable form of one situation: material band (None = not reportable), significance and short wording."""
    i, m = st.cur, tl.data.match
    teams = [i.batting_team_id, i.bowling_team_id]
    bat = _tn(m, i.batting_team_id)
    base = {"subject": "team", "players": [], "teams": teams}
    if category in ("match.chase", "player.bowling.pressure"):
        rrr = snap.get("rrr")
        if rrr is None:
            return None
        band = int(rrr // cfg["rrr_step"]) if rrr >= cfg["rrr_demanding"] else 0
        need = f"{snap['runs_required']} needed from {snap['balls_remaining']} balls (required rate {rrr:.2f})"
        if category == "match.chase":
            sig = "important" if rrr >= cfg["rrr_severe"] else "notable"
            title = f"{bat} chase: {need}" if band else f"{bat} chase back within reach: {need}"
            return {**base, "band": band, "significance": sig if band else "notable", "title": title,
                    "text": f"{title}, {10 - snap['wickets']} wickets in hand.",
                    "ended_title": f"{bat} chase situation closed"}
        if not band:
            return None
        w = key.split(":")[2]
        # player-centric: the chase situation carries the match-level importance; this reaches the bowler's followers
        return {**base, "subject": "player", "players": [w], "teams": [i.bowling_team_id], "band": band,
                "significance": "notable",
                "title": f"{st.name(w)} bowling under pressure: {need}",
                "text": f"{st.name(w)} bowls with {need}.", "ended_title": None}
    win, k = snap["window"], snap["checkpoint_over"]
    span = f"overs {snap['from_over']}–{k}"
    if category == "match.progression.wicket_cluster":
        title = f"{bat} lose {win['wickets']} wickets in {span}"
        return {**base, "band": 1, "significance": "important", "title": title,
                "text": f"{title} ({win['runs']} runs in the window).", "ended_title": f"{bat} wicket cluster ends"}
    rate = run_rate(win["runs"], win["balls"], st.bpo)
    before = snap["before_rr"]
    kind = "Scoring surge" if category.endswith("rapid_scoring") else "Scoring slows"
    title = f"{kind}: {bat} {win['runs']} runs in {span}"
    return {**base, "band": 1, "significance": "notable", "title": title,
            "text": f"{title} ({rate:.2f} per over, {before:.2f} before).", "ended_title": f"{kind} for {bat} ends"}


def _situation_event(st, p, ev, key: str, n: int, phase: str, v: dict) -> dict:
    e = _event(st, p, ev, "situation", v["significance"], v["text"], v["players"], v["teams"], f"{key}:{n}", v["title"])
    return {**e, "situation_id": key, "lifecycle": phase, "subject": v["subject"]}


# ============================================================================================================
# 2. Decision (per persona)
# ============================================================================================================
def decide_all(events: list[dict], ctx, fmt: str) -> list[dict]:
    """Decide every event revealed so far, in order, for one persona. Deterministic in (events, preferences), so the
    cooldown gives the same answer on every request: a routine or notable alert that follows another delivered
    routine or notable alert of the same innings within the cooldown is held back (still in the feed and catch-up).
    Important and critical events, explicit event alerts and tracked-player involvement are never held back."""
    cooldown = FORMAT_EVENTS[fmt]["cooldown_balls"]
    last: dict = {}
    out = []
    for e in sorted(events, key=lambda x: (x["position"], x["id"])):
        d = decide(e, ctx)
        quiet = SIGNIFICANCE.index(d["significance"]) <= 1 and not d["tracked"] and d["notify_reason"].endswith("mode")
        if d["notify"] and quiet and e.get("balls") is not None:
            prev = last.get(e["innings"])
            if prev is not None and e["balls"] - prev < cooldown:
                d = {**d, "notify": False, "notify_reason": "Held back: a recent alert covers this period"}
            else:
                last[e["innings"]] = e["balls"]
        out.append(d)
    return out


def decide(e: dict, ctx) -> dict:
    """Separate match significance from user relevance, then choose notify / feed / record (F2.5, F2.6)."""
    sig = SIGNIFICANCE.index(e["significance"])
    team_level = e["type"] not in PLAYER_LEVEL and e.get("subject") != "player"
    rel_name, reasons = ctx.relevance(e["player_ids"], e["team_ids"], team_level=team_level)
    if rel_name == "low" and (sig >= 2 or e["type"] in ("match_start", "innings_start")):
        rel_name, reasons = "general", ["Major match event"]
    rel = RELEVANCE.index(rel_name)
    tracked = any(p in ctx.tracked for p in e["player_ids"])
    explicit = ctx.event_alerts.get(e["type"])
    if ctx.alerts == "silent":
        notify, why = False, "Silent: no interruptions (the feed still updates)"
    elif e.get("lifecycle") == "ended":
        notify, why = False, "Situation ended (kept for catch-up)"
    elif explicit is not None:
        notify, why = explicit, f"You turned {e['type'].replace('_', ' ')} alerts {'on' if explicit else 'off'}"
    else:
        notify, why = _mode_allows(ctx.alerts, e["type"], sig, rel, tracked), f"{ctx.alerts.capitalize()} alert mode"
    return {**e, "relevance": rel_name, "reasons": reasons, "tracked": tracked, "notify": notify, "notify_reason": why,
            "feed": sig >= 1 or rel >= 2, "record": True}


def _mode_allows(mode: str, typ: str, sig: int, rel: int, tracked: bool) -> bool:
    """Minimal: the result, critical moments that involve the persona, and a tracked player's wicket or milestone.
    Balanced (M6-V): plus every critical event; important events of indirect or direct relevance, except contextual
    follow-ups (situations, multi-wicket overs) that need direct relevance (a followed team or tracked player); and
    tracked-player involvement except repeated spells, approaching milestones and quota completion.
    Detailed: plus every important event, notable events of indirect or direct relevance and every tracked-player
    event. Routine events reach a persona only through tracked involvement."""
    minimal = typ == "result" or (sig == 3 and rel >= 2) or (sig >= 2 and tracked and typ in MILESTONE_TYPES | {"wicket"})
    if mode == "minimal":
        return minimal
    balanced = (minimal or sig == 3 or (sig >= 2 and rel >= 2 and typ not in BALANCED_DIRECT_ONLY)
                or (sig >= 2 and rel == 3) or (tracked and typ not in BALANCED_TRACKED_SKIP))
    if mode == "balanced":
        return balanced
    return balanced or sig >= 2 or (sig >= 1 and rel >= 2) or tracked


def notifications(decided: list[dict], since: int, position: int) -> list[dict]:
    """Notifications for events revealed in (since, position]: grouped by delivery, deduplicated by event id, and
    consolidated into one when more groups arrive at once than MAX_INDIVIDUAL_NOTIFICATIONS (fast play, seek)."""
    seen, groups = set(), OrderedDict()
    for e in sorted(decided, key=lambda x: (x["position"], x["id"])):
        if e["notify"] and since < e["position"] <= position and e["id"] not in seen:
            seen.add(e["id"])
            groups.setdefault(e["position"], []).append(e)
    if not groups:
        return []
    if len(groups) > MAX_INDIVIDUAL_NOTIFICATIONS:
        items = [e for g in groups.values() for e in g]
        ranked = sorted(items, key=_rank, reverse=True)
        keep = max(CONSOLIDATED_ITEMS, sum(SIGNIFICANCE.index(e["significance"]) >= 2 for e in items))
        top = ranked[:min(keep, CONSOLIDATED_MAX_ITEMS)]
        top.sort(key=lambda x: x["position"])
        return [{"id": f"consolidated:{since}:{position}", "consolidated": True, "position": position,
                 "significance": max((e["significance"] for e in items), key=SIGNIFICANCE.index),
                 "title": f"{len(items)} updates while the replay moved on",
                 "why": "Several alerts arrived at once (fast playback or a jump), so they are combined.",
                 "items": [_item(e) for e in top], "more": len(items) - len(top)}]
    out = []
    for pos, g in groups.items():
        g.sort(key=_rank, reverse=True)
        lead = g[0]
        out.append({"id": f"n:{lead['id']}", "consolidated": False, "position": pos,
                    "significance": lead["significance"], "title": lead.get("title") or lead["text"],
                    "why": "; ".join(dict.fromkeys([*lead["reasons"], lead["notify_reason"]])),
                    "items": [_item(e) for e in g], "more": 0})
    return out


def _rank(e: dict) -> tuple:
    return SIGNIFICANCE.index(e["significance"]), RELEVANCE.index(e["relevance"]), e["position"]


def _item(e: dict) -> dict:
    return {k: e.get(k) for k in ("id", "position", "event_id", "type", "significance", "relevance", "title", "text",
                                  "score")}
