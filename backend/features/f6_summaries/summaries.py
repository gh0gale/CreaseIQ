"""F6 — catch-up and summaries (M6.5, M6.6).

Deterministic summaries come first and are always available; AI narration enriches them separately and falls back
to the deterministic summary. F6 reuses F2 events (it never re-detects cricket events) and F5/F4/F3 evidence
references (it never recomputes history).

Entry points (processing order):
  catch_up(ctx, then, now, events, last_seen, position) -> dict | None
      1. validate the interval (last_seen exclusive, position inclusive)
      2. missed F2 events and factual changes between the two snapshots
      3. trigger policy: significant event, completed overs (T20 about 2, ODI about 5), innings transition or the
         result; a few routine deliveries give no catch-up
      4. selection by significance and F1 relevance (important match events always stay)
      5. typed, compact summary (interval figures kept apart from match totals, innings presented separately)
  match_so_far(ctx, then, now, events, position)       first visit: the match so far, not a "you missed" claim
  post_match(ctx, now, events)                         only once the result event is revealed
  narrate(provider, summary, candidates, hist, ctx, roster_names, match_id) -> dict
      bounded package (summary facts + up to 3 relevant evidence references), shared provider, grounding checks,
      one regeneration, else deterministic fallback
"""
from __future__ import annotations

import json

from features.candidates import ai_evidence, usable
from shared.ai import grounding
from shared.ai.provider import AIProvider, GenerationRequest
from shared.cricket.conventions import run_rate

PROMPT_VERSION = "f6.summary.6"
PROGRESS_BALLS = {"t20": 12, "odi": 30}          # completed legal balls that justify a catch-up on their own
EVENT_LIMIT = {"short": 6, "contextual": 12, "expanded": 16, "result": 16, "overview": 12, "post_match": 14}
EVIDENCE_BY_DEPTH = {"simple": 1, "balanced": 2, "advanced": 3}
SIGNIFICANT = ("important", "critical")


# ---- 1. deterministic summaries --------------------------------------------------------------------------------
def catch_up(ctx, then: dict | None, now: dict, events: list[dict], last_seen: int | None, position: int) -> dict | None:
    """Catch-up for the interval (last_seen, position], or None when nothing justifies one."""
    if last_seen is None or then is None or not 0 <= last_seen < position:
        return None
    missed = [e for e in events if last_seen < e["position"] <= position]
    balls = _legal_balls(now) - _legal_balls(then)
    completed = now["status"] == "complete" and then["status"] != "complete"
    innings_change = any(e["type"] in ("innings_start", "innings_end") for e in missed)
    significant = [e for e in missed if _significant(e)]
    if completed:
        size = "result"
    elif innings_change:
        size = "expanded"
    elif balls >= PROGRESS_BALLS[now["format"]]:
        size = "contextual"
    elif significant:
        size = "short"
    else:
        return None
    return _summary("catch_up", size, ctx, then, now, missed, last_seen, position, balls)


def match_so_far(ctx, then: dict, now: dict, events: list[dict], position: int) -> dict | None:
    """First visit to a match already under way: an overview, not a claim that the fan missed something."""
    if now["status"] == "pre_match" or position <= 0:
        return None
    return _summary("match_so_far", "overview", ctx, then, now, events, 0, position, _legal_balls(now))


def post_match(ctx, now: dict, events: list[dict]) -> dict | None:
    """Personalised post-match report; available only after the result event."""
    if now["status"] != "complete":
        return None
    out = _summary("post_match", "post_match", ctx, None, now, events, 0, max(e["position"] for e in events),
                   _legal_balls(now))
    out["players"] = [{"player_id": pid, "name": v["name"], "innings": x["innings"], "kind": x["kind"], "interval": {},
                       "total": {k: x[k] for k in x if k not in ("innings", "kind")}}
                      for pid, v in ctx.tracked.items() for x in now["players"].get(pid, [])]
    return out


def _significant(e: dict) -> bool:
    return e["significance"] in SIGNIFICANT or (e["relevance"] == "direct" and e["significance"] != "routine") \
        or e.get("tracked", False)


def _legal_balls(snap: dict) -> int:
    return sum(i["legal_balls"] for i in snap["innings"])


