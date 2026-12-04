"""F4 — historical role derivation (M4.3). Roles come from documented usage-share rules over eligible past usage
before the replay cutoff (features/policy.py BATTING_ROLES / BOWLING_ROLES), never from reputation. Several roles can
apply; none is forced."""
from __future__ import annotations

from features import policy as ip
from features.candidates import Env, caution, compare, make, player_subject, sample_text, usable, value
from features.triggers import Group


def _team_of(env: Env, pid: str) -> str | None:
    r = env.st.roster.get(pid)
    return r["team_id"] if r else None


def derive_roles(ref: dict | None, rules) -> list[dict]:
    if not usable(ref):
        return []
    v = ref["values"]
    return [{"role": role, "basis": f"{field.removesuffix('_pct').replace('_', ' ')}: {v[field]}% (rule ≥ {lo:.0f}%)"}
            for role, field, lo in rules if v.get(field) is not None and v[field] >= lo]


def role_evidence(env: Env, pid: str, batting: bool) -> tuple[dict | None, list[dict]]:
    metric = "player.batting_usage" if batting else "player.bowling_usage"
    ref = compare(env.hist, "Historical batting usage" if batting else "Historical bowling usage", metric,
                  env.ladder(metric, {"player": pid}, venue=False))
    return ref, derive_roles(ref, ip.BATTING_ROLES if batting else ip.BOWLING_ROLES)


def b_role(env: Env, g: Group) -> dict:
    pid = g.key.split(":", 1)[1]
    i = env.st.cur
    batting = pid in i.batters
    ref, roles = role_evidence(env, pid, batting)
    kind = "batting" if batting else "bowling"
    head = f"{env.name(pid)}: historical {kind} role evidence unavailable (too few eligible innings)."
    expl = "Roles are derived only from eligible past usage before the replay cutoff."
    if usable(ref):
        n = value(ref, "innings") or value(ref, "bowling_innings")
        rl = ", ".join(r["role"] for r in roles) or "no dominant role under the documented rules"
        head = f"{env.name(pid)} — {kind} roles from {n} past innings: {rl}."
        expl = (f"{'; '.join(r['basis'] for r in roles) or 'No usage share met a role threshold'}. {sample_text(ref)}."
                f"{caution(ref)} Describes past usage, not reputation or current plans.")
    sub = player_subject(env, pid, _team_of(env, pid))
    sub["roles"] = roles
    return make(env, g, subject=sub, headline=head, explanation=expl, facts=[], evidence=[ref],
                involvement={pid: "batter" if batting else "bowler"},
                validity=[f"while {env.name(pid)} is {'at the crease' if batting else 'bowling'}"])
