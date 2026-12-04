"""F2 — event intelligence and notifications.

Two stages, kept apart so that every persona sees the same facts:

1. Detection (persona-independent). `EventLog.at(tl, position)` keeps one reducer state per match and advances it
   incrementally, recording the factual events each replay event reveals: lifecycle (start, innings, phases, final
   over, result), involvement (batter arrival, opening over, bowler introduction and return, quota), wickets with
   their recorded fielders, batting and bowling milestones, partnerships and exceptional overs. An event at position
   p is derived only from replay events 0..p; seeking backwards rebuilds the state and keeps the (prefix-identical)
   event list. F3/F4 significance enters through `situations()`: newly triggered high-significance candidates.
2. Decision (per persona). `decide()` rates match significance (routine / notable / important / critical) and user
   relevance (low / general / indirect / direct) separately, then chooses notify / feed / record under the alert
   mode and explicit event preferences. `notifications()` groups the events revealed in (since, position] by
   delivery, and consolidates them into one notification when the replay jumped or played fast.

The backend keeps no persona history: the browser holds `since` (last notified position) and the delivered ids.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass, field

from shared.cricket.config import balls_to_overs_display
from shared.cricket.state import MatchState

SIGNIFICANCE = ("routine", "notable", "important", "critical")
RELEVANCE = ("low", "general", "indirect", "direct")

# ---- policy (provisional, uncalibrated; FEED_POLICY_VERSION in f5_feed covers F2 and F5) ------------------------
FORMAT_EVENTS = {
    "t20": dict(big_over=18, huge_over=24, late_wicket_balls=12),
    "odi": dict(big_over=15, huge_over=20, late_wicket_balls=30),
}
BATTING_MILESTONES = {50: "important", 100: "critical", 150: "critical", 200: "critical"}
APPROACHING = 5                       # "approaching 50" from 45, "approaching 100" from 95
BOWLING_MILESTONES = {3: "important", 4: "important", 5: "critical", 6: "critical"}
PARTNERSHIP_MILESTONES = {50: "notable", 100: "important", 150: "important", 200: "critical"}
MILESTONE_TYPES = frozenset({"batting_milestone", "bowling_milestone"})
PLAYER_LEVEL = frozenset({"batter_arrival", "opening_over", "bowler_introduction", "bowler_return", "quota_complete",
                          "approaching_milestone", "batting_milestone", "bowling_milestone", "substitution"})
SITUATION_CATEGORIES = {"match.final_over": "critical", "match.progression.wicket_cluster": "important",
                        "match.chase": "important", "player.bowling.pressure": "important"}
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
    lock: threading.Lock = field(default_factory=threading.Lock)

    def advance(self, tl, position: int) -> None:
        if position < self.pos:       # seek back: rebuild the state; recorded events are prefix-identical, keep them
            self.state, self.pos = MatchState(tl.data), -1
        for p in range(self.pos + 1, position + 1):
            ev = tl.events[p]
            if p > self.detected:
                self.events += _detect(self.state, tl, p, ev)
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
    st, out = MatchState(tl.data), []
    for p in range(position + 1):
        out += _detect(st, tl, p, tl.events[p])
    return out


def _detect(st: MatchState, tl, p: int, ev) -> list[dict]:
    """Apply one replay event and return the factual events it reveals."""
    pre = _before(st, tl, ev)
    st.apply(ev)
    out: list[dict] = []

    def add(typ, sig, text, players=(), teams=(), key=""):
        out.append(_event(st, p, ev, typ, sig, text, players, teams, key))

    m, i = tl.data.match, st.cur
    if ev.kind == "start":
        t = m["team_names"]
        toss = (f" {t.get(m['toss_winner_team_id'])} won the toss and chose to {m['toss_decision']}."
                if m["toss_winner_team_id"] else "")
        starters = [pid for pid, r in st.roster.items() if r["inferred_starter"]]
        add("match_start", "notable", f"{t[m['team1_id']]} v {t[m['team2_id']]} at {m['venue_source_name']}.{toss} "
            "Playing XIs inferred from the source.", starters, [m["team1_id"], m["team2_id"]])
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
        add("innings_end", "important", text, teams=[i.batting_team_id, i.bowling_team_id])
    elif ev.kind == "end":
        r = st.result or {}
        add("result", "critical", f"Result: {r.get('text', 'recorded')}.",
            [p["player_id"] for p in r.get("player_of_match", [])], [m["team1_id"], m["team2_id"]])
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
            [i.bowler], [i.batting_team_id, i.bowling_team_id])


def _delivery_events(st, tl, ev, pre, add) -> None:
    i, d, cfg = st.cur, st.last_delivery, FORMAT_EVENTS[tl.data.match["format"]]
    bat, bowl = d["batter_id"], d["bowler_id"]
    teams = [i.batting_team_id, i.bowling_team_id]
    late = i.target_runs is not None and i.max_legal_balls - i.legal_balls <= cfg["late_wicket_balls"]
    for w in d["wickets"]:
        if w["is_batter_dismissal"]:
            text = next((n["text"] for n in st.notes if n["type"] == "wicket" and n["player_id"] == w["player_id"]), "")
            who = [w["player_id"], *([w["bowler_id"]] if w["bowler_id"] else []), *w["fielder_ids"]]
            add("wicket", "critical" if late else "important", text, who, teams, w["player_id"])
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


def _event(st, p, ev, typ, sig, text, players, teams, key) -> dict:
    i = st.cur
    return {"id": f"{ev.id}:{typ}" + (f":{key}" if key else ""), "position": p, "event_id": ev.id,
            "innings": None if i is None else i.number, "type": typ, "significance": sig, "text": text,
            "player_ids": list(dict.fromkeys(x for x in players if x)), "team_ids": list(teams),
            "score": None if i is None else f"{i.runs}/{i.wickets} ({balls_to_overs_display(i.legal_balls, st.bpo)} ov)"}


def _tn(m: dict, tid: str) -> str:
    return m["team_names"].get(tid, tid)


def _figures(st, bw) -> str:
    return f"{bw.wickets}/{bw.runs} from {balls_to_overs_display(bw.legal_balls, st.bpo)} overs"


def situations(candidates: list[dict], since: int, position: int) -> list[dict]:
    """F3/F4 significance signals as events: high-significance situation candidates triggered in (since, position].
    The id is the candidate's group, so later revisions of the same situation are recognised as repeats."""
    out = []
    for c in candidates:
        sig = SITUATION_CATEGORIES.get(c["category"])
        if sig and c["significance"]["level"] == "high" and since < c["trigger"]["position"] <= position:
            out.append({"id": f"situation:{c['lifecycle']['group_key']}", "position": c["trigger"]["position"],
                        "event_id": c["trigger"]["event_id"], "innings": c["relevance"]["innings"], "type": "situation",
                        "significance": sig, "text": c["headline"], "player_ids": c["related"]["player_ids"],
                        "team_ids": c["related"]["team_ids"], "score": None, "candidate_id": c["id"]})
    return out


