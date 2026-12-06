// Product identity in one place (M7–M8): change the provisional name here only. Not affiliated with Dream11, the IPL,
// the ICC or any team; team colours below are original abbreviation treatments, not official logos.

export const BRAND = {
  name: "CreaseIQ",
  short: ["Crease", "IQ"] as const,
  tagline: "Your match, understood.",
  url: "https://creaseiq-live.vercel.app",           // production origin: canonical and social-preview URLs
  repo: "https://github.com/gh0gale/CreaseIQ",      // public source code (footer link)
  social: "An AI-powered cricket companion that delivers personalised match insights, relevant notifications and intelligent catch-up through interactive cricket replays.",
  description: "A personalised AI cricket companion: track who you care about, understand the situation, analyse it with real history.",
  disclaimer: "Independent product showcase. Not affiliated with Dream11, the IPL, the ICC or any team.",
};

/** Abbreviation and colour per team id (neutral fallback for anything unlisted). */
const TEAMS: Record<string, [string, string]> = {
  "royal-challengers-bengaluru": ["RCB", "#d9363e"], "royal-challengers-bangalore": ["RCB", "#d9363e"],
  "mumbai-indians": ["MI", "#2f6fd6"], "chennai-super-kings": ["CSK", "#e8b923"],
  "kolkata-knight-riders": ["KKR", "#6b3fa0"], "delhi-capitals": ["DC", "#2a5bd7"],
  "sunrisers-hyderabad": ["SRH", "#f26522"], "rajasthan-royals": ["RR", "#e0408a"],
  "punjab-kings": ["PBKS", "#d71920"], "gujarat-titans": ["GT", "#4a6fa5"], "lucknow-super-giants": ["LSG", "#3ab0e2"],
  india: ["IND", "#1f6fd1"], england: ["ENG", "#cf2f3a"], australia: ["AUS", "#e3b505"],
  "south-africa": ["SA", "#1f8f4e"], "new-zealand": ["NZ", "#8a96a6"], pakistan: ["PAK", "#178a3e"],
  "sri-lanka": ["SL", "#2b4fa0"], "west-indies": ["WI", "#8a1c3a"], bangladesh: ["BAN", "#0f7a4a"],
  afghanistan: ["AFG", "#2a62c9"],
};

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

export function teamStyle(idOrName: string): { abbr: string; color: string } {
  const hit = TEAMS[idOrName] ?? TEAMS[slug(idOrName)];
  if (hit) return { abbr: hit[0], color: hit[1] };
  const words = idOrName.replace(/-/g, " ").split(/\s+/).filter(Boolean);
  return { abbr: (words.length > 1 ? words.map((w) => w[0]).join("") : idOrName.slice(0, 3)).toUpperCase().slice(0, 4), color: "#5b6b82" };
}
