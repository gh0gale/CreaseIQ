"""F5 — personalised AI explanations for the cards a persona sees (M6.3).

Entry point:
  explain(provider, intel, hist, tl, ctx, card_ids, position, roster_names) -> list[dict]
    for each requested card (the client asks for its primary and supporting cards; ids are resolved here):
      1. eligibility: the card needs usable historical evidence; otherwise the deterministic text stands
         (factual cards, insufficient evidence: no withheld value ever reaches the model)
      2. revision facts: the candidate and its complementary cards are taken as at its revision trigger position, so
         one explanation is valid for the whole revision and never contains facts from later positions
      3. bounded evidence package: live facts, eligible evidence per metric (values, sample, scope, uncertainty,
         numerator/denominator from the evidence record), complementary evidence of grouped cards, fan focus, depth
      4. shared provider (cache keyed by dataset, policies, prompt, evidence, analytical context, depth and focus)
      5. grounding validation (shared.ai.grounding) with one regeneration; otherwise deterministic fallback
The AI output never replaces authoritative numbers: the frontend renders fact tiles from the analytical output.
"""
from __future__ import annotations

import json

from features.candidates import ai_evidence, usable
from features.f5_feed.feed import group_key
from features.triggers import trace
from shared.ai import grounding
from shared.ai.provider import AIProvider, GenerationRequest
from shared.history.policy import POLICY_VERSION

PROMPT_VERSION = "f5.explain.5"
MAX_CARDS = 4
RELATED_CONTEXT = 2
EXPLANATION_CHARS = {"simple": 300, "balanced": 520, "advanced": 800}
DEPTH_RULES = {
    "simple": "Simple: plain words, no jargon, one clear takeaway; keep the key caution.",
    "balanced": "Balanced: the relevant statistic, why it matters in this situation, and the sample in brief.",
    "advanced": "Advanced: metric scope, comparison and sample size, uncertainty and methodological limitations.",
}
SYSTEM = """You explain cricket intelligence to one fan during a replayed match. Use ONLY the JSON facts supplied.
Rules:
- Every number you write must appear in the supplied facts. Do not compute new numbers.
- Historical figures describe past matches in the stated scope and sample; never present them as predictions,
  win probabilities, or certainties. Historical outcome shares are historical frequencies.
- Never claim causes (a bowler did not cause past wins), tactics, intentions, pitch or weather conditions, or player
  attributes that are not supplied. Never mention events after the supplied position.
- Mention only players and teams named in the facts.
- The card's own figures (score, runs, balls, strike rate, wickets in this match) describe THIS match only. Never
  attach a historical scope to them (no "in past matches", "before <date>", "from 2023 onwards", "at this venue"
  history). Historical scope phrases belong only to evidence items, and each evidence figure keeps its own scope.
- Each evidence item names its subject and metric. Attribute every number only to that subject, metric and event;
  never move a figure to a different player, team, metric or dismissal.
- Say the sample is limited only when an evidence item's tier is "limited". Describe standard or stronger evidence
  without that caution.
- Use neutral, factual verbs (scored, conceded, faced, took, needed). Do not describe style or mood (aggressive,
  under pressure, momentum, dominant, struggling, intent, tactics) unless the facts use that word.
- Add value beyond restating numbers. The fan already sees the card's facts and evidence figures as tiles, so do not
  list them again. Say what the evidence means at this moment, connect complementary evidence when supplied, and say
  why it matters to the fan's follows and interests. Quote only the numbers that carry the point (simple: at most
  1, balanced: at most 2, advanced: at most 4).
- Describe the scope in plain words (for example "in past IPL meetings", "IPL and T20I combined"). Do not mention
  replay positions, evidence ids, candidate ids or internal labels.
- "focus" is one sentence addressed to the fan ("you"), saying why this matters to them now.
- "You" is always the fan watching, never a player or team. Players and teams stay in the third person ("you follow
  Kohli; he has scored 40", never "you have scored 40").
- Keep the depth rules.
Return JSON matching the schema. evidence_ids must be ids from the supplied evidence."""


def schema(depth: str) -> dict:
    s = {"type": "string"}
    return {"type": "object", "additionalProperties": False,
            "required": ["headline", "explanation", "observations", "evidence_ids", "focus"],
            "properties": {
                "headline": {**s, "maxLength": 110, "description": "Concise, natural headline"},
                "explanation": {**s, "maxLength": EXPLANATION_CHARS[depth]},
                "observations": {"type": "array", "maxItems": 3, "items": {
                    "type": "object", "additionalProperties": False, "required": ["text", "evidence_ids"],
                    "properties": {"text": {**s, "maxLength": 200},
                                   "evidence_ids": {"type": "array", "maxItems": 3, "items": s}}}},
                "evidence_ids": {"type": "array", "maxItems": 6, "items": s},
                "focus": {**s, "maxLength": 120, "description": "Why this matters for this fan"}}}