# ============================================================================================================
# 2. Decision (per persona)
# ============================================================================================================
def decide(e: dict, ctx) -> dict:
    """Separate match significance from user relevance, then choose notify / feed / record (F2.5, F2.6)."""
    sig = SIGNIFICANCE.index(e["significance"])
    rel_name, reasons = ctx.relevance(e["player_ids"], e["team_ids"], team_level=e["type"] not in PLAYER_LEVEL)
    if rel_name == "low" and (sig >= 2 or e["type"] in ("match_start", "innings_start")):
        rel_name, reasons = "general", ["Major match event"]
    rel = RELEVANCE.index(rel_name)
    explicit = ctx.event_alerts.get(e["type"])
    if ctx.alerts == "silent":
        notify, why = False, "Silent: no interruptions (the feed still updates)"
    elif explicit is not None:
        notify, why = explicit, f"You turned {e['type'].replace('_', ' ')} alerts {'on' if explicit else 'off'}"
    else:
        notify, why = _mode_allows(ctx.alerts, e["type"], sig, rel), f"{ctx.alerts.capitalize()} alert mode"
    return {**e, "relevance": rel_name, "reasons": reasons, "notify": notify, "notify_reason": why,
            "feed": sig >= 1 or rel >= 2, "record": True}


def _mode_allows(mode: str, typ: str, sig: int, rel: int) -> bool:
    minimal = typ == "result" or (sig == 3 and rel >= 2) or (sig >= 2 and rel == 3 and typ in MILESTONE_TYPES)
    if mode == "minimal":
        return minimal
    balanced = minimal or sig == 3 or (rel == 3 and typ != "quota_complete")
    if mode == "balanced":
        return balanced
    return balanced or rel >= 2 or sig >= 2 or (typ in ("phase_change", "situation") and rel >= 1)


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
                    "significance": lead["significance"], "title": lead["text"],
                    "why": "; ".join(dict.fromkeys([*lead["reasons"], lead["notify_reason"]])),
                    "items": [_item(e) for e in g], "more": 0})
    return out


def _rank(e: dict) -> tuple:
    return SIGNIFICANCE.index(e["significance"]), RELEVANCE.index(e["relevance"]), e["position"]


def _item(e: dict) -> dict:
    return {k: e[k] for k in ("id", "position", "event_id", "type", "significance", "relevance", "text", "score")}
