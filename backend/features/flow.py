"""Intelligence flow: the entry points that connect replay, triggers, the F3 / F4 builders (M4), the personalised
F1 -> F2 -> F5 path (M5, `personalise`) and the M6 AI enrichments (`explain_cards`, `summarise`).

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

import logging
import threading
import time
from collections import OrderedDict

from features.candidates import Env
from features.f1_tracking.tracking import Preferences, resolve
from features.f2_events.events import EventLog, decide_all, notifications
from features.f3_match import match as f3
from features.f4_player import batting, bowling, matchup, roles
from features.f5_feed.explanation import PROMPT_VERSION as EXPLAIN_PROMPT
from features.f5_feed.explanation import explain
from features.f5_feed.feed import build_feed, snapshot
from features.f6_summaries import summaries as f6
from features.policy import CACHE_RESPONSES, INTEL_POLICY_VERSION, LIFECYCLE_HISTORY_LIMIT
from features.triggers import trace
from shared.ai.provider import AIProvider
from shared.cricket.state import replay

# trigger-group category -> builder (F3 match.*, F4 player.*)
log = logging.getLogger("flow")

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
        self._inflight: dict[tuple[str, int], threading.Lock] = {}
        self.hits = self.misses = 0

    def _cached(self, key: tuple[str, int]) -> dict | None:
        with self._lock:
            if key not in self._cache:
                return None
            self._cache.move_to_end(key)
            self.hits += 1
            return {**self._cache[key], "cached": True}

    def generate(self, tl, position: int) -> dict:
        """Single-flight per (match, position): concurrent requests for the same moment (two fans' feeds, the
        explanations) wait for one computation instead of repeating it, which matters on a 0.1-CPU host (M9.2)."""
        key = (tl.data.match["match_id"], position)
        if (hit := self._cached(key)) is not None:
            return hit
        with self._lock:
            gate = self._inflight.setdefault(key, threading.Lock())
        with gate:
            if (hit := self._cached(key)) is not None:
                return hit
            try:
                return self._generate(tl, position, key)
            finally:
                with self._lock:
                    self._inflight.pop(key, None)

    def warm(self, replay, spec: str) -> None:
        """Precompute moments named by WARM_REPLAY ("match:pos,pos;match:pos"), in order, in a background thread at
        startup. Server-side cache only: nothing reaches a browser before its replay cursor gets there. On a
        sleeping free host the first visitor otherwise pays each match's cold evidence queries (M9.2, KI-054)."""
        t0 = time.perf_counter()
        try:
            for part in filter(None, (p.strip() for p in spec.split(";"))):
                match_id, _, positions = part.partition(":")
                tl = replay.get(match_id.strip())
                for p in (int(x) for x in positions.split(",") if x.strip()):
                    if tl is not None and 0 <= p < len(tl.events):
                        self.generate(tl, p)
            log.warning("warm-up done in %.1f s", time.perf_counter() - t0)
        except Exception:                                   # a bad spec must never affect serving
            log.exception("warm-up stopped")

    def _generate(self, tl, position: int, key: tuple[str, int]) -> dict:
        with self._lock:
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


# ---- M5/M6: personalised flow (F1 -> F2 -> F5, F6) ---------------------------------------------------------------
def _persona(log: EventLog, tl, position: int, prefs: Preferences, last_seen: int | None = None):
    """F1 context, F2 events and the snapshots for one persona at the cursor (state read under the match lock)."""
    with log.at(tl, position) as (st, events):
        ctx = resolve(prefs, tl, st)
        now = snapshot(st, tl, ctx.tracked)
    names = set(tl.data.names.values())                # every match player: unsupported mentions are rejected
    then = None
    if last_seen is not None and 0 <= last_seen < position:
        then = snapshot(replay(tl.data, list(tl.events), last_seen), tl, ctx.tracked)
    return ctx, now, then, decide_all(events, ctx, tl.data.match["format"]), names


