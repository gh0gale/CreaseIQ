"use client";

// Landing page (M7–M8), route /. Problem, solution and the Track / Understand / Analyse pillars, with entry points into
// the guided demo, persona selection, custom onboarding, the replay catalogue and Behind the Intelligence. The preview
// card is real application output (the feed for Aarav at a fixed replay moment), not an illustration.

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, BarChart3, BellRing, Columns2, Cpu, Eye, LayoutList, Moon, PlayCircle, Sparkles, UserRound } from "lucide-react";
import { api, apiPost, type FeedResponse, type PresetPersona } from "@/lib/api";
import { BRAND } from "@/shared/brand";
import { TierBadge } from "@/shared/evidence-explorer";
import { Skeleton, Wordmark } from "@/shared/ui";
import { startGuide } from "./guide";
import { type Mode, useWorkspace } from "./store";

const PREVIEW = { matchId: "1473458", position: 40, persona: "aarav" };
const PROBLEMS = [
  ["Tracking", "Following the players and teams you care about across a fast-moving match."],
  ["Meaning", "Knowing whether a changing situation is ordinary or significant."],
  ["Context", "Finding the history that actually applies to this moment."],
  ["Catching up", "Understanding what you missed, not just the new score."],
];
const PILLARS = [
  { icon: Eye, title: "Track", text: "Follow players and teams, add anyone in today's match, and get alerts at the level you choose.", points: ["Live involvement", "Alerts by mode", "Catch-up on return"] },
  { icon: Sparkles, title: "Understand", text: "Each moment is explained for you: what changed, why it matters, at the depth you prefer.", points: ["Personal ranking", "Grounded AI explanations", "Why am I seeing this?"] },
  { icon: BarChart3, title: "Analyse", text: "Comparable situations from real ball-by-ball history, with the sample and limits always shown.", points: ["Matchups and phases", "Chase benchmarks", "Evidence you can inspect"] },
];

function Preview() {
  const [f, setF] = useState<FeedResponse | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    api<PresetPersona[]>("/api/personas/presets")
      .then((ps) => {
        const prefs = ps.find((p) => p.preferences.persona_id === PREVIEW.persona)?.preferences;
        if (!prefs) throw new Error("no preset");
        return apiPost<FeedResponse>(`/api/replay/${PREVIEW.matchId}/feed`, { preferences: prefs, position: PREVIEW.position });
      })
      .then(setF).catch(() => setFailed(true));
  }, []);
  const c = f?.supporting.find((x) => x.category === "player.matchup") ?? f?.primary;
  const inn = f?.overview.innings.at(-1);
  return (
    <div className="rounded-[1.75rem] border border-white/10 bg-bg p-4 shadow-2xl shadow-black/50">
      <div className="mb-3 flex items-center justify-between"><Wordmark size="sm" /><span className="text-[10px] text-muted">Aarav · Match Replay</span></div>
      {failed && <p className="text-xs text-muted">Start the backend to see a live preview.</p>}
      {!f && !failed && <Skeleton lines={5} />}
      {f && inn && (
        <div className="space-y-3">
          <div className="flex items-baseline justify-between rounded-xl border border-line bg-panel px-3 py-2">
            <span className="text-sm">{inn.batting_team}</span><span className="text-xl font-semibold">{inn.runs}/{inn.wickets} <span className="text-xs text-muted">({inn.overs} ov)</span></span>
          </div>
          {c && (
            <div className="space-y-2 rounded-xl border border-accent/30 bg-raised p-3">
              <p className="flex items-center gap-1.5 text-[10px] text-muted"><span className="rounded bg-accent/15 px-1.5 py-0.5 font-semibold uppercase text-accent">For Aarav</span>{c.quality !== "factual" && <TierBadge tier={c.quality} />}</p>
              <p className="text-sm font-medium leading-snug">{c.headline}</p>
              <p className="text-[11px] text-muted">{c.reasons[0]}</p>
            </div>
          )}
          <p className="text-[10px] text-muted">Real output from a recorded IPL match, replayed to over {inn.overs}. No result is shown before the replay reaches it.</p>
        </div>
      )}
    </div>
  );
}

