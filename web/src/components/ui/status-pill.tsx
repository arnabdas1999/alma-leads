import type { LeadState } from "@/lib/types";

const LABELS: Record<LeadState, string> = {
  PENDING: "Pending",
  REACHED_OUT: "Reached out",
};

const CLASSES: Record<LeadState, string> = {
  PENDING: "bg-pending-bg text-pending-fg",
  REACHED_OUT: "bg-reached-bg text-reached-fg",
};

export function StatusPill({ state }: { state: LeadState }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ${CLASSES[state]}`}
    >
      {LABELS[state]}
    </span>
  );
}