def _summary(kind, size, ctx, then, now, events, from_pos, to_pos, balls) -> dict:
    chosen = [e for e in events if _significant(e) or e["relevance"] == "indirect"
              or (kind != "catch_up" and e["type"] in ("innings_start", "innings_end", "result"))]
    chosen = [e for e in chosen if e.get("lifecycle") != "ended" or e["relevance"] in ("direct", "indirect")]
    rank = sorted(chosen, key=lambda e: (e["significance"] == "critical", e.get("tracked", False),
                                         e["relevance"] == "direct", e["significance"] == "important"), reverse=True)
    keep = sorted(rank[:EVENT_LIMIT[size]], key=lambda e: e["position"])
    by_innings: dict[str, list] = {}
    for e in keep:
        by_innings.setdefault(f"Innings {e['innings']}" if e["innings"] else "Match", []).append(_view(e))
    before = {i["number"]: i for i in (then or {}).get("innings", [])}
    bpo = now["bpo"]
    changes = []
    for i in now["innings"]:
        b = before.get(i["number"])
        runs, wkts, lb = i["runs"] - (b["runs"] if b else 0), i["wickets"] - (b["wickets"] if b else 0), \
            i["legal_balls"] - (b["legal_balls"] if b else 0)
        if kind == "catch_up" and b and not lb and runs == 0 and wkts == 0 and b["closed"] == i["closed"]:
            continue                                  # innings untouched during the interval
        changes.append({"innings": i["number"], "batting_team": i["batting_team"],
                        "from": None if not b else f"{b['runs']}/{b['wickets']} ({b['overs']} ov)",
                        "to": f"{i['runs']}/{i['wickets']} ({i['overs']} ov)", "closed": i["closed"],
                        "interval_runs": runs, "interval_wickets": wkts, "interval_legal_balls": lb,
                        "interval_run_rate": round(run_rate(runs, lb, bpo), 2) if lb else None, "target": i["target"]})
    players = []
    for pid, v in ctx.tracked.items():
        old = {(x["innings"], x["kind"]): x for x in (then or {}).get("players", {}).get(pid, [])}
        for x in now["players"].get(pid, []):
            o = old.get((x["innings"], x["kind"]))
            d = {k: x[k] - (o[k] if o else 0) for k in ("runs", "balls", "wickets", "legal_balls") if k in x}
            if any(d.values()):
                players.append({"player_id": pid, "name": v["name"], "innings": x["innings"], "kind": x["kind"],
                                "interval": d, "total": {k: x[k] for k in x if k not in ("innings", "kind")}})
    live_then, live_now = (then or {}).get("live") or {}, now.get("live") or {}
    notes = {"catch_up": "Interval figures cover the missed period only; totals are for the match so far.",
             "match_so_far": "The match so far, from the start to this point.",
             "post_match": "Recorded result and match facts; historical comparisons describe past matches only."}
    return {"kind": kind, "size": size, "from_position": from_pos, "to_position": to_pos,
            "missed_events": len(events), "legal_balls": balls, "events_by_innings": by_innings,
            "score_changes": changes, "players": players,
            "required_then": live_then.get("runs_required"), "required_now": live_now.get("runs_required"),
            "required_rate_then": _r2(live_then.get("required_rate")), "required_rate_now": _r2(live_now.get("required_rate")),
            "situation_now": {k: live_now.get(k) for k in ("phase", "run_rate", "batters", "bowler")} if live_now else None,
            "result": now.get("result"), "note": notes[kind]}


def _view(e: dict) -> dict:
    return {k: e.get(k) for k in ("id", "position", "event_id", "innings", "type", "significance", "relevance", "title",
                                  "text", "score", "reasons", "notify", "notify_reason", "situation_id", "lifecycle")}


# ---- 2. AI narration ---------------------------------------------------------------------------------------------
SYSTEM = """You write a short personalised cricket summary for one fan of a replayed match. Use ONLY the JSON facts.
Rules:
- Every number you write must appear in the supplied facts. Do not add up or derive new numbers.
- Interval figures are for the missed period only; match totals are separate. Keep innings separate.
- Do not invent causes, tactics, intentions, pitch or weather conditions, or player attributes.
- Historical evidence describes past matches in its stated scope; never a prediction or win probability.
- Mention only players and teams in the facts. Never mention anything after the supplied end position.
- Important match events must be mentioned even if they are outside the fan's interests.
- If evidence is marked limited, say the sample is limited; never call standard or stronger evidence limited.
- Use neutral, factual verbs (scored, lost, took, needed). Do not describe style or mood (aggressive, momentum,
  mounting pressure, dominant, struggling, collapse, intent) unless the facts use that word.
- Describe dismissals, catches and milestones exactly as the event text states them; do not reassign who bowled,
  caught or batted. Do not mention replay positions or internal ids in the text.
- "You" is always the fan reading, never a player or team. Players and teams stay in the third person ("Bumrah,
  whom you follow, took 2 wickets", never "you took 2 wickets").
- evidence_ids may list supplied evidence ids, candidate ids or event ids you relied on.
Sections: what happened; what mattered to this fan; how the situation changed; what matters now (for a post-match
report: the personal takeaway). Follow the depth rule. Hard length limits (characters): headline 110,
what_happened 600, what_mattered_to_you 400, situation_change 350, what_matters_now 350; prefer fewer, sharper
sentences. Return JSON matching the schema."""
DEPTH_RULES = {"simple": "Simple: short plain sentences, no statistics jargon.",
               "balanced": "Balanced: key figures and why they mattered.",
               "advanced": "Advanced: include supported historical context with its sample and scope."}