export default function Landing() {
  const router = useRouter();
  const go = (mode: Mode) => { const ws = useWorkspace.getState(); ws.setGuide(null); ws.setMode(mode); router.push("/experience"); };
  return (
    <div className="min-h-dvh">
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
        <Wordmark />
        <span className="flex items-center gap-2"><a href="#how" className="hidden text-sm text-muted hover:text-fg sm:inline">How it works</a>
          <button className="btn btn-primary" onClick={() => { startGuide(); router.push("/experience"); }}>Start demo</button></span>
      </nav>

      <header className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-16 pt-8 lg:grid-cols-[1.1fr_0.9fr] lg:pt-14">
        <div className="space-y-6">
          <p className="inline-flex items-center gap-2 rounded-full border border-line px-3 py-1 text-xs text-muted"><span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden />Personalised AI cricket companion</p>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">The score tells you what happened.<br /><span className="text-accent">{BRAND.short[0]}{BRAND.short[1]}</span> tells you what it means to you.</h1>
          <p className="max-w-xl text-base text-muted">{BRAND.description} Try it on real recorded IPL, T20I and ODI matches, replayed ball by ball.</p>
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-primary min-h-11 px-5 text-base" onClick={() => { startGuide(); router.push("/experience"); }}><PlayCircle size={18} aria-hidden />Start the guided demo</button>
            <Link className="btn min-h-11 px-5 text-base" href="/start"><UserRound size={18} aria-hidden />Choose a fan</Link>
          </div>
          <p className="text-xs text-muted">About three minutes. No account. You can leave the guide at any point and explore freely.</p>
        </div>
        <Preview />
      </header>

      <section className="border-y border-line bg-panel/40">
        <div className="mx-auto max-w-6xl px-4 py-14">
          <h2 className="mb-2 text-2xl font-semibold">Following a match is easy. Following it well is not.</h2>
          <p className="mb-8 max-w-2xl text-sm text-muted">Scores and commentary arrive fast; working out what matters to you, and why, is left to you.</p>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {PROBLEMS.map(([t, d]) => <li key={t} className="rounded-xl border border-line bg-bg p-4"><p className="mb-1 text-sm font-medium">{t}</p><p className="text-xs text-muted">{d}</p></li>)}
          </ul>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-14">
        <h2 className="mb-8 text-2xl font-semibold">One companion, three jobs</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {PILLARS.map((p) => (
            <article key={p.title} className="space-y-3 rounded-2xl border border-line bg-panel p-5">
              <p.icon className="text-accent" size={22} aria-hidden />
              <h3 className="text-lg font-semibold">{p.title}</h3>
              <p className="text-sm text-muted">{p.text}</p>
              <ul className="space-y-1 text-xs">{p.points.map((x) => <li key={x} className="flex items-center gap-1.5"><span className="h-1 w-1 rounded-full bg-accent" aria-hidden />{x}</li>)}</ul>
            </article>
          ))}
        </div>
      </section>

      <section className="border-y border-line bg-panel/40">
        <div className="mx-auto max-w-6xl px-4 py-14">
          <h2 className="mb-8 text-2xl font-semibold">See it for yourself</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { icon: Columns2, title: "Same match, different fans", text: "Two fans, one ball, different priorities.", mode: "compare" as Mode },
              { icon: LayoutList, title: "Traditional vs intelligent", text: "A scorecard beside the companion, same moment.", mode: "traditional" as Mode },
              { icon: Moon, title: "Step away, come back", text: "Leave mid-chase; return to a personal catch-up.", mode: "companion" as Mode },
              { icon: Cpu, title: "Behind the intelligence", text: "Every stage from data to the words on screen.", mode: "behind" as Mode },
            ].map((x) => (
              <button key={x.title} onClick={() => go(x.mode)} className="group space-y-2 rounded-xl border border-line bg-bg p-4 text-left hover:border-accent/40">
                <x.icon className="text-accent" size={18} aria-hidden />
                <p className="text-sm font-medium">{x.title}</p><p className="text-xs text-muted">{x.text}</p>
                <span className="inline-flex items-center gap-1 text-xs text-accent">Open<ArrowRight size={12} aria-hidden /></span>
              </button>
            ))}
          </div>
          <div className="mt-6 flex flex-wrap gap-2">
            <Link className="btn" href="/start"><UserRound size={15} aria-hidden />Create your own fan</Link>
            <button className="btn" onClick={() => go("companion")}><BellRing size={15} aria-hidden />Explore replays freely</button>
          </div>
        </div>
      </section>

      <section id="how" className="mx-auto max-w-6xl px-4 py-14">
        <h2 className="mb-8 text-2xl font-semibold">How it works</h2>
        <ol className="grid gap-4 md:grid-cols-3">
          {[
            ["Real matches, replayed", "Recorded ball-by-ball data is replayed in order. Nothing after the current ball is known, including the result."],
            ["Real history, honestly measured", "Every comparison uses only matches played before this one, shows its sample, and is withheld when the sample is too small."],
            ["AI that explains, never invents", "The language model words explanations from verified facts and is checked before display; without it, the verified facts still appear."],
          ].map(([t, d], i) => (
            <li key={t} className="space-y-2 rounded-2xl border border-line p-5"><span className="text-xs font-semibold text-accent">0{i + 1}</span><p className="font-medium">{t}</p><p className="text-sm text-muted">{d}</p></li>
          ))}
        </ol>
      </section>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-6 text-[11px] text-muted">
          <Wordmark size="sm" />
          <span>{BRAND.disclaimer} Match data: Cricsheet (cricsheet.org), used under its licence.</span>
        </div>
      </footer>
    </div>
  );
}
