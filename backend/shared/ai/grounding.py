"""Grounding checks for AI text (M6.4), shared by F5 explanations and F6 summaries.

`check()` is deterministic and conservative. It rejects known unsupported content in generated text:
  - numbers that do not appear in the evidence package (after rounding and percentage conversion);
  - evidence ids that were not supplied;
  - names of match players who are not part of the package;
  - pitch, weather, prediction, win-probability and certainty language;
  - before the match result: wording about later or final outcomes;
  - missing caution when the package marks evidence as limited;
  - (M7) a "limited sample" caution when no supplied evidence is limited (Standard evidence must not be undersold);
  - (M7) interpretive descriptors (aggressive, mounting pressure, momentum, dominance, intent, tactics) unless the
    supplied facts themselves use the word.
It cannot prove that every sentence is semantically correct: a sentence that recombines supplied facts into a wrong
claim (for example, attributing a team result to one bowler) can pass. Prompts therefore forbid causal claims, and
authoritative numbers are always rendered from the analytical output, never from the AI text.
"""
from __future__ import annotations

import re

NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w])")
FORBIDDEN = [
    (re.compile(r"\b(pitch|surface|weather|dew|humid\w*|overcast|forecast|wind)\b", re.I), "pitch or weather claim"),
    (re.compile(r"\b(win(ning)? probabilit\w*|chances? of winning|odds|favourites?|likely to win|will win|"
                r"is going to|predict\w*|guarantee\w*|certain(ly)? to|bound to)\b", re.I), "prediction or certainty"),
    (re.compile(r"\b(because of|thanks to|due to|caused|single-handedly)\b", re.I), "causal claim"),
]
FUTURE = re.compile(r"\b(went on to|eventually|final result|ended up|would go on|later (in|that) (the )?match)\b", re.I)
OVERHEDGE = re.compile(r"\b(limited sample|small sample|limited evidence|limited data|(sample|evidence|data) (size )?"
                       r"(is|was|remains) (limited|small|thin))\b", re.I)
# Interpretive descriptors the analytics never compute; allowed only when the supplied facts contain the same word stem.
DESCRIPTORS = re.compile(r"\b(aggressive\w*|attacking intent|intent|mounting|momentum|dominat\w*|tactic\w*|"
                         r"anchor(ed|ing)? the|struggl\w*|cruis\w*|collaps\w*|under pressure|pressure (is|was) "
                         r"(building|mounting))\b", re.I)
HEDGES = re.compile(r"\b(limited|small sample|few|indicative|treat with caution|cautious|only \d+|modest sample)\b", re.I)


def numbers_in(value) -> set[str]:
    """Every number in a nested structure, in the canonical forms a text may quote."""
    out: set[str] = set()
    if isinstance(value, dict):
        for v in value.values():
            out |= numbers_in(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            out |= numbers_in(v)
    elif isinstance(value, bool) or value is None:
        pass
    elif isinstance(value, (int, float)):
        out |= _forms(float(value))
    elif isinstance(value, str):
        for n in NUMBER.findall(value):
            out |= _forms(float(n))
    return out


def _forms(x: float) -> set[str]:
    forms = {_canon(x), _canon(round(x)), _canon(round(x, 1)), _canon(round(x, 2))}
    if 0 <= x <= 1:                                   # shares may be quoted as percentages
        forms |= {_canon(round(100 * x)), _canon(round(100 * x, 1))}
    return forms


def _canon(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


def check(texts: list[str], allowed: set[str], *, evidence_ids: list[str], allowed_evidence: set[str],
          known_names: set[str], allowed_names: set[str], complete: bool, limited: bool,
          any_limited: bool | None = None, supplied_text: str | None = None) -> list[str]:
    """Validation errors for generated texts (empty list: accepted).

    any_limited: whether any supplied evidence is limited (None skips the over-hedge check);
    supplied_text: the serialised package (None skips the descriptor check)."""
    errors = []
    text = " ".join(t for t in texts if t)
    for e in evidence_ids:
        if e not in allowed_evidence:
            errors.append(f"unknown evidence id {e}")
    stray = sorted({n for n in NUMBER.findall(text) if _canon(float(n)) not in allowed and not _ordinal(text, n)})
    if stray:
        errors.append("numbers not in the supplied facts: " + ", ".join(stray[:6]))
    lowered = text.lower()
    others = sorted(n for n in known_names - allowed_names if len(n) > 3 and re.search(rf"\b{re.escape(n.lower())}\b", lowered))
    if others:
        errors.append("mentions players not in the supplied facts: " + ", ".join(others[:4]))
    for rx, why in FORBIDDEN:
        m = rx.search(text)
        if m:
            errors.append(f"{why}: '{m.group(0)}'")
    if not complete and FUTURE.search(text):
        errors.append("refers to later or final outcomes before the match result")
    if limited and not HEDGES.search(text):
        errors.append("limited evidence needs cautious wording (say the sample is limited)")
    if any_limited is False and OVERHEDGE.search(text):
        errors.append(f"calls the sample limited, but no supplied evidence is limited: '{OVERHEDGE.search(text).group(0)}'")
    if supplied_text is not None:
        src = supplied_text.lower()
        bad = sorted({m.group(0).lower() for m in DESCRIPTORS.finditer(text)
                      if max(m.group(0).lower().split(), key=len)[:6] not in src})   # stem of the key word
        if bad:
            errors.append("interpretive wording the facts do not support: " + ", ".join(bad[:4]))
    return errors


def _ordinal(text: str, n: str) -> bool:
    """Small counting words written as digits in phrases like 'top 3' or '2nd' are tolerated only for 1-3."""
    return n in ("1", "2", "3") and re.search(rf"\b(top|first|second|third|{n}(st|nd|rd))\b", text, re.I) is not None