def schema() -> dict:
    s = {"type": "string"}
    return {"type": "object", "additionalProperties": False,
            "required": ["headline", "what_happened", "what_mattered_to_you", "situation_change", "what_matters_now",
                         "evidence_ids"],
            "properties": {"headline": {**s, "maxLength": 110}, "what_happened": {**s, "maxLength": 600},
                           "what_mattered_to_you": {**s, "maxLength": 400}, "situation_change": {**s, "maxLength": 350},
                           "what_matters_now": {**s, "maxLength": 350},
                           "evidence_ids": {"type": "array", "maxItems": 4, "items": s}}}


def relevant_evidence(candidates: list[dict], ctx, hist, kind: str) -> list[dict]:
    """Up to 1-3 (by depth) candidates with usable evidence that matter to this fan: tracked players first, then the
    match situation (chase, checkpoint, outlook, completion)."""
    def rank(c):
        tracked = any(p in ctx.tracked for p in c["related"]["player_ids"])
        team = bool(set(c["related"]["team_ids"]) & ctx.teams)
        situation = c["category"] in ("match.chase", "match.checkpoint", "match.first_innings_outlook",
                                      "match.final_over", "match.complete", "match.innings_complete")
        return (tracked, team and situation, situation, c["significance"]["level"] == "high")
    pool = [c for c in candidates if any(usable(e) for e in c["evidence"])]
    pool.sort(key=rank, reverse=True)
    return [{"candidate_id": c["id"], "category": c["category"], "subject": c["subject"]["label"],
             "deterministic_headline": c["headline"],
             "evidence": [ai_evidence(e, hist) for e in c["evidence"] if usable(e)]}
            for c in pool[:EVIDENCE_BY_DEPTH[ctx.depth]]]


def _r2(x):
    return None if x is None else round(x, 2)


def narrate(provider: AIProvider, summary: dict, candidates: list[dict], hist, ctx, roster_names: set[str],
            match_id: str) -> dict:
    evidence = relevant_evidence(candidates, ctx, hist, summary["kind"])
    pkg = {"task": summary["kind"], "depth": ctx.depth, "depth_rule": DEPTH_RULES[ctx.depth],
           "fan": {"interests": sorted(ctx.interests), "follows": sorted(v["name"] for v in ctx.tracked.values()),
                   "teams": sorted(ctx.team_names.get(t, t) for t in ctx.teams)},
           "summary": {k: v for k, v in summary.items() if k != "note"}, "historical_evidence": evidence}
    allowed_ev = {e["evidence_id"] for c in evidence for e in c["evidence"]}
    allowed_ev |= {c["candidate_id"] for c in evidence}                                             # card references
    allowed_ev |= {e["id"] for evs in summary.get("events_by_innings", {}).values() for e in evs}   # event references
    allowed_nums = grounding.numbers_in(pkg)
    dumped = json.dumps(pkg, default=str)
    allowed_names = {n for n in roster_names if n in dumped}
    limited = any(e.get("tier") == "limited" for c in evidence for e in c["evidence"])
    complete = summary["result"] is not None

    def validate(o: dict) -> list[str]:
        texts = [o[k] for k in ("headline", "what_happened", "what_mattered_to_you", "situation_change",
                                "what_matters_now")]
        return grounding.check(texts, allowed_nums, evidence_ids=o["evidence_ids"], allowed_evidence=allowed_ev,
                               known_names=roster_names, allowed_names=allowed_names, complete=complete, limited=limited,
                               any_limited=limited, supplied_text=dumped)

    key = json.dumps([match_id, summary["kind"], summary["from_position"], summary["to_position"], ctx.depth,
                      pkg["fan"], sorted(allowed_ev)], default=str)
    r = provider.generate(GenerationRequest(summary["kind"], PROMPT_VERSION, SYSTEM,
                                            "Facts (JSON):\n" + dumped, schema(), key, validate))
    base = {"kind": summary["kind"], "from_position": summary["from_position"], "to_position": summary["to_position"],
            "meta": r.meta}
    if not r.ok:
        return {**base, "source": "fallback", "status": r.status, "narrative": None, "evidence_ids": [],
                "reason": "Today's AI allowance is used up; the factual summary above is complete"
                if r.status == "budget_exhausted" else "AI narration unavailable; the factual summary above is complete",
                "errors": r.errors[:3]}
    return {**base, "source": r.source, "status": "ok", "narrative": {k: r.output[k] for k in (
        "headline", "what_happened", "what_mattered_to_you", "situation_change", "what_matters_now")},
        "evidence_ids": r.output["evidence_ids"], "reason": None, "errors": []}