def personalise(intel: IntelligenceService, log: EventLog, tl, position: int, prefs: Preferences,
                since: int | None, last_seen: int | None) -> dict:
    """One persona at one cursor. Candidates are shared and cached (persona-independent); only selection, ranking,
    notification decisions and the catch-up are personal. The backend keeps no persona state.

      1. shared candidates   IntelligenceService.generate (cached per match and position)
      2. F1 + F2             persona context; every revealed event decided for this persona (incl. situations)
      3. F2                  notifications for (since, position]
      4. F6                  deterministic catch-up for (last_seen, position], or the match so far on a first visit
      5. F5                  rank, group and lay out the feed (AI explanations are a separate request)
    """
    t0 = time.perf_counter()
    resp = intel.generate(tl, position)
    first_visit = since is None and last_seen is None
    ctx, now, then, decided, _ = _persona(log, tl, position, prefs, 0 if first_visit else last_seen)
    notes = None if since is None else notifications(decided, min(since, position), position)
    summary = (f6.match_so_far(ctx, then, now, decided, position) if first_visit and then is not None
               else f6.catch_up(ctx, then, now, decided, last_seen, position))
    out = build_feed(resp, ctx, now, decided, notes, summary, position, last_seen)
    out["stats"]["generation_ms"] = round(1000 * (time.perf_counter() - t0), 1)
    out["stats"]["shared_candidates_cached"] = resp["cached"]
    return out


def persona_events(log: EventLog, tl, position: int, prefs: Preferences, since: int | None) -> dict:
    """F2 alone: the persona's decisions for the events revealed in (since, position] and their notifications."""
    lo = -1 if since is None else min(since, position)
    ctx, _now, _then, decided, _ = _persona(log, tl, position, prefs)
    return {"match_id": tl.data.match["match_id"], "position": position, "persona_id": ctx.persona_id,
            "since": lo, "events": [e for e in decided if e["position"] > lo],
            "notifications": notifications(decided, lo, position)}


def explain_cards(ai: AIProvider, intel: IntelligenceService, log: EventLog, tl, position: int, prefs: Preferences,
                  card_ids: list[str]) -> dict:
    """F5 AI explanations for the persona's selected cards (separate from the feed, so the feed never waits)."""
    ctx, _now, _then, _decided, names = _persona(log, tl, position, prefs)
    items = explain(ai, intel, intel.hist, tl, ctx, card_ids, position, names)
    return {"match_id": tl.data.match["match_id"], "position": position, "persona_id": ctx.persona_id,
            "depth": ctx.depth, "prompt_version": EXPLAIN_PROMPT, "items": items}


def summarise(ai: AIProvider, intel: IntelligenceService, log: EventLog, tl, position: int, prefs: Preferences,
              kind: str, last_seen: int | None, narrate: bool) -> dict:
    """F6 summary of one kind (catch_up, match_so_far, post_match): deterministic facts plus optional AI narration."""
    base = 0 if kind == "match_so_far" else last_seen if kind == "catch_up" else None
    ctx, now, then, decided, names = _persona(log, tl, position, prefs, base)
    if kind == "post_match":
        summary = f6.post_match(ctx, now, decided)
    elif kind == "match_so_far":
        summary = f6.match_so_far(ctx, then, now, decided, position) if then else None
    else:
        summary = f6.catch_up(ctx, then, now, decided, last_seen, position)
    reason = None if summary else {"post_match": "The post-match report is available once the result is revealed.",
                                   "match_so_far": "The match has not started yet.",
                                   "catch_up": "Nothing significant was missed in this interval."}[kind]
    story = None
    if summary and narrate:
        story = f6.narrate(ai, summary, intel.generate(tl, position)["candidates"], intel.hist, ctx, names,
                           tl.data.match["match_id"])
    return {"match_id": tl.data.match["match_id"], "position": position, "persona_id": ctx.persona_id, "kind": kind,
            "depth": ctx.depth, "summary": summary, "narration": story, "reason": reason}
