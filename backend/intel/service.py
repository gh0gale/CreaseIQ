"""Intelligence service (M4): trace -> active groups -> candidates, with a bounded (match, position) response cache.

Candidate generation is separate from ranking (M5) and from AI wording (M6): every candidate carries deterministic
fallback text and the evidence references an AI layer would ground on. Historical comparisons are computed only for
active groups, and evidence ids are keyed by analytical context, so routine deliveries reuse cached evidence.
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict

from intel import build as b
from intel import players as pl
from intel.policy import CACHE_RESPONSES, INTEL_POLICY_VERSION, LIFECYCLE_HISTORY_LIMIT
from intel.trace import trace

BUILDERS = {
    "match.preview": b.b_preview, "match.target": b.b_target, "match.checkpoint": b.b_checkpoint,
    "match.first_innings_outlook": b.b_outlook, "match.chase": b.b_chase, "match.final_over": b.b_final_over,
    "match.phase": b.b_phase, "match.resources": b.b_resources, "match.innings_complete": b.b_innings_complete,
    "match.complete": b.b_match_complete,
    "match.progression.rapid_scoring": b.b_progression, "match.progression.scoring_restriction": b.b_progression,
    "match.progression.wicket_cluster": b.b_progression, "match.progression.required_rate_change": b.b_progression,
    "match.progression.partnership": b.b_progression,
    "player.role": pl.b_role, "player.batting.entry": pl.b_entry, "player.batting.phase": pl.b_bat_phase,
    "player.batting.current": pl.b_bat_current, "player.bowling.opening_over": pl.b_opening,
    "player.bowling.spell": pl.b_spell, "player.bowling.phase": pl.b_bowl_phase,
    "player.bowling.pressure": pl.b_pressure, "player.matchup": pl.b_matchup,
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
        env = b.Env(tl, tr, self.hist, position, tl.events[position].id)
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
