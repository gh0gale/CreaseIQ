"use client";

// F1 custom fan setup (M7–M8 onboarding, compact drawer M7–M8-R). One short form instead of separate pages: name,
// a plain-language statement that proposes settings (applied only on confirmation), teams, players, interests, detail
// and alerts; every part is optional. It ends with replay recommendations from the actual F1 recommender, and "Watch"
// hands the fan and the chosen replay straight to the simulation. No account; everything stays in this browser tab.

import { ArrowRight } from "lucide-react";
import { ALERT_MODES } from "@/features/f2_events/notifications";
import { Featured, Recommended } from "@/showcase/catalogue";
import { Segmented } from "@/shared/ui";
import { Chips, DEPTHS, InterestPicker, NaturalLanguage, SearchPicker } from "./profile";
import { usePersonas } from "./personas";

function Part({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <div><h3 className="text-sm font-semibold">{title}</h3>{hint && <p className="text-xs text-muted">{hint}</p>}</div>
      {children}
    </section>
  );
}

export default function CustomFanSetup({ id, onWatch }: { id: string; onWatch: (matchId: string | null) => void }) {
  const p = usePersonas((s) => s.personas[id]);
  const names = usePersonas((s) => s.names);
  const { save, addNames } = usePersonas.getState();
  if (!p) return null;
  const set = (patch: object) => save({ ...p, ...patch });
  const follows = p.players.length + p.teams.length;
  return (
    <div className="space-y-6">
      <label className="block space-y-1"><span className="text-sm font-semibold">Name</span>
        <input className="input w-full" value={p.label} maxLength={40} onChange={(e) => set({ label: e.target.value || "Custom" })} /></label>
      <NaturalLanguage prefs={p} onApply={(next, n) => { addNames(n); save({ ...next, persona_id: p.persona_id, label: p.label }); }} />
      <Part title="Teams you follow">
        <Chips ids={p.teams} names={names} empty="No teams yet." onRemove={(x) => set({ teams: p.teams.filter((t) => t !== x) })} />
        <SearchPicker kind="team" exclude={p.teams} onPick={(x, n) => { addNames({ [x]: n }); set({ teams: [...p.teams, x] }); }} />
      </Part>
      <Part title="Players you follow" hint="Found in the full ball-by-ball archive.">
        <Chips ids={p.players} names={names} empty="No players yet." onRemove={(x) => set({ players: p.players.filter((t) => t !== x) })} />
        <SearchPicker kind="player" exclude={p.players} onPick={(x, n) => { addNames({ [x]: n }); set({ players: [...p.players, x] }); }} />
      </Part>
      <Part title="What you enjoy" hint="Shapes which insights reach the top."><InterestPicker value={p.interests} onChange={(interests) => set({ interests })} /></Part>
      <Part title="How much detail" hint={DEPTHS.find((d) => d.value === p.depth)?.hint}>
        <Segmented label="Explanation depth" value={p.depth} options={DEPTHS} onChange={(depth) => set({ depth })} />
      </Part>
      <Part title="Alerts" hint={ALERT_MODES.find((m) => m.value === p.alerts)?.hint}>
        <Segmented label="Alert mode" value={p.alerts} options={ALERT_MODES} onChange={(alerts) => set({ alerts })} />
      </Part>
      <section className="space-y-2 border-t border-line pt-5">
        <h3 className="text-sm font-semibold">Pick a match to watch as {p.label}</h3>
        {follows ? <Recommended prefs={p} onPick={(m) => onWatch(m)} /> : <p className="text-xs text-muted">Follow a team or player for recommendations, or pick a featured replay.</p>}
        {!follows && <Featured onPick={(m) => onWatch(m)} />}
        <button className="btn btn-primary w-full" onClick={() => onWatch(null)}>Watch the current match<ArrowRight size={15} aria-hidden /></button>
      </section>
    </div>
  );
}
