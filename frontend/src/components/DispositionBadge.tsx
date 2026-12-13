import type { Disposition, FinalStatus } from "../types/underwriting";

const DISPOSITION_STYLES: Record<Disposition, string> = {
  AUTO_QUOTE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  STANDARD_QUEUE: "bg-sky-500/15 text-sky-300 border-sky-500/40",
  SENIOR_REFERRAL: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  INCOMPLETE_SUBMISSION: "bg-violet-500/15 text-violet-300 border-violet-500/40",
  DECLINE: "bg-rose-500/15 text-rose-300 border-rose-500/40",
};

const STATUS_STYLES: Record<FinalStatus, string> = {
  RELEASED: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30",
  PENDING: "bg-slate-700/40 text-slate-300 border-slate-600",
  HITL_EXCEPTION: "bg-rose-500/20 text-rose-200 border-rose-500/50 animate-pulse",
};

export function DispositionBadge({ disposition }: { disposition: Disposition | null }) {
  if (!disposition) {
    return (
      <span className="inline-flex items-center rounded-full border border-slate-700 bg-slate-800/70 px-2.5 py-0.5 text-xs font-medium text-slate-400">
        UNTRIAGED
      </span>
    );
  }
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${DISPOSITION_STYLES[disposition]}`}
    >
      {disposition.replace("_", " ")}
    </span>
  );
}

export function StatusBadge({ status }: { status: FinalStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[status]}`}
    >
      {status.replace("_", " ")}
    </span>
  );
}
