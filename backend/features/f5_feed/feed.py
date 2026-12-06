"""F5 — personalised intelligence feed (I7): selection, ranking, grouping and layout.

F5 consumes the shared M4 candidates (`IntelligenceService.generate`) and the F2 events; it never recomputes or edits
their facts, numbers or wording. Eligibility comes first (I4, already applied by M4: withheld evidence carries no
values), then candidates are ranked with

    S = 0.35U + 0.25M + 0.20C + 0.15E + 0.05N        (every dimension 0–1; weights provisional)

U user relevance (involvement and interests), M match significance, C contextual relevance (how applicable the
insight is to the current situation: its subject is involved now, its innings is live; freshness contributes but
does not replace it), E evidence quality and N novelty since the persona last looked. Evidence eligibility is a gate
before ranking. Related candidates are grouped into one card. Layout (I7): a match overview, one primary card, up
to three supporting cards, a short background list, recent events and the F6 catch-up when one is due.

Entry points (processing order):
  snapshot(st, tl, player_ids)        compact facts of the reducer state (read under the F2 match lock)
  build_feed(...) -> dict             ranked, grouped, compact feed for one persona (app.schemas.FeedResponse)
AI explanations for the selected cards are a separate request (`explanation.explain`), so the feed never waits.
"""
from __future__ import annotations

from shared.cricket.config import balls_to_overs_display
from shared.cricket.conventions import run_rate

FEED_POLICY_VERSION = "m6.1"
WEIGHTS = {"U": 0.35, "M": 0.25, "C": 0.20, "E": 0.15, "N": 0.05}
INVOLVEMENT = {"direct": 1.0, "indirect": 0.5, "general": 0.2, "low": 0.0}
SIGNIFICANCE_SCORE = {"high": 1.0, "medium": 0.6, "low": 0.3}
EVIDENCE_SCORE = {"stronger": 1.0, "standard": 0.8, "limited": 0.5, "factual": 0.5, "insufficient": 0.2}
FRESHNESS_POSITIONS = 12              # freshness halves after about one over (two replay events per delivery)
APPLICABILITY_SHARE = 0.7             # C = 0.7 applicability + 0.3 freshness
NEUTRAL_INTEREST = 0.5                # interest term when the persona chose no interests
SUPPORTING_CARDS = 3
BACKGROUND_ITEMS = 8
RECENT_EVENTS = 8
LEVEL_THRESHOLDS = (("highly_relevant", 0.60), ("supporting", 0.40))

# Category -> the persona interests it serves (F1.4). Interests weight relevance; they never exclude critical context.
INTERESTS = {
    "player.batting": {"batting", "player_performance"}, "player.bowling.pressure": {"bowling", "pressure"},
    "player.bowling": {"bowling", "player_performance"}, "player.matchup": {"matchups"},
    "player.role": {"player_performance", "historical_records"},
    "match.chase": {"pressure", "team_performance", "historical_records"},
    "match.final_over": {"pressure", "team_performance", "historical_records"},
    "match.checkpoint": {"team_performance", "historical_records"},
    "match.first_innings_outlook": {"team_performance", "historical_records"},
    "match.target": {"team_performance", "historical_records"}, "match.preview": {"team_performance", "historical_records"},
    "match": {"team_performance"},
}
SITUATION_GROUP = frozenset({"match.checkpoint", "match.first_innings_outlook", "match.phase", "match.resources",
                             "match.chase", "match.final_over"})


# ---- 1. facts from the reducer state ---------------------------------------------------------------------------
def snapshot(st, tl, player_ids) -> dict:
    """Compact, copy-only view of the state at a position: overview plus figures of the given players."""
    m = tl.data.match
    innings = [{"number": i.number, "batting_team": m["team_names"].get(i.batting_team_id), "runs": i.runs,
                "wickets": i.wickets, "overs": balls_to_overs_display(i.legal_balls, st.bpo), "target": i.target_runs,
                "legal_balls": i.legal_balls,
                "closed": i.closed} for i in st.innings]
    cur = st.cur
    live = None
    if cur is not None and not cur.closed:
        need = None if cur.target_runs is None else max(0, cur.target_runs - cur.runs)
        left = max(0, cur.max_legal_balls - cur.legal_balls)
        ph = st.cfg.phase_for_over(cur.current_over) if cur.current_over is not None else None
        live = {"phase": ph.label if ph else None, "run_rate": run_rate(cur.runs, cur.legal_balls, st.bpo),
                "runs_required": need, "balls_remaining": left if need is not None else None,
                "required_rate": None if need is None else run_rate(need, max(1, left), st.bpo),
                "batters": [f"{st.name(p)} {cur.batters[p].runs} ({cur.batters[p].balls})" for p in cur.crease
                            if p in cur.batters],
                "bowler": None if cur.bowler is None else f"{st.name(cur.bowler)} {_bowl(st, cur.bowlers[cur.bowler])}"}
    active = [] if cur is None or cur.closed else [*cur.crease, *([cur.bowler] if cur.bowler else [])]
    players = {}
    for pid in player_ids:
        lines = []
        for i in st.innings:
            if pid in i.batters:
                b = i.batters[pid]
                lines.append({"innings": i.number, "kind": "batting", "runs": b.runs, "balls": b.balls,
                              "out": b.status == "out"})
            if pid in i.bowlers:
                w = i.bowlers[pid]
                lines.append({"innings": i.number, "kind": "bowling", "runs": w.runs, "wickets": w.wickets,
                              "legal_balls": w.legal_balls})
        players[pid] = lines
    return {"status": st.status, "innings": innings, "live": live, "result": (st.result or {}).get("text"),
            "players": players, "bpo": st.bpo, "format": m["format"], "active_players": active,
            "innings_now": None if cur is None else cur.number}


