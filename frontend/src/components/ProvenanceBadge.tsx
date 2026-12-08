import type { Criticality } from "../types/graph";

export function CriticalityBadge({ criticality }: { criticality: Criticality }) {
  const styles: Record<Criticality, string> = {
    TIER_1: "bg-[#FCE8E6] text-[#C5221F] border-[#F6AEA9]",
    TIER_2: "bg-[#FEF7E0] text-[#B06000] border-[#FDE293]",
    TIER_3: "bg-[#E8F0FE] text-[#1967D2] border-[#AECBFA]",
    UNKNOWN: "bg-[#F1F3F4] text-[#5F6368] border-[#DADCE0]",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium rounded border ${styles[criticality]}`}
    >
      {criticality === "UNKNOWN" ? "Criticality Unavailable" : criticality}
    </span>
  );
}

export type ProvenanceKind =
  | "OBSERVED_FACT"
  | "DETERMINISTIC_CALC"
  | "AGENT_HYPOTHESIS";

export function ProvenanceBadge({ kind }: { kind: ProvenanceKind }) {
  const map: Record<ProvenanceKind, { label: string; cls: string }> = {
    OBSERVED_FACT: {
      label: "Observed Fact",
      cls: "bg-[#E6F4EA] text-[#137333] border-[#CEEAD6]",
    },
    DETERMINISTIC_CALC: {
      label: "Deterministic Calc",
      cls: "bg-[#E8F0FE] text-[#1967D2] border-[#AECBFA]",
    },
    AGENT_HYPOTHESIS: {
      label: "Agent Hypothesis (Gemini)",
      cls: "bg-[#F3E8FD] text-[#7627BB] border-[#D7AEFB]",
    },
  };
  const cfg = map[kind];
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium rounded border ${cfg.cls}`}
    >
      {cfg.label}
    </span>
  );
}
