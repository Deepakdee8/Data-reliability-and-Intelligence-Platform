import { Layers } from "lucide-react";

export function ComingSoonPage({
  storyId,
  title,
  phase,
  summary,
}: {
  storyId: string;
  title: string;
  phase: string;
  summary: string;
}) {
  return (
    <div className="max-w-3xl bg-white border border-[#DADCE0] rounded-lg p-6 space-y-3">
      <div className="flex items-center gap-2">
        <Layers className="w-5 h-5 text-[#1A73E8]" />
        <span className="px-2 py-0.5 text-xs font-mono rounded bg-[#E8F0FE] text-[#1A73E8] font-medium">
          {storyId} · {phase}
        </span>
      </div>
      <h1 className="text-lg font-medium text-[#202124]">{title}</h1>
      <p className="text-sm text-[#5F6368]">{summary}</p>
    </div>
  );
}
