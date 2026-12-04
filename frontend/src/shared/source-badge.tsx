// Labels where a piece of text came from (M6): genuine AI, reused AI, verified deterministic fallback, or the mock
// transport used in tests. Mock output is never presented as genuine.

import type { GenerationSource } from "@/lib/api";

const LABEL: Record<GenerationSource, [string, string]> = {
  ai: ["AI generated", "bg-accent/20"],
  ai_cached: ["AI generated (cached)", "bg-accent/10"],
  fallback: ["Verified facts (no AI)", "bg-white/10"],
  mock: ["Mock AI (test only)", "bg-amber-400/20"],
  mock_cached: ["Mock AI (test only, cached)", "bg-amber-400/10"],
  none: ["No AI text", "bg-white/10"],
};

export function SourceBadge({ source, reason }: { source: GenerationSource; reason?: string | null }) {
  const [text, tone] = LABEL[source] ?? LABEL.none;
  return (
    <p className="text-[10px] text-muted">
      <span className={`rounded px-1 py-0.5 text-fg ${tone}`}>{text}</span>{reason ? ` · ${reason}` : ""}
    </p>
  );
}
