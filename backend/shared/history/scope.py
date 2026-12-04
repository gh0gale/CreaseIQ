"""Historical scope: which past matches may contribute evidence. The cutoff, format separation, replay-match exclusion
and metric data-quality restrictions are enforced here, once, for every historical query (I3 hard constraints).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass

from shared.history import policy

COMPETITION_FORMAT = {"ipl": "t20", "t20i": "t20", "odi": "odi"}
ERAS = ("pre2023", "2023+")
OPPOSITION_CLASSES = ("fm_v_fm", "other")


class InvalidScope(ValueError):
    """A scope that breaks a hard constraint (e.g. pooling ODI with T20). Never silently corrected."""


@dataclass(frozen=True)
class Scope:
    format: str                               # t20 | odi
    competitions: tuple[str, ...]             # sorted; IPL+T20I pooling only where the metric allows it
    cutoff: dt.date | None                    # matches must have ENDED strictly before this date (same day excluded)
    exclude_match_id: str | None              # the replay match itself
    exclude_reasons: tuple[str, ...] = ()     # metric data-quality restriction (policy.*_EXCLUDE)
    era: str | None = None                    # IPL only: pre2023 | 2023+
    venue_id: str | None = None
    opposition_class: str | None = None       # T20I only: fm_v_fm | other (Full Member status at match date)

    def __post_init__(self):
        if not self.competitions:
            raise InvalidScope("at least one competition is required")
        formats = {COMPETITION_FORMAT.get(c) for c in self.competitions}
        if None in formats:
            raise InvalidScope(f"unknown competition in {self.competitions}")
        if formats != {self.format}:
            raise InvalidScope("ODI and T20 statistics are never pooled; competitions must share one format")
        if self.era is not None and self.era not in ERAS:
            raise InvalidScope(f"era must be one of {ERAS}")
        if self.opposition_class is not None and self.opposition_class not in OPPOSITION_CLASSES:
            raise InvalidScope(f"opposition_class must be one of {OPPOSITION_CLASSES}")

    def key(self) -> dict:
        d = asdict(self)
        d["cutoff"] = self.cutoff.isoformat() if self.cutoff else None
        d["competitions"] = list(self.competitions)
        d["exclude_reasons"] = list(self.exclude_reasons)
        return d

    def describe(self) -> str:
        parts = [" + ".join(c.upper() for c in self.competitions)]
        if self.era:
            parts.append("IPL " + ("before 2023" if self.era == "pre2023" else "2023 onwards"))
        if self.opposition_class:
            parts.append("T20Is between Full Members" if self.opposition_class == "fm_v_fm"
                         else "T20Is not between two Full Members")
        if self.venue_id:
            parts.append("at this venue")
        parts.append(f"matches completed before {self.cutoff.isoformat()}" if self.cutoff else "full archive (no replay cutoff)")
        return ", ".join(parts)


def _both_full_members_sql() -> tuple[str, dict]:
    params, terms = {}, {"team1_id": [], "team2_id": []}
    for i, (team, since) in enumerate(sorted(policy.FULL_MEMBERS.items())):
        params[f"fm_t{i}"], params[f"fm_d{i}"] = team, since
        for col in terms:
            terms[col].append(f"(m.{col} = $fm_t{i} AND m.start_date >= $fm_d{i})")
    return "(" + " AND ".join("(" + " OR ".join(t) + ")" for t in terms.values()) + ")", params


def matches_cte(scope: Scope) -> tuple[str, dict]:
    """`hm` CTE: the historical matches allowed for this scope. Named parameters only (no user text in SQL)."""
    params: dict = {"h_format": scope.format, "h_comps": list(scope.competitions),
                    "h_cutoff": scope.cutoff, "h_excl_match": scope.exclude_match_id or "",
                    "h_excl_reasons": list(scope.exclude_reasons) or [""]}
    where = ["m.format = $h_format", "list_contains($h_comps, m.competition_id)",
             "($h_cutoff IS NULL OR m.end_date < $h_cutoff)", "m.match_id <> $h_excl_match",
             "NOT list_has_any(m.replay_ineligibility_reasons, $h_excl_reasons)"]
    if scope.era:
        params["h_era_split"] = policy.IPL_ERA_SPLIT
        op = ">=" if scope.era == "2023+" else "<"
        where.append(f"(m.competition_id <> 'ipl' OR m.start_date {op} $h_era_split)")
    if scope.venue_id:
        params["h_venue"] = scope.venue_id
        where.append("m.venue_id = $h_venue")
    if scope.opposition_class:
        expr, p = _both_full_members_sql()
        params.update(p)
        where.append(f"(m.competition_id <> 't20i' OR {'' if scope.opposition_class == 'fm_v_fm' else 'NOT '}{expr})")
    sql = ("hm AS (SELECT m.match_id, m.competition_id, m.start_date, m.venue_id, m.team1_id, m.team2_id "
           "FROM matches m WHERE " + " AND ".join(where) + ")")
    return sql, params


def is_full_member_match(team1: str, team2: str, on: dt.date) -> bool:
    fm = policy.FULL_MEMBERS
    return all(t in fm and on >= fm[t] for t in (team1, team2))


def era_of(competition: str, on: dt.date) -> str | None:
    if competition != "ipl":
        return None
    return "2023+" if on >= policy.IPL_ERA_SPLIT else "pre2023"
