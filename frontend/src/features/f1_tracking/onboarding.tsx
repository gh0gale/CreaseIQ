"use client";

// F1 onboarding (M7–M8), route /start. Choose a preset fan (their actual approved preferences, shown as they are) or
// build your own in four skippable steps: teams, players, interests, depth and alerts; a plain-language statement can
// fill them in (proposal first, applied only on confirmation). It ends with replay recommendations from the actual F1
// recommender, then opens the workspace with that fan and replay. No account; everything stays in this browser tab.

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, Check, UserPlus } from "lucide-react";
import { api, type PresetPersona } from "@/lib/api";
import { BRAND } from "@/shared/brand";
import { Empty, ErrorNote, Segmented, Skeleton, Wordmark } from "@/shared/ui";
import { human } from "@/shared/cricket";
import { ALERT_MODES } from "@/features/f2_events/notifications";
import { Featured, Recommended } from "@/showcase/catalogue";
import { useWorkspace } from "@/showcase/store";
import { Chips, DEPTHS, INTEREST_LABEL, InterestPicker, NaturalLanguage, SearchPicker } from "./profile";
import { usePersonas } from "./personas";

const NEEDS: Record<string, string> = {
  aarav: "Wants depth: matchups, bowling, pressure and history, with every relevant alert.",
  rajesh: "Busy, follows his team: simple explanations, only the big moments, and a catch-up when he returns.",
  neha: "Follows one player closely: batting and player involvement, balanced detail.",
  neutral: "No follows: the match's most significant moments, balanced detail.",
};
const STEPS = ["Teams", "Players", "Interests", "Depth and alerts", "Replay"] as const;

function PresetCard({ p, onPick }: { p: PresetPersona; onPick: () => void }) {
  const x = p.preferences;
  const follows = [...x.players, ...x.teams].map((id) => p.names[id] ?? id);
  return (
    <button onClick={onPick} className="group flex flex-col gap-2 rounded-2xl border border-line bg-panel p-4 text-left transition-colors hover:border-accent/50">
      <span className="flex items-center justify-between"><span className="text-base font-semibold">{x.label}</span><ArrowRight size={16} className="text-muted group-hover:text-accent" aria-hidden /></span>
      <span className="text-xs text-muted">{NEEDS[x.persona_id] ?? ""}</span>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-[11px]">
        <dt className="text-muted">Follows</dt><dd>{follows.join(", ") || "Nobody yet"}</dd>
        <dt className="text-muted">Interests</dt><dd>{x.interests.map((i) => INTEREST_LABEL[i] ?? human(i)).join(", ") || "None"}</dd>
        <dt className="text-muted">Detail</dt><dd className="capitalize">{x.depth}</dd>
        <dt className="text-muted">Alerts</dt><dd className="capitalize">{x.alerts}</dd>
      </dl>
    </button>
  );
}

