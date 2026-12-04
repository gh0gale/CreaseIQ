"""Intelligence flow: the entry points that connect replay, triggers, the F3 / F4 builders (M4) and the personalised
F1 -> F2 -> F5 path (M5, `personalise`).

    IntelligenceService.generate(timeline, position)
      1. cache lookup by (match, position)
      2. features.triggers.trace()  - one reducer pass up to the cursor -> active trigger groups + lifecycle
      3. BUILDERS[group.category]  - one F3 (match) or F4 (player) builder per active group -> candidate
      4. typed response (app.schemas.IntelligenceResponse), cached

Candidate generation is separate from ranking (M5) and from AI wording (M6): every candidate carries deterministic
fallback text and the evidence references an AI layer would ground on. Historical comparisons are computed only for
active groups, and evidence ids are keyed by analytical context, so routine deliveries reuse cached evidence.
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict

from features.candidates import Env
from features.f1_tracking.tracking import Preferences, resolve
from features.f2_events.events import EventLog, decide, notifications, situations
from features.f3_match import match as f3
from features.f4_player import batting, bowling, matchup, roles
from features.f5_feed.feed import build_feed, snapshot
from features.policy import CACHE_RESPONSES, INTEL_POLICY_VERSION, LIFECYCLE_HISTORY_LIMIT
from features.triggers import trace
from shared.cricket.state import replay

# trigger-group category -> builder (F3 match.*, F4 player.*)
BUILDERS = {
    "match.preview": f3.b_preview, "match.target": f3.b_target, "match.checkpoint": f3.b_checkpoint,
    "match.first_innings_outlook": f3.b_outlook, "match.chase": f3.b_chase, "match.final_over": f3.b_final_over,
    "match.phase": f3.b_phase, "match.resources": f3.b_resources, "match.innings_complete": f3.b_innings_complete,
    "match.complete": f3.b_match_complete,
    "match.progression.rapid_scoring": f3.b_progression, "match.progression.scoring_restriction": f3.b_progression,
    "match.progression.wicket_cluster": f3.b_progression, "match.progression.required_rate_change": f3.b_progression,
    "match.progression.partnership": f3.b_progression,
    "player.role": roles.b_role, "player.batting.entry": batting.b_entry, "player.batting.phase": batting.b_bat_phase,
    "player.batting.current": batting.b_bat_current, "player.bowling.opening_over": bowling.b_opening,
    "player.bowling.spell": bowling.b_spell, "player.bowling.phase": bowling.b_bowl_phase,
    "player.bowling.pressure": bowling.b_pressure, "player.matchup": matchup.b_matchup,
}

GROUPS = {"match": ("match.",), "players": ("player.",), "matchups": ("player.matchup",)}


def _lifecycle(tr) -> list[dict]:
    """Superseded revisions of active groups, then ended groups (historical / completed), most recent first."""
    out = []
    for g in tr.active.values():
        out += [{"group_key": g.key, "category": g.category, "status": "superseded", "revision": s["revision"],
                 "from_position": s["from_position"], "to_position": s["to_position"]} for s in g.superseded]
    for g in tr.ended:
        out.append({"group_key": g.key, "category": g.category, "status": g.end_status, "revision": g.revision,
                    "from_position": g.first_position, "to_position": g.ended_position})
    out.sort(key=lambda x: (-x["to_position"], x["group_key"]))
    return out[:LIFECYCLE_HISTORY_LIMIT]


class IntelligenceService:
    def __init__(self, history):
        self.hist = history
        self._cache: OrderedDict[tuple[str, int], dict] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = self.misses = 0

    def generate(self, tl, position: int) -> dict:
        key = (tl.data.match["match_id"], position)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                self.hits += 1
                return {**self._cache[key], "cached": True}
            self.misses += 1
        t0, q0 = time.perf_counter(), self.hist.misses
        tr = trace(tl, position)
        env = Env(tl, tr, self.hist, position, tl.events[position].id)
        candidates = [BUILDERS[g.category](env, g) for g in sorted(tr.active.values(), key=lambda g: g.key)]
        out = {"match_id": key[0], "position": position, "event_id": env.event_id,
               "cutoff": tr.context.cutoff.isoformat(), "intel_policy_version": INTEL_POLICY_VERSION,
               "dataset_version": self.hist.dataset_version, "context": tr.context.to_dict(),
               "candidates": candidates, "lifecycle": _lifecycle(tr),
               "stats": {"candidates": len(candidates), "evidence_queries": self.hist.misses - q0,
                         "generation_ms": round(1000 * (time.perf_counter() - t0), 1)},
               "cached": False}
        with self._lock:
            self._cache[key] = out
            while len(self._cache) > CACHE_RESPONSES:
                self._cache.popitem(last=False)
        return out

    @staticmethod
    def select(resp: dict, group: str, player_id: str | None = None) -> dict:
        prefixes = GROUPS[group]
        cands = [c for c in resp["candidates"] if c["category"].startswith(prefixes)
                 and (player_id is None or player_id in c["related"]["player_ids"])]
        return {**resp, "candidates": cands, "lifecycle": [x for x in resp["lifecycle"]
                                                           if x["category"].startswith(prefixes)]}


# ---- M5: personalised flow (F1 -> F2 -> F5) ---------------------------------------------------------------------
def personalise(intel: IntelligenceService, log: EventLog, tl, position: int, prefs: Preferences,
                since: int | None, last_seen: int | None) -> dict:
    """One persona at one cursor. Candidates are shared and cached (persona-independent); only selection, ranking,
    notification decisions and the catch-up are personal. The backend keeps no persona state.

      1. shared candidates   IntelligenceService.generate (cached per match and position)
      2. F1                  resolve the persona against the state at the cursor (F2 log holds the state)
      3. F2                  decide every revealed event for this persona; notifications for (since, position]
      4. F5                  rank, group and lay out the feed; catch-up for (last_seen, position]
    """
    t0 = time.perf_counter()
    resp = intel.generate(tl, position)
    with log.at(tl, position) as (st, events):
        ctx = resolve(prefs, tl, st)
        now = snapshot(st, tl, ctx.tracked)
    then = None
    if last_seen is not None and 0 <= last_seen < position:
        then = snapshot(replay(tl.data, list(tl.events), last_seen), tl, ctx.tracked)
    window = -1 if since is None else min(since, position)
    decided = [decide(e, ctx) for e in [*events, *situations(resp["candidates"], window, position)]]
    decided.sort(key=lambda e: (e["position"], e["id"]))
    notes = None if since is None else notifications(decided, min(since, position), position)
    out = build_feed(resp, ctx, now, then, decided, notes, position, last_seen)
    out["stats"]["generation_ms"] = round(1000 * (time.perf_counter() - t0), 1)
    out["stats"]["shared_candidates_cached"] = resp["cached"]
    return out


def persona_events(log: EventLog, tl, position: int, prefs: Preferences, since: int | None) -> dict:
    """F2 alone: the persona's decisions for the events revealed in (since, position] and their notifications."""
    lo = -1 if since is None else min(since, position)
    with log.at(tl, position) as (st, events):
        ctx = resolve(prefs, tl, st)
    decided = [decide(e, ctx) for e in events if e["position"] > lo]
    return {"match_id": tl.data.match["match_id"], "position": position, "persona_id": ctx.persona_id,
            "since": lo, "events": decided, "notifications": notifications(decided, lo, position)}
