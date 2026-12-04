// Labels where a piece of text came from (M6, restyled M7–M8 and M7–M8-R): genuine AI, reused AI, verified deterministic
// fallback, or the mock transport used in tests. Mock output is never presented as genuine.

import { ShieldCheck, Sparkles } from "lucide-react";
import type { GenerationSource } from "@/lib/api";

const LABEL: Record<GenerationSource, [string, string]> = {
  ai: ["AI explanation", "text-info"],
  ai_cached: ["AI explanation (reused)", "text-info"],
  fallback: ["Verified facts, no AI", "text-muted"],
  mock: ["Mock AI (test only)", "text-warn"],
  mock_cached: ["Mock AI (test only, reused)", "text-warn"],
  none: ["No AI text", "text-muted"],
};

export function SourceBadge({ source, reason }: { source: GenerationSource; reason?: string | null }) {
  const [text, tone] = LABEL[source] ?? LABEL.none;
  const Icon = source.startsWith("ai") || source.startsWith("mock") ? Sparkles : ShieldCheck;
  return (
    <p className="flex flex-wrap items-center gap-1 text-[10px] text-muted">
      <span className={`inline-flex items-center gap-1 font-medium ${tone}`}><Icon size={11} aria-hidden />{text}</span>
      {reason ? <span>· {reason}</span> : null}
    </p>
  );
}
