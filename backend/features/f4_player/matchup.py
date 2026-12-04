"""F4 — automatic batter v bowler matchup intelligence (M4.6). Direct head-to-head evidence first, IPL + T20I
combined as separately labelled support, and clearly named broader (not head-to-head) phase evidence when the direct
sample is too small."""
from __future__ import annotations

from features.candidates import Env, caution, compare, fact, make, sample_text, usable
from features.triggers import Group
from shared.cricket import conventions as cv


def b_matchup(env: Env, g: Group) -> dict:
    _, _, bat, bowl = g.key.split(":")
    n, phase = g.innings, g.ctx[0]
    lad = env.ladder("matchup", {"batter": bat, "bowler": bowl}, venue=False)
    ref = compare(env.hist, "Direct matchup", "matchup", lad)
    pooled = lad[-1] if len(lad[-1].scope.competitions) > 1 else None
    combined = None
    if pooled and (ref is None or len(ref["competitions"]) == 1):
        combined = compare(env.hist, "Direct matchup, IPL + T20I combined", "matchup", [pooled], role="supporting")
    balls = runs = outs = 0
    for d in env.delivered(n):
        if d["batter_id"] == bat and d["bowler_id"] == bowl:
            balls += cv.is_ball_faced(d)
            runs += d["runs_batter"]
            outs += sum(w["bowler_credited"] and w["player_out_id"] == bat
                        for w in env.tl.data.dismissals.get((n, d["delivery_seq"]), []))
    facts = [fact("This match: balls", balls), fact("This match: runs", runs), fact("This match: dismissals", outs)]
    evidence = [ref, combined]
    head = f"{env.name(bat)} v {env.name(bowl)}: "
    if usable(ref):
        v = ref["values"]
        head += (f"{v['runs']} runs off {v['balls_faced']} balls, {v['dismissals']} dismissals, strike rate "
                 f"{v['strike_rate']}, dot balls {v['dot_pct']}%, {v['fours']} fours and {v['sixes']} sixes.")
        expl = f"{ref['selected_label']}: {sample_text(ref)}.{caution(ref)}"
        if ref["by_competition"]:
            expl += " By competition: " + "; ".join(f"{k.upper()} {b['observations']} balls ({b['tier']})"
                                                     for k, b in ref["by_competition"].items()) + "."
        if usable(combined):
            v2 = combined["values"]
            expl += (f" IPL + T20I combined: {v2['runs']} runs off {v2['balls_faced']} balls, {v2['dismissals']} "
                     f"dismissals, strike rate {v2['strike_rate']} (" + "; ".join(
                         f"{k.upper()} {b['observations']} balls" for k, b in combined["by_competition"].items()) + ").")
    else:
        obs = ref["observations"] if ref else 0
        head += f"no usable head-to-head history ({obs} balls before the cutoff)."
        expl = "Broader evidence below is separate (not head-to-head)."
        evidence += [compare(env.hist, "Broader: batter in this phase (not head-to-head)", "batting.phase",
                             env.ladder("batting.phase", {"player": bat, "phase": phase}, venue=False), role="broader"),
                     compare(env.hist, "Broader: bowler in this phase (not head-to-head)", "bowling.phase",
                             env.ladder("bowling.phase", {"player": bowl, "phase": phase}, venue=False), role="broader")]
    sub = {"kind": "matchup", "label": f"{env.name(bat)} v {env.name(bowl)}", "player_ids": [bat, bowl],
           "team_ids": [env.st.cur.batting_team_id, env.st.cur.bowling_team_id]}
    return make(env, g, subject=sub, headline=head, explanation=expl, facts=facts, evidence=evidence,
                signals=["new_encounter"] if g.revision == 1 else ["matchup_context_change"],
                involvement={bat: "batter", bowl: "bowler"},
                validity=[f"while {env.name(bat)} is at the crease and {env.name(bowl)} is bowling"])