export default function Onboarding() {
  const router = useRouter();
  const [presets, setPresets] = useState<PresetPersona[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [id, setId] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const p = usePersonas((s) => (id ? s.personas[id] : undefined));
  const names = usePersonas((s) => s.names);
  useEffect(() => {
    api<PresetPersona[]>("/api/personas/presets")
      .then((x) => { setPresets(x); usePersonas.getState().seed(x); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Backend unreachable"));
  }, []);
  const custom = id?.startsWith("custom-") ?? false;
  const open = (matchId: string) => {
    if (!id) return;
    const ws = useWorkspace.getState();
    ws.setGuide(null); ws.setMatch(matchId); ws.setPersonas(id); ws.setMode("companion");
    router.push("/experience");
  };
  const { save, addNames } = usePersonas.getState();
  const set = (patch: object) => p && save({ ...p, ...patch });

  if (!id || !p) {
    return (
      <main className="mx-auto max-w-5xl space-y-8 px-4 py-8">
        <header className="flex items-center justify-between"><Link href="/" aria-label={`${BRAND.name} home`}><Wordmark /></Link><span className="text-xs text-muted">No account needed</span></header>
        <div className="space-y-1"><h1 className="text-2xl font-semibold">Who is watching?</h1><p className="text-sm text-muted">Pick a fan to see the companion through their eyes, or set up your own. Fans are preference inputs; the same engine serves every one of them.</p></div>
        {error && <ErrorNote message={`${error}. Start the backend and reload.`} />}
        {!presets && !error && <Skeleton lines={4} />}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {presets?.map((x) => <PresetCard key={x.preferences.persona_id} p={x} onPick={() => { setId(x.preferences.persona_id); setStep(4); }} />)}
          <button onClick={() => { setId(usePersonas.getState().addCustom()); setStep(0); }}
            className="flex flex-col items-start gap-2 rounded-2xl border border-dashed border-accent/40 p-4 text-left hover:bg-accent/5">
            <UserPlus className="text-accent" size={20} aria-hidden /><span className="text-base font-semibold">Create your own</span>
            <span className="text-xs text-muted">Choose teams, players, interests, detail and alerts. Every step can be skipped.</span>
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-2xl space-y-6 px-4 py-8">
      <header className="flex items-center justify-between"><Link href="/" aria-label={`${BRAND.name} home`}><Wordmark /></Link>
        <button className="text-xs text-muted hover:text-fg" onClick={() => { setId(null); setStep(0); }}>Choose a different fan</button></header>
      {custom && (
        <ol className="flex gap-1.5" aria-label="Setup steps">
          {STEPS.map((s, i) => <li key={s} className="flex-1"><div className={`h-1 rounded ${i <= step ? "bg-accent" : "bg-white/10"}`} /><span className={`mt-1 block text-[10px] ${i === step ? "text-fg" : "text-muted"}`}>{s}</span></li>)}
        </ol>
      )}
      {step === 0 && (
        <section className="space-y-4">
          <div><h1 className="text-xl font-semibold">Which teams do you follow?</h1><p className="text-sm text-muted">Optional. Or describe yourself in one sentence and we will suggest everything.</p></div>
          <NaturalLanguage prefs={p} onApply={(next, n) => { addNames(n); save({ ...next, persona_id: p.persona_id, label: p.label }); }} />
          <Chips ids={p.teams} names={names} empty="No teams selected." onRemove={(x) => set({ teams: p.teams.filter((t) => t !== x) })} />
          <SearchPicker kind="team" exclude={p.teams} onPick={(x, n) => { addNames({ [x]: n }); set({ teams: [...p.teams, x] }); }} />
        </section>
      )}
      {step === 1 && (
        <section className="space-y-4">
          <div><h1 className="text-xl font-semibold">Which players do you follow?</h1><p className="text-sm text-muted">Optional. Players are found in the full ball-by-ball archive.</p></div>
          <Chips ids={p.players} names={names} empty="No players selected." onRemove={(x) => set({ players: p.players.filter((t) => t !== x) })} />
          <SearchPicker kind="player" exclude={p.players} onPick={(x, n) => { addNames({ [x]: n }); set({ players: [...p.players, x] }); }} />
        </section>
      )}
      {step === 2 && (
        <section className="space-y-4">
          <div><h1 className="text-xl font-semibold">What do you enjoy following?</h1><p className="text-sm text-muted">Optional. Interests shape which insights reach the top.</p></div>
          <InterestPicker value={p.interests} onChange={(interests) => set({ interests })} />
        </section>
      )}
      {step === 3 && (
        <section className="space-y-5">
          <div><h1 className="text-xl font-semibold">How much detail, and how many alerts?</h1></div>
          <div className="space-y-1.5"><p className="text-sm font-medium">Explanations</p><Segmented label="Explanation depth" value={p.depth} options={DEPTHS} onChange={(depth) => set({ depth })} />
            <p className="text-xs text-muted">{DEPTHS.find((d) => d.value === p.depth)?.hint}</p></div>
          <div className="space-y-1.5"><p className="text-sm font-medium">Alerts</p><Segmented label="Alert mode" value={p.alerts} options={ALERT_MODES} onChange={(alerts) => set({ alerts })} />
            <p className="text-xs text-muted">{ALERT_MODES.find((m) => m.value === p.alerts)?.hint}</p></div>
          <label className="block space-y-1 text-sm"><span className="font-medium">Name this fan</span>
            <input className="input w-full" value={p.label} maxLength={40} onChange={(e) => set({ label: e.target.value || "Custom" })} /></label>
        </section>
      )}
      {step === 4 && (
        <section className="space-y-5">
          <div><h1 className="text-xl font-semibold">Pick a replay for {p.label}</h1><p className="text-sm text-muted">Recommended from the players and teams actually in each recorded match.</p></div>
          <div className="space-y-2"><p className="label">Recommended</p>{p.players.length || p.teams.length ? <Recommended prefs={p} onPick={open} /> : <Empty>No follows, so any replay works. Featured matches below.</Empty>}</div>
          <div className="space-y-2"><p className="label">Featured</p><Featured onPick={open} /></div>
        </section>
      )}
      {custom && step < 4 && (
        <div className="flex gap-2">
          <button className="btn" disabled={step === 0} onClick={() => setStep(step - 1)}><ArrowLeft size={14} aria-hidden />Back</button>
          <button className="btn ml-auto" onClick={() => setStep(step + 1)}>Skip</button>
          <button className="btn btn-primary" onClick={() => setStep(step + 1)}>{step === 3 ? <><Check size={14} aria-hidden />Done</> : <>Next<ArrowRight size={14} aria-hidden /></>}</button>
        </div>
      )}
    </main>
  );
}
