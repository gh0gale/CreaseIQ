"""F5 — personalised intelligence feed (I7): selection, ranking, grouping, layout and the catch-up model.

F5 consumes the shared M4 candidates (`IntelligenceService.generate`) and the F2 events; it never recomputes or edits
their facts, numbers or wording. Eligibility comes first (I4, already applied by M4: withheld evidence carries no
values), then candidates are ranked with

    S = 0.35U + 0.25M + 0.20C + 0.15E + 0.05N        (every dimension 0–1; weights provisional)

U user relevance (involvement and interests), M match significance, C contextual freshness, E evidence quality and
N novelty since the persona last looked. Related candidates are grouped into one card. Layout (I7): a match overview,
one primary card, up to three supporting cards, a short background list, recent events and a catch-up when relevant.

Entry points (processing order):
  snapshot(st, tl, player_ids)        compact facts of the reducer state (read under the F2 match lock)
  build_feed(...) -> dict             ranked, grouped, compact feed for one persona (app.schemas.FeedResponse)
"""
from __future__ import annotations

from shared.cricket.config import balls_to_overs_display
from shared.cricket.conventions import run_rate

FEED_POLICY_VERSION = "m5.1"
WEIGHTS = {"U": 0.35, "M": 0.25, "C": 0.20, "E": 0.15, "N": 0.05}
INVOLVEMENT = {"direct": 1.0, "indirect": 0.5, "general": 0.2, "low": 0.0}
SIGNIFICANCE_SCORE = {"high": 1.0, "medium": 0.6, "low": 0.3}
EVIDENCE_SCORE = {"stronger": 1.0, "standard": 0.8, "limited": 0.5, "factual": 0.5, "insufficient": 0.2}
FRESHNESS_POSITIONS = 12              # C halves after about one over (two replay events per delivery)
NEUTRAL_INTEREST = 0.5                # interest term when the persona chose no interests
SUPPORTING_CARDS = 3
BACKGROUND_ITEMS = 8
RECENT_EVENTS = 8
LEVEL_THRESHOLDS = (("highly_relevant", 0.60), ("supporting", 0.40))
CATCH_UP_MIN_POSITIONS = 24           # about two overs away, or ...
CATCH_UP_EVENT_MIN_POSITIONS = 6      # ... a shorter gap that contains a significant relevant event
CATCH_UP_EVENTS = 12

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
            "players": players, "bpo": st.bpo}


def _bowl(st, w) -> str:
    return f"{w.wickets}/{w.runs} ({balls_to_overs_display(w.legal_balls, st.bpo)})"


# ---- 2. ranking ------------------------------------------------------------------------------------------------
def _interests_of(category: str) -> set[str]:
    for prefix in sorted(INTERESTS, key=len, reverse=True):
        if category == prefix or category.startswith(prefix + "."):
            return INTERESTS[prefix]
    return set()


def score(c: dict, ctx, position: int, last_seen: int | None) -> tuple[dict, list[str], str]:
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
    parts = {"U": 0.7 * INVOLVEMENT[rel] + 0.3 * interest, "M": SIGNIFICANCE_SCORE[level],
             "C": 1 / (1 + age / FRESHNESS_POSITIONS), "E": EVIDENCE_SCORE[c["quality"]], "N": 1.0 if new else 0.3}
    parts = {k: round(v, 3) for k, v in parts.items()}
    parts["S"] = round(sum(WEIGHTS[k] * parts[k] for k in WEIGHTS), 3)
    if matched:
        reasons.append("Matches your interests: " + ", ".join(sorted(matched)).replace("_", " "))
    if level == "high":
        reasons.append("High match significance: " + ", ".join(c["significance"]["signals"]).replace("_", " "))
    if new and last_seen is not None:
        reasons.append("New since you last looked")
    if c["quality"] in ("standard", "stronger"):
        reasons.append(f"{c['quality'].capitalize()} historical evidence ({c['scope']})")
    if not reasons:
        reasons.append("General match intelligence")
    return parts, reasons, rel


def _group_key(c: dict) -> str:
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
    """Same facts and limitations at every depth; depth sets the presentation (takeaway, explanation, comparisons)."""
    takeaway = c["explanation"].split(". ")[0].rstrip(".") + "." if c["explanation"] else None
    ev = [{k: e[k] for k in ("evidence_id", "metric_id", "analysis", "role", "status", "tier", "selected_label",
                             "scope", "observations", "observation_unit", "distinct_matches", "recovery")}
          | ({"values": e["values"], "uncertainty": e["uncertainty"]} if depth == "advanced" else {})
          for e in c["evidence"]]
    return {"id": c["id"], "category": c["category"], "level": level, "depth": depth, "headline": c["headline"],
            "takeaway": takeaway, "explanation": None if depth == "simple" else c["explanation"],
            "facts": c["facts"], "quality": c["quality"], "scope": c["scope"], "limitations": c["limitations"],
            "evidence": ev, "subject": c["subject"]["label"], "trigger": c["trigger"],
            "lifecycle": {"status": c["lifecycle"]["status"], "revision": c["lifecycle"]["revision"]},
            "dedupe_key": c["dedupe_key"], "score": parts, "reasons": reasons, "deterministic_text": True,
            "related": [{"id": m["id"], "category": m["category"], "headline": m["headline"]} for m in members]}