def _bowl(st, w) -> str:
    return f"{w.wickets}/{w.runs} ({balls_to_overs_display(w.legal_balls, st.bpo)})"


# ---- 2. ranking ------------------------------------------------------------------------------------------------
def _interests_of(category: str) -> set[str]:
    for prefix in sorted(INTERESTS, key=len, reverse=True):
        if category == prefix or category.startswith(prefix + "."):
            return INTERESTS[prefix]
    return set()


def applicability(c: dict, now: dict) -> float:
    """How applicable a candidate is to the current situation (0-1), from the revealed state only."""
    cat, active = c["category"], set(now.get("active_players", []))
    same_innings = c["relevance"]["innings"] in (None, now.get("innings_now"))
    if cat.startswith("match."):
        return 1.0 if same_innings else 0.4
    involved = [p for p in c["related"]["player_ids"] if p in active]
    if cat == "player.matchup":
        return 1.0 if len(involved) == len(c["related"]["player_ids"]) else 0.6 if involved else 0.3
    return 1.0 if involved else 0.5 if same_innings else 0.3


def score(c: dict, ctx, position: int, last_seen: int | None, now: dict | None = None) -> tuple[dict, list[str], str]:
    """(score breakdown, actual selection reasons, user relevance) for one eligible candidate."""
    rel, reasons = ctx.relevance(c["related"]["player_ids"], c["related"]["team_ids"],
                                 team_level=c["category"].startswith("match."))
    if rel == "low":
        rel = "general"
    matched = _interests_of(c["category"]) & ctx.interests
    interest = 1.0 if matched else (NEUTRAL_INTEREST if not ctx.interests else 0.0)
    level = c["significance"]["level"]
    age = max(0, position - c["trigger"]["position"])
    new = last_seen is None or c["trigger"]["position"] > last_seen
    applies = applicability(c, now or {})
    fresh = 1 / (1 + age / FRESHNESS_POSITIONS)
    parts = {"U": 0.7 * INVOLVEMENT[rel] + 0.3 * interest, "M": SIGNIFICANCE_SCORE[level],
             "C": APPLICABILITY_SHARE * applies + (1 - APPLICABILITY_SHARE) * fresh,
             "E": EVIDENCE_SCORE[c["quality"]], "N": 1.0 if new else 0.3}
    parts = {k: round(v, 3) for k, v in parts.items()}
    parts["S"] = round(sum(WEIGHTS[k] * parts[k] for k in WEIGHTS), 3)
    if matched:
        reasons.append("Matches your interests: " + ", ".join(sorted(matched)).replace("_", " "))
    if level == "high":
        reasons.append("High match significance: " + ", ".join(c["significance"]["signals"]).replace("_", " "))
    if new and last_seen is not None:
        reasons.append("New since you last looked")
    if applies == 1.0 and c["category"].startswith("player."):
        reasons.append("Its subject is involved right now")
    if c["quality"] in ("standard", "stronger"):
        reasons.append(f"{c['quality'].capitalize()} historical evidence ({c['scope']})")
    if not reasons:
        reasons.append("General match intelligence")
    return parts, reasons, rel


def group_key(c: dict) -> str:
    cat, n = c["category"], c["relevance"]["innings"]
    if cat in SITUATION_GROUP:
        return f"inn{n}:situation"
    if cat.startswith("player.") and cat != "player.matchup" and c["related"]["player_ids"]:
        return f"player:{c['related']['player_ids'][0]}"
    return c["lifecycle"]["group_key"]


def _level(c: dict, parts: dict, rel: str) -> str:
    if c["significance"]["level"] == "high" and (rel == "direct" or c["category"].startswith("match.")):
        return "critical"
    return next((name for name, lo in LEVEL_THRESHOLDS if parts["S"] >= lo), "background")


