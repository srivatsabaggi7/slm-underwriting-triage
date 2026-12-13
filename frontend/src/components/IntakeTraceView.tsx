import { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  FileText,
  Loader2,
  ShieldCheck,
  UploadCloud,
  X,
} from "lucide-react";
import { IS_DEMO_MODE, getSubmission, submitBundle, subscribeSubmissionStream } from "../api/client";
import type { SSEEventPayload, SubmissionDetail } from "../types/underwriting";
import { DispositionBadge, StatusBadge } from "./DispositionBadge";

type StageKey = "stage1" | "stage2" | "stage3" | "stage4";

interface StageState {
  status: "idle" | "running" | "passed" | "retry" | "failed";
  detail: string;
}

const INITIAL_STAGES: Record<StageKey, StageState> = {
  stage1: { status: "idle", detail: "Awaiting PDF / XLSX / EML bundle" },
  stage2: { status: "idle", detail: "Qdrant Hybrid RAG + Gemma 4 / Flash-Lite" },
  stage3: { status: "idle", detail: "100% deterministic Priority 1-5 rules" },
  stage4: { status: "idle", detail: "SHA-256 reconciliation & manual citations" },
};

export function IntakeTraceView({ onCompleted }: { onCompleted?: () => void }) {
  const [files, setFiles] = useState<File[]>([]);
  const [emailText, setEmailText] = useState(
    "Please quote attached Commercial Property ACORD 140, SOV, and 5-year Loss Runs."
  );
  const [forceReprocess, setForceReprocess] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [isDuplicate, setIsDuplicate] = useState(false);
  const [events, setEvents] = useState<SSEEventPayload[]>([]);
  const [stages, setStages] = useState<Record<StageKey, StageState>>(INITIAL_STAGES);
  const [detail, setDetail] = useState<SubmissionDetail | null>(null);
  const cleanupRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    return () => {
      cleanupRef.current?.();
    };
  }, []);

  const handleFilesSelected = (incoming: FileList | null) => {
    if (!incoming) return;
    setFiles((prev) => [...prev, ...Array.from(incoming)]);
  };

  const applyEventToStages = (evt: SSEEventPayload) => {
    const data = evt.data || {};
    setStages((prev) => {
      const next = { ...prev };
      switch (evt.event) {
        case "SUBMISSION_RECEIVED":
          next.stage1 = { status: "running", detail: "Parsing attachments & page densities..." };
          break;
        case "STAGE_1_VALIDATION_FAILED":
          next.stage1 = {
            status: "retry",
            detail: `Attempt ${data.attempt ?? "?"} failed; switching to fallback layout mode`,
          };
          break;
        case "STAGE_1_INGESTED":
          next.stage1 = {
            status: "passed",
            detail: `Forms: ${((data.detected_forms as string[]) || []).join(", ") || "Parsed"}`,
          };
          next.stage2 = { status: "running", detail: "Querying RAG & extracting COPE..." };
          break;
        case "STAGE_2_VALIDATION_FAILED":
          next.stage2 = {
            status: "retry",
            detail: `Attempt ${data.attempt ?? "?"} failed deterministic validation; injecting feedback`,
          };
          break;
        case "STAGE_2_EXTRACTED":
          next.stage2 = {
            status: "passed",
            detail: `Model: ${String(data.model_used || "SLM")} | RAG: ${
              data.degraded_rag_mode ? "Local Fallback" : "Qdrant Hybrid"
            }`,
          };
          next.stage3 = { status: "running", detail: "Evaluating Priority 1-5 underwriting rules..." };
          break;
        case "STAGE_3_TRIAGED":
          next.stage3 = {
            status: "passed",
            detail: `Disposition: ${String(data.disposition || "")}`,
          };
          next.stage4 = { status: "running", detail: "Running SHA-256 & authority floor gate..." };
          break;
        case "STAGE_4_RELEASED":
          next.stage4 = {
            status: "passed",
            detail: `Released as ${String(data.disposition || "")}`,
          };
          break;
        case "HITL_EXCEPTION":
          next.stage4 = {
            status: "failed",
            detail: "Retries exhausted -> Routed to HITL Exception Console",
          };
          break;
      }
      return next;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setDetail(null);
    setEvents([]);
    setStages(INITIAL_STAGES);
    cleanupRef.current?.();

    if (files.length === 0 && !emailText.trim()) {
      setErrorMsg("Attach at least one PDF/XLSX/EML file or provide broker email text.");
      return;
    }

    setSubmitting(true);
    try {
      const resp = await submitBundle(files, emailText, forceReprocess);
      setActiveId(resp.submission_id);
      setIsDuplicate(resp.is_duplicate);

      if (resp.is_duplicate) {
        const existing = await getSubmission(resp.submission_id);
        setDetail(existing);
        setStages({
          stage1: { status: "passed", detail: "Duplicate SHA-256 fingerprint matched" },
          stage2: { status: "passed", detail: "Reused verified COPE extraction" },
          stage3: { status: "passed", detail: `Disposition: ${existing.disposition ?? "N/A"}` },
          stage4: { status: "passed", detail: `Status: ${existing.final_status}` },
        });
        onCompleted?.();
        return;
      }

      cleanupRef.current = subscribeSubmissionStream(
        resp.submission_id,
        async (evt) => {
          setEvents((prev) => [...prev, evt]);
          applyEventToStages(evt);
          if (evt.event === "STAGE_4_RELEASED" || evt.event === "HITL_EXCEPTION") {
            let full = await getSubmission(resp.submission_id);
            for (let attempt = 0; attempt < 4 && full.final_status === "PENDING"; attempt++) {
              await new Promise((resolve) => setTimeout(resolve, 150));
              full = await getSubmission(resp.submission_id);
            }
            setDetail(full);
            onCompleted?.();
          }
        },
        () => {
          // Stream closed cleanly or errored
        }
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to submit bundle");
    } finally {
      setSubmitting(false);
    }
  };

  const renderStageIcon = (status: StageState["status"]) => {
    switch (status) {
      case "passed":
        return <CheckCircle2 className="h-5 w-5 text-emerald-400" />;
      case "running":
        return <Loader2 className="h-5 w-5 animate-spin text-sky-400" />;
      case "retry":
        return <AlertTriangle className="h-5 w-5 text-amber-400" />;
      case "failed":
        return <AlertTriangle className="h-5 w-5 text-rose-400" />;
      default:
        return <div className="h-2.5 w-2.5 rounded-full bg-slate-600" />;
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left: Intake Form */}
      <form
        onSubmit={handleSubmit}
        className="lg:col-span-5 rounded-xl border border-slate-800 bg-slate-900/70 p-6 shadow-xl"
      >
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-white">New Broker Submission</h2>
            <p className="text-xs text-slate-400">
              Upload ACORD 140, SOV (.xlsx/.pdf), Loss Runs, or .eml bundle
            </p>
          </div>
          <UploadCloud className="h-5 w-5 text-sky-400" />
        </div>

        <label className="mb-4 flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-700 bg-slate-950/60 p-6 text-center transition hover:border-sky-500/70">
          <UploadCloud className="mb-2 h-8 w-8 text-slate-400" />
          <span className="text-sm font-medium text-slate-200">
            Click to select underwriting documents
          </span>
          <span className="mt-1 text-xs text-slate-500">PDF, XLSX, EML, TXT supported</span>
          <input
            type="file"
            multiple
            accept=".pdf,.xlsx,.xlsm,.eml,.txt,.csv"
            className="hidden"
            onChange={(e) => handleFilesSelected(e.target.files)}
          />
        </label>

        {files.length > 0 && (
          <div className="mb-4 space-y-1.5">
            {files.map((file, idx) => (
              <div
                key={`${file.name}-${idx}`}
                className="flex items-center justify-between rounded-md border border-slate-800 bg-slate-950 px-3 py-1.5 text-xs"
              >
                <span className="flex items-center gap-2 truncate text-slate-200">
                  <FileText className="h-3.5 w-3.5 text-sky-400" />
                  {file.name} ({Math.max(1, Math.round(file.size / 1024))} KB)
                </span>
                <button
                  type="button"
                  onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                  className="text-slate-500 hover:text-rose-400"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}

        <div className="mb-4">
          <label className="mb-1.5 block text-xs font-medium text-slate-300">
            Broker Transmittal Email Body
          </label>
          <textarea
            rows={4}
            value={emailText}
            onChange={(e) => setEmailText(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
            placeholder="Paste broker email text..."
          />
        </div>

        <label className="mb-5 flex items-center gap-2 text-xs text-slate-300">
          <input
            type="checkbox"
            checked={forceReprocess}
            onChange={(e) => setForceReprocess(e.target.checked)}
            className="rounded border-slate-700 bg-slate-950"
          />
          Force reprocess (bypass SHA-256 duplicate bundle check)
        </label>

        {IS_DEMO_MODE && (
          <div className="mb-4 flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() =>
                setEmailText(
                  "ACORD 140 & SOV for Midwest Precision Logistics warehouse in Columbus OH. Clean 5-year loss runs."
                )
              }
              className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] text-emerald-300 hover:bg-emerald-500/20"
            >
              Preset: Auto-Quote
            </button>
            <button
              type="button"
              onClick={() =>
                setEmailText(
                  "Miami FL coastal retail plaza in Tier 1 Wind and Flood Zone AE (Senior Referral)."
                )
              }
              className="rounded border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-[11px] text-amber-300 hover:bg-amber-500/20"
            >
              Preset: Coastal Referral
            </button>
            <button
              type="button"
              onClick={() =>
                setEmailText("Blurry scanned ACORD 140 fax — illegible char density < 150 (HITL Demo).")
              }
              className="rounded border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-[11px] text-rose-300 hover:bg-rose-500/20"
            >
              Preset: Blurry HITL
            </button>
          </div>
        )}

        {errorMsg && (
          <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
            {errorMsg}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-50"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Activity className="h-4 w-4" />}
          {submitting ? "Submitting Bundle..." : "Run 4-Stage Underwriting Triage"}
        </button>
      </form>

      {/* Right: Live SSE Pipeline Trace */}
      <div className="lg:col-span-7 space-y-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 shadow-xl">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-semibold text-white">Live LangGraph Pipeline Trace</h2>
              <p className="text-xs text-slate-400">
                {activeId ? `Thread ID: ${activeId}` : "Submit a bundle to stream real-time SSE stages"}
              </p>
            </div>
            {detail && (
              <div className="flex items-center gap-2">
                <DispositionBadge disposition={detail.disposition} />
                <StatusBadge status={detail.final_status} />
              </div>
            )}
          </div>

          {isDuplicate && (
            <div className="mb-4 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
              Duplicate bundle detected via SHA-256 fingerprint — loaded cached underwriting decision.
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {(
              [
                ["stage1", "Stage 1 · Ingest & Density Gate"],
                ["stage2", "Stage 2 · Hybrid RAG + SLM Extract"],
                ["stage3", "Stage 3 · Deterministic Rules Engine"],
                ["stage4", "Stage 4 · Verifier & Release Gate"],
              ] as [StageKey, string][]
            ).map(([key, title]) => {
              const st = stages[key];
              return (
                <div
                  key={key}
                  className="flex items-start gap-3 rounded-lg border border-slate-800 bg-slate-950/80 p-3.5"
                >
                  <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center">
                    {renderStageIcon(st.status)}
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-slate-100">{title}</div>
                    <div className="mt-1 text-xs text-slate-400">{st.detail}</div>
                  </div>
                </div>
              );
            })}
          </div>

          {detail && (
            <div className="mt-4 flex flex-wrap items-center gap-3 rounded-lg border border-slate-800 bg-slate-950/60 px-4 py-2.5 text-xs text-slate-300">
              <span className="flex items-center gap-1.5 text-emerald-300">
                <ShieldCheck className="h-4 w-4" />
                SHA-256 Verified
              </span>
              <span>Attempts: Ingest {detail.ingestion_attempts} / Extract {detail.extraction_attempts}</span>
              {detail.degraded_rag_mode && (
                <span className="rounded bg-amber-500/20 px-2 py-0.5 text-amber-300">
                  Degraded Local RAG Fallback
                </span>
              )}
              {detail.verifier_flags.map((flag) => (
                <span key={flag} className="rounded bg-sky-500/20 px-2 py-0.5 text-sky-300">
                  {flag}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            SSE Event Stream ({events.length})
          </h3>
          {events.length === 0 ? (
            <p className="text-xs text-slate-500">No SSE events streamed yet.</p>
          ) : (
            <div className="max-h-56 space-y-2 overflow-y-auto pr-1 font-mono text-xs">
              {events.map((evt, idx) => (
                <div
                  key={`${evt.event}-${idx}`}
                  className="rounded border border-slate-800 bg-slate-950 px-3 py-2 text-slate-300"
                >
                  <div className="flex items-center justify-between text-sky-300">
                    <span className="font-semibold">{evt.event}</span>
                    <span className="text-[11px] text-slate-500">
                      {new Date(evt.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="mt-1 truncate text-[11px] text-slate-400">
                    {JSON.stringify(evt.data)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
