"""History service: bounded in-process evidence cache, evidence lookup by id, paginated sources and replay-context
analysis. No Redis (P5): an LRU dict keyed by evidence id, which already hashes dataset version, metric version,
policy version, cutoff, replay match, competitions, filters and parameters.
"""
from __future__ import annotations

import re
import threading
from collections import OrderedDict

from shared.history import evaluate as ev_mod
from shared.history import matching
from shared.history.metrics import METRICS, Metric
from shared.history.scope import Scope

CACHE_EVIDENCE = 2048
_PLAYER_REF = re.compile(r"\b(?:player|batter|bowler) ([0-9a-f]{8})\b")


class EvidenceNotFound(KeyError):
    pass


class HistoryService:
    def __init__(self, db):
        self.db = db
        self.dataset_version = str(db.info.get("build_version", "unknown"))
        self._cache: OrderedDict[str, tuple[dict, tuple[Metric, Scope, dict]]] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = self.misses = 0

    # ---- evidence ------------------------------------------------------------------------------------------------
    def evidence(self, metric: Metric, scope: Scope, params: dict) -> dict:
        key = ev_mod.evidence_id(self.dataset_version, metric, scope, params)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                self.hits += 1
                return self._cache[key][0]
            self.misses += 1
        record = self._readable(ev_mod.evaluate(self.db, self.dataset_version, metric, scope, params))
        with self._lock:
            self._cache[key] = (record, (metric, scope, params))
            while len(self._cache) > CACHE_EVIDENCE:
                self._cache.popitem(last=False)
        return record

    def cached(self, evidence_id: str) -> dict:
        with self._lock:
            entry = self._cache.get(evidence_id)
        if entry is None:
            raise EvidenceNotFound(evidence_id)
        return entry[0]

    def compare(self, metric_id: str, candidates: list) -> tuple[int | None, list[dict]]:
        """Evaluate an ordered candidate ladder; return (selected index or None, evidence per candidate)."""
        metric = METRICS[metric_id]
        evs = [self.evidence(metric, c.scope, c.params) for c in candidates]
        return matching.select([e["tier"] for e in evs]), evs

    def sources(self, evidence_id: str, page: int, size: int) -> dict:
        with self._lock:
            entry = self._cache.get(evidence_id)
        if entry is None:
            raise EvidenceNotFound(evidence_id)
        metric, scope, params = entry[1]
        return {"evidence_id": evidence_id, **ev_mod.sources(self.db, metric, scope, params, page, size)}

    def _names(self, ids: set[str]) -> dict[str, str]:
        if not ids:
            return {}
        return {r["player_id"]: r["name"] for r in
                self.db.query("SELECT player_id, name FROM players WHERE list_contains(?, player_id)", [sorted(ids)])}

    def _readable(self, record: dict) -> dict:
        ids = set(_PLAYER_REF.findall(record["subject"]))
        names = self._names(ids)
        record["subject"] = _PLAYER_REF.sub(lambda m: names.get(m.group(1), m.group(0)), record["subject"])
        record["players"] = names
        return record

    # ---- replay-context analysis ---------------------------------------------------------------------------------
    def analyse(self, tl, position: int, only: set[str] | None = None) -> dict:
        ctx = matching.build_context(tl, position)
        out = []
        for key, (title, metric_id, candidates) in matching.analyses(ctx).items():
            if only and key not in only:
                continue
            chosen, evs = self.compare(metric_id, candidates)
            out.append({
                "key": key, "title": title, "metric_id": metric_id, "selected": chosen,
                "status": "insufficient" if chosen is None else "selected",
                "candidates": [{"label": c.label, "relaxed": list(c.relaxed), "evidence": {**e, "relaxed": list(c.relaxed)}}
                               for c, e in zip(candidates, evs, strict=True)]})
        return {"context": ctx.to_dict(), "analyses": out,
                "selection_rule": "First candidate (most specific first) whose tier is standard or stronger; otherwise "
                                  "the first limited candidate; otherwise none. Values never influence selection."}

    def stats(self) -> dict:
        return {"entries": len(self._cache), "capacity": CACHE_EVIDENCE, "hits": self.hits, "misses": self.misses}
