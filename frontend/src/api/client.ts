import {
  createDemoSubmission,
  getDemoSubmission,
  listDemoSubmissions,
  resolveDemoHitlSubmission,
  subscribeDemoStream,
} from "../data/demoFixtures";
import type {
  CommercialPropertySubmission,
  SSEEventPayload,
  SubmissionDetail,
  SubmissionSummary,
  SubmitResponse,
} from "../types/underwriting";

export const IS_DEMO_MODE = import.meta.env.VITE_DEMO_MODE === "true";
const API_BASE = "/api/submissions";

export async function submitBundle(
  files: File[],
  rawEmailText: string,
  forceReprocess = false
): Promise<SubmitResponse> {
  if (IS_DEMO_MODE) {
    return createDemoSubmission(files, rawEmailText);
  }
  const form = new FormData();
  form.append("raw_email_text", rawEmailText);
  form.append("force_reprocess", String(forceReprocess));
  for (const file of files) {
    form.append("files", file);
  }

  const resp = await fetch(API_BASE, {
    method: "POST",
    body: form,
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(err.detail || "Submission failed");
  }
  return resp.json();
}

export async function listSubmissions(params?: {
  disposition?: string;
  final_status?: string;
}): Promise<{ items: SubmissionSummary[]; count: number }> {
  if (IS_DEMO_MODE) {
    return listDemoSubmissions(params);
  }
  const qs = new URLSearchParams();
  if (params?.disposition && params.disposition !== "ALL") {
    qs.set("disposition", params.disposition);
  }
  if (params?.final_status && params.final_status !== "ALL") {
    qs.set("final_status", params.final_status);
  }
  const url = qs.toString() ? `${API_BASE}?${qs.toString()}` : API_BASE;
  const resp = await fetch(url);
  if (!resp.ok) {
    throw new Error("Failed to fetch submissions queue");
  }
  return resp.json();
}

export async function getSubmission(submissionId: string): Promise<SubmissionDetail> {
  if (IS_DEMO_MODE) {
    return getDemoSubmission(submissionId);
  }
  const resp = await fetch(`${API_BASE}/${submissionId}`);
  if (!resp.ok) {
    throw new Error(`Submission ${submissionId} not found`);
  }
  return resp.json();
}

export async function resolveHitlSubmission(
  submissionId: string,
  correctedCope: CommercialPropertySubmission,
  reviewerNotes: string
): Promise<SubmissionDetail> {
  if (IS_DEMO_MODE) {
    return resolveDemoHitlSubmission(submissionId, correctedCope, reviewerNotes);
  }
  const resp = await fetch(`${API_BASE}/${submissionId}/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      corrected_cope: correctedCope,
      reviewer_notes: reviewerNotes,
    }),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(err.detail || "HITL resolution failed");
  }
  return resp.json();
}

export function subscribeSubmissionStream(
  submissionId: string,
  onEvent: (evt: SSEEventPayload) => void,
  onError?: (err: Event) => void
): () => void {
  if (IS_DEMO_MODE) {
    return subscribeDemoStream(submissionId, onEvent);
  }
  const source = new EventSource(`${API_BASE}/${submissionId}/stream`);
  const eventTypes = [
    "SUBMISSION_RECEIVED",
    "STAGE_1_INGESTED",
    "STAGE_1_VALIDATION_FAILED",
    "STAGE_2_EXTRACTED",
    "STAGE_2_VALIDATION_FAILED",
    "STAGE_3_TRIAGED",
    "STAGE_4_RELEASED",
    "HITL_EXCEPTION",
    "PIPELINE_ERROR",
  ];

  for (const evtName of eventTypes) {
    source.addEventListener(evtName, (e: MessageEvent) => {
      try {
        const parsed = JSON.parse(e.data) as SSEEventPayload;
        onEvent(parsed);
        if (
          evtName === "STAGE_4_RELEASED" ||
          evtName === "HITL_EXCEPTION" ||
          evtName === "PIPELINE_ERROR"
        ) {
          source.close();
        }
      } catch {
        // Ignore malformed SSE keepalive payloads
      }
    });
  }

  source.onerror = (err) => {
    if (onError) onError(err);
    source.close();
  };

  return () => source.close();
}