# ---- entry point -----------------------------------------------------------------------------------------------
def explain(provider: AIProvider, intel, hist, tl, ctx, card_ids: list[str], position: int,
            roster_names: set[str]) -> list[dict]:
    now = {c["id"]: c for c in intel.generate(tl, position)["candidates"]}
    out = []
    for cid in list(dict.fromkeys(card_ids))[:MAX_CARDS]:
        c = now.get(cid)
        if c is None:                                 # stale request: the card is not active at this position
            out.append(_fallback({"id": cid, "headline": None}, "the card is not active at this position", "stale"))
            continue
        if not any(usable(e) for e in c["evidence"]):
            why = ("historical evidence is insufficient, so only the factual wording is shown"
                   if c["quality"] == "insufficient" else "factual card: no historical evidence to interpret")
            out.append(_fallback(c, why, "not_applicable"))
            continue
        if not provider.may_answer:                   # no model and no stored text: skip building the package
            out.append(_fallback(c, _reason("unavailable"), "unavailable"))
            continue
        anchor_key, anchor_pos = anchor(tl, c, position)
        resp_at = intel.generate(tl, anchor_pos)
        at = {x["dedupe_key"]: x for x in resp_at["candidates"]}.get(anchor_key, c)
        # complementary cards as at the same trigger: the package (and its cache key) stays fixed for the whole
        # revision and never mixes in facts from later positions when a sibling card revises
        related = [x for x in resp_at["candidates"] if x["dedupe_key"] != c["dedupe_key"]
                   and group_key(x) == group_key(c) and any(usable(e) for e in x["evidence"])][:RELATED_CONTEXT]
        pkg = package(at, related, ctx, resp_at, hist, ctx.depth)
        out.append(_generate(provider, c, at, pkg, ctx, roster_names, tl, position))
    return out


# Revisions of these cards follow routine progress (an over, a balls-faced step); their AI explanation is reused,
# anchored to the earlier revision, until the change is material. Other categories revise only on material changes.
ROUTINE_REVISIONS = frozenset({
    "match.chase", "match.checkpoint", "match.first_innings_outlook", "match.progression.rapid_scoring",
    "match.progression.scoring_restriction", "match.progression.required_rate_change", "player.batting.current"})
MATERIAL_BALLS = {"t20": 12, "odi": 30}           # same progress threshold as the F6 contextual catch-up


def anchor(tl, c: dict, position: int) -> tuple[str, int]:
    """(dedupe key, trigger position) of the revision whose explanation this card shows.

    Deterministic in the revision sequence (never in the viewing path): walking the group's revisions in order, a
    revision becomes the new anchor when, since the current anchor, a wicket fell, the phase changed, or at least
    MATERIAL_BALLS legal balls were bowled. A reused explanation is labelled with its anchor ("as at")."""
    if c["category"] not in ROUTINE_REVISIONS or "#" not in (c.get("dedupe_key") or ""):
        return c.get("dedupe_key"), c["trigger"]["position"]
    gkey, rev = c["dedupe_key"].rsplit("#", 1)
    g = trace(tl, position).active.get(gkey)
    if g is None or g.revision != int(rev):
        return c["dedupe_key"], c["trigger"]["position"]
    revs = [(s["revision"], s["from_position"]) for s in g.superseded] + [(g.revision, g.trigger_position)]
    limit, cfg = MATERIAL_BALLS[tl.data.match["format"]], tl.data.config
    def mark(pos: int) -> tuple:                     # (innings, legal balls, wickets, phase) after the event at pos
        ev = tl.events[pos]
        inn = tl.data.deliveries.get(ev.innings, []) if ev.innings else []
        done = inn[: ev.seq if ev.kind == "delivery" else max(ev.seq - 1, 0) if ev.kind == "stage"
                   else len(inn) if ev.kind == "innings_end" else 0]
        last = done[-1] if done else None
        phase = cfg.phase_for_over(last["over_index"]) if last else None
        return (ev.innings, last["legal_ball_in_innings"] if last else 0, sum(d["wicket_count"] for d in done),
                phase.key if phase else None)
    a_rev, a_pos = revs[0]
    a = mark(a_pos)
    for r, pos in revs[1:]:
        m = mark(pos)
        if m[0] != a[0] or m[2] != a[2] or m[3] != a[3] or m[1] - a[1] >= limit:
            a_rev, a_pos, a = r, pos, m
    return f"{gkey}#{a_rev}", a_pos


