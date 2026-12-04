"""Deterministic match-state engine (I1) over normalised match data.

A match is a fixed sequence of events with stable identifiers:

    start                    pre-match facts (teams, toss, venue, inferred starters)
    i{n}-start               innings n begins (target revealed for the chase; pre-innings penalty runs applied)
    i{n}-b{seq}-stage        participants of delivery seq confirmed (striker, non-striker, bowler, replacements)
    i{n}-b{seq}              delivery seq result revealed
    i{n}-end                 innings n closes (post-innings penalty runs applied)
    end                      match complete; outcome revealed

The state at position p is produced by applying events 0..p to an empty state. Sequential play, seeking and
restarting all go through this single reducer, so the same position always yields the same factual state.
Nothing after position p is read, except the outcome at the final `end` event.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from shared.cricket import conventions as cv
from shared.cricket.config import FORMATS, FormatConfig, balls_to_overs_display, overs_to_balls

RECENT_DELIVERIES = 12  # bounded "recent balls" strip in the state payload


@dataclass(frozen=True)
class MatchData:
    """Everything the engine may read for one match. `outcome` is only read by the final event."""
    match: dict
    innings: list[dict]                       # regulation innings only, ordered
    deliveries: dict[int, list[dict]]         # innings_number -> ordered deliveries
    dismissals: dict[tuple[int, int], list[dict]]
    replacements: dict[tuple[int, int], list[dict]]
    players: list[dict]                       # match_players + names + inferred_starter flag
    names: dict[str, str]
    outcome: dict
    limitations: tuple[str, ...] = ()

    @property
    def config(self) -> FormatConfig:
        return FORMATS[self.match["format"]]


@dataclass(frozen=True)
class Event:
    id: str
    kind: str          # start | innings_start | stage | delivery | innings_end | end
    innings: int = 0
    seq: int = 0
    over_index: int | None = None


def build_events(data: MatchData) -> list[Event]:
    events = [Event("start", "start")]
    for inn in data.innings:
        n = inn["innings_number"]
        events.append(Event(f"i{n}-start", "innings_start", n))
        for d in data.deliveries.get(n, []):
            s = d["delivery_seq"]
            events.append(Event(f"i{n}-b{s}-stage", "stage", n, s, d["over_index"]))
            events.append(Event(f"i{n}-b{s}", "delivery", n, s, d["over_index"]))
        events.append(Event(f"i{n}-end", "innings_end", n))
    events.append(Event("end", "end"))
    return events


@dataclass
class Batter:
    player_id: str
    position: int
    entry: dict
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    dots: int = 0
    status: str = "batting"            # batting | out | retired_not_out
    dismissal: dict | None = None


@dataclass
class Bowler:
    player_id: str
    order: int
    first_over_index: int
    legal_balls: int = 0
    runs: int = 0
    wickets: int = 0
    dots: int = 0
    fours: int = 0
    sixes: int = 0
    wides: int = 0
    noballs: int = 0
    overs: list[int] = field(default_factory=list)


@dataclass
class InningsState:
    number: int
    batting_team_id: str
    bowling_team_id: str
    max_legal_balls: int
    target_runs: int | None
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0
    extras: dict = field(default_factory=lambda: dict(wides=0, noballs=0, byes=0, legbyes=0, penalty=0))
    batters: dict[str, Batter] = field(default_factory=dict)
    bowlers: dict[str, Bowler] = field(default_factory=dict)
    crease: list[str] = field(default_factory=list)       # batters known to be at the crease
    striker: str | None = None                            # confirmed only by a stage event
    non_striker: str | None = None
    bowler: str | None = None                             # confirmed bowler of the staged/last delivery
    previous_over_bowler: str | None = None
    current_over: int | None = None
    over_bowlers: dict[int, str] = field(default_factory=dict)
    partnership: dict | None = None
    fall_of_wickets: list[dict] = field(default_factory=list)
    overs: dict[int, dict] = field(default_factory=dict)
    phases: dict[str, dict] = field(default_factory=dict)
    recent: list[dict] = field(default_factory=list)
    end_reason: str | None = None
    closed: bool = False


class MatchState:
    """Mutable reducer state; `snapshot()` produces the immutable API view."""

    def __init__(self, data: MatchData):
        self.data = data
        self.cfg = data.config
        self.bpo = data.match["balls_per_over"]
        self.innings: list[InningsState] = []
        self.status = "pre_match"
        self.roster: dict[str, dict] = {}       # player_id -> {team_id, inferred_starter, revealed_substitute, replaced}
        self.notes: list[dict] = []             # what the last event revealed
        self.substitutions: list[dict] = []
        self.result: dict | None = None
        self.last_delivery: dict | None = None

    # ---- helpers -------------------------------------------------------------------------------------------------
    def name(self, pid: str | None) -> str | None:
        return None if pid is None else self.data.names.get(pid, pid)

    @property
    def cur(self) -> InningsState | None:
        return self.innings[-1] if self.innings else None

    def _first_innings_total(self) -> int:
        return self.innings[0].runs

    # ---- event application ---------------------------------------------------------------------------------------
    def apply(self, ev: Event) -> None:
        self.notes = []
        getattr(self, f"_on_{ev.kind}")(ev)

    def _on_start(self, ev: Event) -> None:
        for p in self.data.players:
            if p["inferred_starter"]:
                self.roster[p["player_id"]] = dict(team_id=p["team_id"], inferred_starter=True, substitute=False,
                                                   replaced=False)
        self.notes.append(dict(type="match_start", text="Pre-match facts: teams, toss and venue."))

    def _on_innings_start(self, ev: Event) -> None:
        inn = next(i for i in self.data.innings if i["innings_number"] == ev.innings)
        m = self.data.match
        target = None
        if ev.innings == 2:
            # recorded target when present (it carries any recorded revision); else first-innings total + 1
            target = inn["target_runs"] if inn["target_runs"] is not None else self._first_innings_total() + 1
        if inn["target_overs"] is not None:
            max_balls = overs_to_balls(inn["target_overs"], self.bpo)
        else:
            max_balls = (m["scheduled_overs"] or self.cfg.overs) * self.bpo
        st = InningsState(ev.innings, inn["batting_team_id"], inn["bowling_team_id"], max_balls, target)
        pre = inn["penalty_runs_pre"] or 0
        if pre:
            st.runs += pre
            st.extras["penalty"] += pre
            self.notes.append(dict(type="penalty", text=f"{pre} penalty runs awarded before the innings."))
        self.innings.append(st)
        self.status = "in_progress"
        self.notes.append(dict(type="innings_start", text=f"Innings {ev.innings} begins."))
        if target is not None:
            overs = balls_to_overs_display(max_balls, self.bpo)
            self.notes.append(dict(type="target", text=f"Target {target} from {overs} overs."))

    def _stage_batter(self, st: InningsState, pid: str, slot: str) -> None:
        b = st.batters.get(pid)
        if b is None:
            b = Batter(pid, len(st.batters) + 1, dict(team_runs=st.runs, team_wickets=st.wickets,
                                                     legal_balls=st.legal_balls, over_index=st.current_over))
            st.batters[pid] = b
            self.notes.append(dict(type="new_batter", player_id=pid,
                                   text=f"{self.name(pid)} comes to the crease ({slot}), batting at {b.position}."))
            self.roster.setdefault(pid, dict(team_id=st.batting_team_id, inferred_starter=False, substitute=True,
                                             replaced=False))
        elif b.status == "retired_not_out":
            b.status = "batting"
            self.notes.append(dict(type="resumes", player_id=pid, text=f"{self.name(pid)} resumes their innings."))

    def _on_stage(self, ev: Event) -> None:
        st = self.cur
        d = self._delivery(ev)
        for r in self.data.replacements.get((ev.innings, ev.seq), []):
            self._apply_replacement(r)
        if st.current_over != d["over_index"]:
            if st.current_over is not None:
                st.previous_over_bowler = st.over_bowlers.get(st.current_over)
            st.current_over = d["over_index"]
        self._stage_batter(st, d["batter_id"], "on strike")
        self._stage_batter(st, d["non_striker_id"], "non-striker")
        pair = sorted((d["batter_id"], d["non_striker_id"]))
        if st.partnership is None or st.partnership["batters"] != pair:
            st.partnership = dict(batters=pair, runs=0, legal_balls=0, wicket=st.wickets + 1,
                                  contributions={pair[0]: 0, pair[1]: 0})
        st.crease = [d["batter_id"], d["non_striker_id"]]
        st.striker, st.non_striker = d["batter_id"], d["non_striker_id"]
        self._stage_bowler(st, d)

    def _stage_bowler(self, st: InningsState, d: dict) -> None:
        pid, o = d["bowler_id"], d["over_index"]
        bw = st.bowlers.get(pid)
        new_over = o not in st.over_bowlers
        if bw is None:
            bw = Bowler(pid, len(st.bowlers) + 1, o)
            st.bowlers[pid] = bw
            self.notes.append(dict(type="first_over", player_id=pid, text=f"{self.name(pid)} bowls for the first time."))
        elif new_over and bw.overs and bw.overs[-1] != o and bw.overs[-1] != o - 2:
            self.notes.append(dict(type="new_spell", player_id=pid, text=f"{self.name(pid)} begins a new spell."))
        if o not in bw.overs:
            bw.overs.append(o)
        if new_over:
            st.over_bowlers[o] = pid
        elif st.bowler is not None and st.bowler != pid and st.over_bowlers.get(o) != pid:
            self.notes.append(dict(type="bowler_change_mid_over", player_id=pid,
                                   text=f"{self.name(pid)} takes over mid-over."))
        st.bowler = pid

    def _apply_replacement(self, r: dict) -> None:
        if r["replacement_type"] == "match":
            pin, pout = r["player_in_id"], r["player_out_id"]
            if pin:
                self.roster[pin] = dict(team_id=r["team_id"], inferred_starter=False, substitute=True, replaced=False)
            if pout and pout in self.roster:
                self.roster[pout]["replaced"] = True
            why = (r["reason"] or "unknown").replace("_", " ")
            sub = dict(type="substitution", reason=r["reason"], team_id=r["team_id"], player_in=pin,
                       player_out=pout, text=f"{self.name(pin)} replaces {self.name(pout)} ({why}).")
            self.substitutions.append(sub)
            self.notes.append(sub)
        else:
            self.notes.append(dict(type="role_replacement", role=r["role"], reason=r["reason"], player_in=r["player_in_id"],
                                   player_out=r["player_out_id"],
                                   text=f"{r['role'].capitalize()} replaced: {self.name(r['player_in_id'])} for "
                                        f"{self.name(r['player_out_id'])} ({r['reason'] or 'unknown'})."))

    def _delivery(self, ev: Event) -> dict:
        return self.data.deliveries[ev.innings][ev.seq - 1]

    def _on_delivery(self, ev: Event) -> None:
        st = self.cur
        d = self._delivery(ev)
        before = dict(runs=st.runs, wickets=st.wickets, legal_balls=st.legal_balls)
        legal = cv.is_legal(d)
        st.runs += d["runs_total"]
        st.legal_balls += legal
        for k in st.extras:
            st.extras[k] += d[k]
        bat = st.batters[d["batter_id"]]
        bat.runs += d["runs_batter"]
        boundary = cv.boundary_runs(d)
        if cv.is_ball_faced(d):
            bat.balls += 1
            bat.dots += cv.is_batter_dot(d)
        if boundary == 4:
            bat.fours += 1
        elif boundary == 6:
            bat.sixes += 1
        bw = st.bowlers[d["bowler_id"]]
        bw.legal_balls += legal
        bw.runs += cv.bowler_runs(d)
        bw.dots += cv.is_bowler_dot(d)
        bw.wides += d["wides"] > 0
        bw.noballs += d["noballs"] > 0
        bw.fours += boundary == 4
        bw.sixes += boundary == 6
        p = st.partnership
        p["runs"] += d["runs_total"]
        p["legal_balls"] += legal
        if d["batter_id"] in p["contributions"]:
            p["contributions"][d["batter_id"]] += d["runs_batter"]
        ov = st.overs.setdefault(d["over_index"], dict(over_index=d["over_index"], bowler_id=d["bowler_id"], runs=0,
                                                       legal_balls=0, wickets=0, deliveries=0))
        ov["runs"] += d["runs_total"]
        ov["legal_balls"] += legal
        ov["deliveries"] += 1
        phase = self.cfg.phase_for_over(d["over_index"])
        if phase:
            ph = st.phases.setdefault(phase.key, dict(phase=phase.key, label=phase.label, runs=0, legal_balls=0, wickets=0))
            ph["runs"] += d["runs_total"]
            ph["legal_balls"] += legal
        wickets = []
        for w in self.data.dismissals.get((ev.innings, ev.seq), []):
            wickets.append(self._apply_dismissal(st, w, d, ov, phase))
        summary = dict(over_index=d["over_index"], ball_in_over=d["ball_in_over"], legal=legal,
                       runs_batter=d["runs_batter"], runs_extras=d["runs_extras"], runs_total=d["runs_total"],
                       extras={k: d[k] for k in ("wides", "noballs", "byes", "legbyes", "penalty") if d[k]},
                       boundary=boundary, non_boundary=d["non_boundary"], batter_id=d["batter_id"],
                       non_striker_id=d["non_striker_id"], bowler_id=d["bowler_id"], wickets=wickets,
                       label=self._label(d, boundary, wickets), before=before,
                       after=dict(runs=st.runs, wickets=st.wickets, legal_balls=st.legal_balls))
        st.recent = (st.recent + [summary])[-RECENT_DELIVERIES:]
        self.last_delivery = summary
        # who is on strike next is confirmed only by the next stage event (never inferred from runs)
        st.striker = st.non_striker = None
        self.notes.append(dict(type="delivery", text=summary["label"]))

    def _apply_dismissal(self, st: InningsState, w: dict, d: dict, ov: dict, phase) -> dict:
        pid = w["player_out_id"]
        if pid not in st.batters:   # e.g. timed out: dismissed without appearing on a delivery
            self._stage_batter(st, pid, "incoming")
        b = st.batters[pid]
        info = dict(player_id=pid, kind=w["kind"], bowler_id=d["bowler_id"] if w["bowler_credited"] else None,
                    fielder_ids=list(w["fielder_ids"]), bowler_credited=w["bowler_credited"],
                    is_batter_dismissal=w["is_batter_dismissal"])
        if pid in st.crease:
            st.crease.remove(pid)
        if w["is_batter_dismissal"]:
            st.wickets += 1
            b.status, b.dismissal = "out", info
            ov["wickets"] += 1
            if phase:
                st.phases[phase.key]["wickets"] += 1
            st.fall_of_wickets.append(dict(wicket=st.wickets, player_id=pid, runs=st.runs, legal_balls=st.legal_balls,
                                           overs=balls_to_overs_display(st.legal_balls, self.bpo)))
            self.notes.append(dict(type="wicket", player_id=pid,
                                   text=f"WICKET: {self.name(pid)} {self._dismissal_text(info)} ({b.runs} off {b.balls})."))
        else:
            b.status, b.dismissal = "retired_not_out", info
            self.notes.append(dict(type="retired", player_id=pid, text=f"{self.name(pid)} retires ({w['kind']})."))
        if w["bowler_credited"]:
            st.bowlers[d["bowler_id"]].wickets += 1
        return info

    def _dismissal_text(self, w: dict) -> str:
        k, bowler = w["kind"], self.name(w["bowler_id"])
        fielders = ", ".join(self.name(f) for f in w["fielder_ids"])
        if k == "caught":
            return f"c {fielders or 'sub'} b {bowler}"
        if k == "caught and bowled":
            return f"c & b {bowler}"
        if k == "stumped":
            return f"st {fielders} b {bowler}"
        if k == "bowled":
            return f"b {bowler}"
        if w["bowler_credited"]:
            return f"{k} b {bowler}"
        return f"{k}" + (f" ({fielders})" if fielders else "")

    def _label(self, d: dict, boundary: int | None, wickets: list[dict]) -> str:
        parts = []
        if d["wides"]:
            parts.append(f"{d['wides']} wide" + ("s" if d["wides"] > 1 else ""))
        if d["noballs"]:
            parts.append("no-ball")
        if boundary:
            parts.append(f"{boundary} (boundary)")
        elif d["runs_batter"]:
            parts.append(f"{d['runs_batter']} run" + ("s" if d["runs_batter"] > 1 else ""))
        for k in ("byes", "legbyes", "penalty"):
            if d[k]:
                parts.append(f"{d[k]} {'leg byes' if k == 'legbyes' else k}")
        if not parts:
            parts.append("dot ball")
        if any(w["is_batter_dismissal"] for w in wickets):
            parts.append("WICKET")
        return ", ".join(parts)

    def _on_innings_end(self, ev: Event) -> None:
        st = self.cur
        inn = next(i for i in self.data.innings if i["innings_number"] == ev.innings)
        post = inn["penalty_runs_post"] or 0
        if post:
            st.runs += post
            st.extras["penalty"] += post
            self.notes.append(dict(type="penalty", text=f"{post} penalty runs awarded after the innings."))
        absent = len(inn["absent_hurt_ids"])
        unavailable = absent + sum(b.status == "retired_not_out" for b in st.batters.values())
        if st.target_runs is not None and st.runs >= st.target_runs:
            st.end_reason = "target_reached"
        elif st.wickets >= 10 or st.wickets + unavailable >= 10:
            st.end_reason = "all_out"
        elif st.legal_balls >= st.max_legal_balls:
            st.end_reason = "overs_complete"
        else:
            st.end_reason = "closed_unrecorded_reason"
        st.closed, st.striker, st.non_striker, st.bowler, st.crease = True, None, None, None, []
        self.status = "innings_break" if ev.innings < len(self.data.innings) else "awaiting_result"
        self.notes.append(dict(type="innings_end", text=f"Innings {ev.innings} closes: {st.runs}/{st.wickets} "
                               f"({balls_to_overs_display(st.legal_balls, self.bpo)} ov), {st.end_reason.replace('_', ' ')}."))

    def _on_end(self, ev: Event) -> None:
        o = self.data.outcome
        self.status = "complete"
        winner = self.data.match["team_names"].get(o.get("winner_team_id")) if o.get("winner_team_id") else None
        margin = (f"by {o['by_runs']} runs" if o.get("by_runs") is not None
                  else f"by {o['by_wickets']} wickets" if o.get("by_wickets") is not None else None)
        if winner:
            text = f"{winner} won {margin}" if margin else f"{winner} won"
        else:
            text = o.get("result") or "No result recorded"
        if o.get("method"):
            text += f" ({o['method']})"
        self.result = dict(winner_team_id=o.get("winner_team_id"), winner=winner, result=o.get("result"),
                           method=o.get("method"), by_runs=o.get("by_runs"), by_wickets=o.get("by_wickets"),
                           player_of_match=[dict(player_id=p, name=self.name(p)) for p in o.get("player_of_match_ids") or []],
                           text=text)
        self.notes.append(dict(type="result", text=text))


def replay(data: MatchData, events: list[Event], position: int) -> MatchState:
    """State after applying events[0..position]. The single path used by play, step, seek and restart."""
    st = MatchState(data)
    for ev in events[: position + 1]:
        st.apply(ev)
    return st
