"use client";

// F1 Watchlist tab (M7–M8): the players and teams this persona tracks, their live involvement at the cursor and
// participation state, follow / unfollow, and the temporary match watchlist (revealed participants only, expires with
// the result). Opening a player shows F4 player intelligence. Statuses come from the feed response (backend F1).

import { useState } from "react";
import { Star, StarOff } from "lucide-react";
import type { FeedResponse, Participation } from "@/lib/api";
import { figureLine, human } from "@/shared/cricket";
import { Empty, Sheet, TeamBadge } from "@/shared/ui";
import PlayerDetail from "@/features/f4_player/player-detail";
import { MatchPlayers } from "./profile";
import { usePersonas } from "./personas";

const PARTICIPATION: Record<Participation, string> = {
  awaiting_xi: "Playing XI not revealed yet", unconfirmed: "Not in the revealed XI (could still appear as a substitute)",
  did_not_play: "Did not play in this match", not_in_match: "Not in this match",
};
const STATUS_TONE: Record<string, string> = { batting: "text-accent", bowling: "text-accent", on_strike: "text-accent" };
const STATUS: Record<string, string> = {
  awaiting_xi: "Playing XI not revealed yet", not_playing: "Not playing", match_completed: "Match completed", on_strike: "Batting, on strike",
  batting: "Batting", bowling: "Bowling now", dismissed: "Out", quota_completed: "Bowled full quota", yet_to_bat: "Yet to bat",
  fielding: "Fielding", in_xi: "In the playing XI", substitute: "Substitute",
};

export default function Watchlist({ personaId, matchId, position, feed }: { personaId: string; matchId: string; position: number; feed: FeedResponse | null }) {
  const p = usePersonas((s) => s.personas[personaId]);
  const names = usePersonas((s) => s.names);
  const [open, setOpen] = useState<{ id: string; name: string } | null>(null);
  if (!p) return null;
  const { save, addNames } = usePersonas.getState();
  const label = (id: string) => feed?.team_labels[id] ?? names[id] ?? id;
  const missing = feed ? [...feed.unmatched.players, ...feed.unmatched.teams] : [];
  return (
    <div className="space-y-4">
      <section className="space-y-2" aria-label="Tracked players">
        <p className="label">Tracking in this match</p>
        {!feed && <Empty>Loading…</Empty>}
        {feed && feed.tracked.length === 0 && <Empty>No followed players are involved in this match yet.</Empty>}
        <ul className="space-y-1.5">
          {feed?.tracked.map((t) => (
            <li key={t.player_id} className="flex items-center gap-2 rounded-xl border border-line bg-panel p-2.5">
              <button className="min-w-0 flex-1 text-left" onClick={() => setOpen({ id: t.player_id, name: t.name })}>
                <span className="block text-sm font-medium">{t.name}{t.source === "watchlist" && <span className="ml-1.5 text-[10px] text-muted">this match only</span>}</span>
                <span className={`text-xs ${STATUS_TONE[t.status] ?? "text-muted"}`}>{STATUS[t.status] ?? human(t.status)}</span>
                {t.figures.length > 0 && <span className="block text-xs text-muted">{t.figures.map(figureLine).join(" · ")}</span>}
              </button>
              {t.source === "watchlist"
                ? <span className="flex gap-1">
                  <button className="btn btn-sm" onClick={() => save({ ...p, players: [...p.players, t.player_id], watchlist: p.watchlist.filter((x) => x !== t.player_id) })}><Star size={12} aria-hidden />Follow</button>
                  <button className="btn btn-sm btn-ghost" aria-label={`Stop watching ${t.name}`} onClick={() => save({ ...p, watchlist: p.watchlist.filter((x) => x !== t.player_id) })}><StarOff size={14} aria-hidden /></button>
                </span>
                : <button className="btn btn-sm btn-ghost" aria-label={`Unfollow ${t.name}`} onClick={() => save({ ...p, players: p.players.filter((x) => x !== t.player_id) })}><StarOff size={14} aria-hidden /></button>}
            </li>
          ))}
        </ul>
        {feed?.watchlist_expired && <p className="text-xs text-muted">The match watchlist expired with the result.</p>}
      </section>
      {feed && feed.teams.length > 0 && (
        <section className="space-y-1.5" aria-label="Followed teams">
          <p className="label">Your teams in this match</p>
          <ul className="flex flex-wrap gap-1.5">{feed.teams.map((t) => <li key={t} className="chip py-1"><TeamBadge id={t} name={label(t)} />{label(t)}</li>)}</ul>
        </section>
      )}
      {missing.length > 0 && feed && (
        <section className="space-y-1" aria-label="Follows not in this match">
          <p className="label">Your other follows</p>
          <ul className="space-y-0.5 text-xs">{missing.map((x) => <li key={x}><span className="text-fg">{label(x)}</span> <span className="text-muted">· {PARTICIPATION[feed.participation[x] ?? "not_in_match"]}</span></li>)}</ul>
        </section>
      )}
      <section className="space-y-1.5" aria-label="Add to this match's watchlist">
        <p className="label">Watch someone for this match only</p>
        <MatchPlayers matchId={matchId} position={position} exclude={[...p.players, ...p.watchlist]}
          onPick={(id, n) => { addNames({ [id]: n }); save({ ...p, watchlist: [...p.watchlist, id] }); }} />
      </section>
      <Sheet open={open !== null} onClose={() => setOpen(null)} title={open?.name ?? "Player"}>
        {open && <PlayerDetail matchId={matchId} position={position} playerId={open.id} />}
      </Sheet>
    </div>
  );
}