def package(c: dict, related: list[dict], ctx, resp_at: dict, hist, depth: str) -> dict:
    """Bounded, typed evidence package for one card (no raw match data, no withheld values)."""
    rel, reasons = ctx.relevance(c["related"]["player_ids"], c["related"]["team_ids"],
                                 team_level=c["category"].startswith("match."))
    k = resp_at["context"]
    return {
        "task": "explain_card", "depth": depth, "depth_rules": DEPTH_RULES[depth],
        "fan": {"interests": sorted(ctx.interests), "relation": rel, "reasons": reasons,
                "follows": sorted(v["name"] for v in ctx.tracked.values())},
        "match": {"competition": k.get("competition"), "format": k.get("format"), "cutoff": resp_at["cutoff"],
                  "batting_team": ctx.team_names.get(k.get("batting_team_id")),
                  "bowling_team": next((n for t, n in ctx.team_names.items() if t != k.get("batting_team_id")), None),
                  "position": c["trigger"]["position"], "facts_as_of": c["validity"]["facts_as_of"],
                  "innings": k.get("innings"), "phase": k.get("phase"), "runs_required": k.get("runs_required"),
                  "balls_remaining": k.get("balls_remaining"), "wickets_fallen": k.get("wickets")},
        "card": _card_facts(c, hist),
        "complementary": [_card_facts(r, hist) for r in related if any(usable(e) for e in r["evidence"])],
    }


def _card_facts(c: dict, hist) -> dict:
    return {"candidate_id": c["id"], "category": c["category"], "subject": c["subject"]["label"],
            "deterministic_headline": c["headline"], "deterministic_explanation": c["explanation"],
            "facts": [{"label": f["label"], "value": f["value"], "kind": f["kind"]} for f in c["facts"]],
            "limitations": c["limitations"][:6], "evidence": [ai_evidence(e, hist) for e in c["evidence"]]}


# ---- generation and validation ---------------------------------------------------------------------------------
def _generate(provider: AIProvider, current: dict, at: dict, pkg: dict, ctx, roster_names: set[str], tl,
              position: int) -> dict:
    allowed_ev = {e["evidence_id"] for card in (pkg["card"], *pkg["complementary"]) for e in card["evidence"]
                  if e.get("status") != "withheld"}
    allowed_nums = grounding.numbers_in(pkg)
    allowed_names = {current["subject"]["label"], *(v["name"] for v in ctx.tracked.values()),
                     *(card["subject"] for card in pkg["complementary"])}
    dumped = json.dumps([pkg["card"], pkg["complementary"]])
    allowed_names |= {n for n in roster_names if n in dumped}
    limited = any(usable(e) and e["tier"] == "limited" for e in at["evidence"] if e["role"] == "primary")
    any_limited = any(e.get("tier") == "limited" for card in (pkg["card"], *pkg["complementary"])
                      for e in card["evidence"])
    supplied = json.dumps(pkg, default=str)

    def validate(o: dict) -> list[str]:
        texts = [o["headline"], o["explanation"], o["focus"], *(x["text"] for x in o["observations"])]
        ids = [*o["evidence_ids"], *(i for x in o["observations"] for i in x["evidence_ids"])]
        return grounding.check(texts, allowed_nums, evidence_ids=ids, allowed_evidence=allowed_ev,
                               known_names=roster_names, allowed_names=allowed_names, complete=False, limited=limited,
                               any_limited=any_limited, supplied_text=supplied)

    key = json.dumps([tl.data.match["match_id"], pkg["match"]["cutoff"], at["dedupe_key"], POLICY_VERSION,
                      at["evidence"] and [(e["evidence_id"], e["tier"], e["values"]) for e in at["evidence"]],
                      [r["candidate_id"] for r in pkg["complementary"]], pkg["depth"], pkg["fan"]], default=str)
    req = GenerationRequest("explanation", PROMPT_VERSION, SYSTEM,
                            "Facts (JSON):\n" + json.dumps(pkg, default=str), schema(pkg["depth"]), key, validate)
    r = provider.generate(req)
    if not r.ok:
        fb = _fallback(current, _reason(r.status), r.status)
        return {**fb, "meta": r.meta, "errors": r.errors[:3]}
    o = r.output
    return {"id": current["id"], "dedupe_key": current["dedupe_key"], "source": r.source, "status": "ok",
            "headline": o["headline"], "explanation": o["explanation"], "observations": o["observations"],
            "evidence_ids": o["evidence_ids"], "focus": o["focus"], "limitations": current["limitations"],
            "as_of": {"position": at["trigger"]["position"], **at["validity"]["facts_as_of"]},
            "reason": None, "meta": r.meta, "errors": []}


def _fallback(c: dict, reason: str, status: str) -> dict:
    return {"id": c["id"], "dedupe_key": c.get("dedupe_key"), "source": "fallback", "status": status,
            "headline": c["headline"], "explanation": c.get("explanation"), "observations": [], "evidence_ids": [],
            "focus": None, "limitations": c.get("limitations", []), "as_of": None, "reason": reason, "meta": {},
            "errors": []}


def _reason(status: str) -> str:
    return {"unavailable": "AI is not configured; showing the verified factual explanation",
            "busy": "AI is busy; showing the verified factual explanation",
            "timeout": "AI timed out; showing the verified factual explanation",
            "rate_limited": "AI rate limit reached; showing the verified factual explanation",
            "budget_exhausted": "Today's AI allowance is used up; showing the verified factual explanation",
            "invalid_output": "AI output failed grounding checks; showing the verified factual explanation",
            }.get(status, "AI unavailable; showing the verified factual explanation")