def _gate(c: dict) -> bool:
    """Evidence quality gates the prominent slots: a candidate whose historical evidence was withheld may lead only
    when its match significance is high (its facts still stand; it carries no historical numbers)."""
    return c["quality"] != "insufficient" or c["significance"]["level"] == "high"


# ---- 3. compact cards ------------------------------------------------------------------------------------------
def _card(c: dict, parts: dict, reasons: list[str], level: str, members: list[dict], depth: str) -> dict:
    """Same facts, limitations and evidence values at every depth; depth sets the presentation (takeaway,
    explanation, uncertainty detail). Values are sent at every depth because the fan app builds its glance wording
    from them (M9.4); they are the numbers the headline already states."""
    takeaway = c["explanation"].split(". ")[0].rstrip(".") + "." if c["explanation"] else None
    ev = [{k: e[k] for k in ("evidence_id", "metric_id", "analysis", "role", "status", "tier", "selected_label",
                             "scope", "observations", "observation_unit", "distinct_matches", "recovery", "values")}
          | ({"uncertainty": e["uncertainty"]} if depth == "advanced" else {})
          for e in c["evidence"]]
    return {"id": c["id"], "category": c["category"], "level": level, "depth": depth, "headline": c["headline"],
            "takeaway": takeaway, "explanation": None if depth == "simple" else c["explanation"],
            "facts": c["facts"], "quality": c["quality"], "scope": c["scope"], "limitations": c["limitations"],
            "evidence": ev, "subject": c["subject"]["label"], "trigger": c["trigger"],
            "lifecycle": {"status": c["lifecycle"]["status"], "revision": c["lifecycle"]["revision"]},
            "dedupe_key": c["dedupe_key"], "score": parts, "reasons": reasons, "deterministic_text": True,
            "related": [{"id": m["id"], "category": m["category"], "headline": m["headline"]} for m in members]}


# ---- 4. feed ---------------------------------------------------------------------------------------------------
def build_feed(intel: dict, ctx, now: dict, events: list[dict], notifications: list[dict] | None, catch_up: dict | None,
               position: int, last_seen: int | None) -> dict:
    """Rank and lay out one persona's feed at the cursor. `events` are F2-decided events up to the cursor;
    `catch_up` is the F6 deterministic catch-up (or None)."""
    scored = []
    for c in intel["candidates"]:
        parts, reasons, rel = score(c, ctx, position, last_seen, now)
        scored.append((c, parts, reasons, _level(c, parts, rel)))
    order = sorted(scored, key=lambda x: (-x[1]["S"], -x[0]["trigger"]["position"], x[0]["id"]))
    groups: dict[str, list] = {}
    for item in order:
        groups.setdefault(group_key(item[0]), []).append(item)
    leads = list(groups.values())         # already in score order of their lead
    gated = [g for g in leads if _gate(g[0][0])]
    prominent = gated[: 1 + SUPPORTING_CARDS]
    cards = [_card(*g[0], [m[0] for m in g[1:]], ctx.depth) for g in prominent]
    rest = [g for g in leads if g not in prominent]
    feed_events = [e for e in events if e["feed"]][-RECENT_EVENTS:][::-1]
    return {
        "match_id": intel["match_id"], "position": position, "event_id": intel["event_id"], "cutoff": intel["cutoff"],
        "persona_id": ctx.persona_id, "feed_policy_version": FEED_POLICY_VERSION,
        "intel_policy_version": intel["intel_policy_version"], "depth": ctx.depth, "alerts": ctx.alerts,
        "overview": {k: now[k] for k in ("status", "innings", "live", "result")},
        "tracked": [{"player_id": p, **v, "figures": now["players"].get(p, [])} for p, v in ctx.tracked.items()],
        "teams": sorted(ctx.teams), "team_labels": {t: ctx.team_names.get(t, t) for t in ctx.teams},
        "unmatched": ctx.unmatched, "participation": ctx.participation, "watchlist_expired": ctx.watchlist_expired,
        "primary": cards[0] if cards else None, "supporting": cards[1:],
        "background": [{"id": g[0][0]["id"], "category": g[0][0]["category"], "headline": g[0][0]["headline"],
                        "level": g[0][3], "score": g[0][1]["S"], "related": len(g) - 1} for g in rest[:BACKGROUND_ITEMS]],
        "hidden": max(0, len(rest) - BACKGROUND_ITEMS),
        "events": [_event_view(e) for e in feed_events],
        "notifications": notifications,
        "catch_up": catch_up,
        "weights": WEIGHTS,
        "stats": {"candidates": len(intel["candidates"]), "groups": len(leads), "events": len(events)},
    }


def _event_view(e: dict) -> dict:
    return {k: e.get(k) for k in ("id", "position", "event_id", "innings", "type", "significance", "relevance", "title",
                                  "text", "score", "reasons", "notify", "notify_reason", "situation_id", "lifecycle")}