# ---- 4. feed ---------------------------------------------------------------------------------------------------
def build_feed(intel: dict, ctx, now: dict, then: dict | None, events: list[dict], notifications: list[dict] | None,
               position: int, last_seen: int | None) -> dict:
    """Rank and lay out one persona's feed at the cursor. `events` are F2-decided events up to the cursor."""
    scored = []
    for c in intel["candidates"]:
        parts, reasons, rel = score(c, ctx, position, last_seen)
        scored.append((c, parts, reasons, _level(c, parts, rel)))
    order = sorted(scored, key=lambda x: (-x[1]["S"], -x[0]["trigger"]["position"], x[0]["id"]))
    groups: dict[str, list] = {}
    for item in order:
        groups.setdefault(_group_key(item[0]), []).append(item)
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
        "teams": sorted(ctx.teams), "unmatched": ctx.unmatched, "watchlist_expired": ctx.watchlist_expired,
        "primary": cards[0] if cards else None, "supporting": cards[1:],
        "background": [{"id": g[0][0]["id"], "category": g[0][0]["category"], "headline": g[0][0]["headline"],
                        "level": g[0][3], "score": g[0][1]["S"], "related": len(g) - 1} for g in rest[:BACKGROUND_ITEMS]],
        "hidden": max(0, len(rest) - BACKGROUND_ITEMS),
        "events": [_event_view(e) for e in feed_events],
        "notifications": notifications,
        "catch_up": catch_up(ctx, then, now, events, last_seen, position),
        "weights": WEIGHTS,
        "stats": {"candidates": len(intel["candidates"]), "groups": len(leads), "events": len(events)},
    }


def _event_view(e: dict) -> dict:
    return {k: e.get(k) for k in ("id", "position", "event_id", "innings", "type", "significance", "relevance", "text",
                                  "score", "reasons", "notify")}


def catch_up(ctx, then: dict | None, now: dict, events: list[dict], last_seen: int | None, position: int) -> dict | None:
    """Missed-event model (F6 deterministic part): events in (last_seen, position] that are significant or relevant to
    the persona, the score change per innings and the tracked players' figures over the interval. AI summaries are
    M6. No catch-up for a tiny uneventful gap."""
    if last_seen is None or then is None or position <= last_seen:
        return None
    missed = [e for e in events if last_seen < e["position"] <= position]
    chosen = [e for e in missed if e["significance"] in ("important", "critical") or e["relevance"] in ("direct", "indirect")]
    gap = position - last_seen
    if gap < CATCH_UP_MIN_POSITIONS and not (gap >= CATCH_UP_EVENT_MIN_POSITIONS and chosen):
        return None
    chosen = sorted(chosen, key=lambda e: (e["significance"] == "critical", e["relevance"] == "direct"),
                    reverse=True)[:CATCH_UP_EVENTS]
    chosen.sort(key=lambda e: e["position"])
    by_innings: dict[str, list] = {}
    for e in chosen:
        by_innings.setdefault(f"Innings {e['innings']}" if e["innings"] else "Match", []).append(_event_view(e))
    before = {i["number"]: i for i in then["innings"]}
    changes = [{"innings": i["number"], "batting_team": i["batting_team"],
                "from": None if i["number"] not in before else
                f"{before[i['number']]['runs']}/{before[i['number']]['wickets']} ({before[i['number']]['overs']} ov)",
                "to": f"{i['runs']}/{i['wickets']} ({i['overs']} ov)", "closed": i["closed"]} for i in now["innings"]]
    players = []
    for pid, v in ctx.tracked.items():
        old = {(x["innings"], x["kind"]): x for x in then["players"].get(pid, [])}
        for x in now["players"].get(pid, []):
            o = old.get((x["innings"], x["kind"]))
            d = {k: x[k] - (o[k] if o else 0) for k in ("runs", "balls", "wickets", "legal_balls") if k in x}
            if any(d.values()):
                players.append({"player_id": pid, "name": v["name"], "innings": x["innings"], "kind": x["kind"],
                                "interval": d, "total": {k: x[k] for k in x if k not in ("innings", "kind")}})
    return {"from_position": last_seen, "to_position": position, "missed_events": len(missed),
            "events_by_innings": by_innings, "score_changes": changes, "players": players,
            "required_then": (then.get("live") or {}).get("runs_required"),
            "required_now": (now.get("live") or {}).get("runs_required"),
            "note": "Interval figures are for the missed period only; totals are for the match so far. "
                    "Deterministic summary; AI wording arrives in M6."}
