import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertOctagon, CheckCircle2, Loader2 } from "lucide-react";
import { getSubmission, listSubmissions, resolveHitlSubmission } from "../api/client";
import type { CommercialPropertySubmission, SubmissionDetail } from "../types/underwriting";
import { StatusBadge } from "./DispositionBadge";

const DEFAULT_COPE_TEMPLATE: CommercialPropertySubmission = {
  applicant_name: "",
  broker_name: "",
  effective_date: "2027-01-15",
  policy_period_months: 12,
  currency_code: "USD",
  has_acord_140: true,
  has_sov: true,
  has_loss_runs: true,
  loss_run_years_covered: 5,
  iso_construction_class: 4,
  year_built: 2015,
  roof_last_updated_year: 2020,
  square_footage: 25000,
  stories: 1,
  naics_code: "493110",
  occupancy_description: "General Warehousing and Storage",
  hazard_grade: "Low",
  vacancy_pct: 0,
  sprinklered: "Full",
  central_station_fire_alarm: true,
  ppc_score: 3,
  hydrant_distance_ft: 250,
  state_code: "OH",
  flood_zone: "X",
  wildfire_risk_tier: "Low",
  wind_hail_tier: "Inland",
  adjacent_hazard: false,
  building_limit: 2000000,
  bpp_contents_limit: 500000,
  business_income_limit: 500000,
  total_insured_value: 3000000,
  deductible: 10000,
  claims_count_5yr: 0,
  incurred_losses_5yr: 0,
};

export function HitlConsoleView() {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<SubmissionDetail | null>(null);
  const [form, setForm] = useState<CommercialPropertySubmission>(DEFAULT_COPE_TEMPLATE);
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const { data } = useQuery({
    queryKey: ["hitl_exceptions"],
    queryFn: () => listSubmissions({ final_status: "HITL_EXCEPTION" }),
    refetchInterval: 4000,
  });

  const exceptions = data?.items || [];

  useEffect(() => {
    if (selected?.extracted_cope) {
      setForm(selected.extracted_cope);
    } else if (selected) {
      setForm({
        ...DEFAULT_COPE_TEMPLATE,
        applicant_name: selected.applicant_name || "",
        broker_name: selected.broker_name || "",
      });
    }
  }, [selected]);

  const selectSubmission = async (id: string) => {
    setFeedback(null);
    const detail = await getSubmission(id);
    setSelected(detail);
  };

  const componentSum =
    Number(form.building_limit) +
    Number(form.bpp_contents_limit) +
    Number(form.business_income_limit);
  const tivDelta = Math.abs(componentSum - Number(form.total_insured_value));
  const tivValid = tivDelta <= 1.0;

  const handleResolve = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    setFeedback(null);
    setSubmitting(true);
    try {
      const updated = await resolveHitlSubmission(selected.submission_id, form, notes);
      setSelected(updated);
      setFeedback({
        type: "ok",
        text: `Released via Stage 3 -> Stage 4 as ${updated.disposition} (${updated.final_status}).`,
      });
      await queryClient.invalidateQueries({ queryKey: ["hitl_exceptions"] });
      await queryClient.invalidateQueries({ queryKey: ["submissions"] });
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Resolution failed",
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left: Exception Queue */}
      <div className="lg:col-span-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <AlertOctagon className="h-4 w-4 text-rose-400" />
          HITL Exceptions ({exceptions.length})
        </h2>
        {exceptions.length === 0 ? (
          <p className="text-xs text-slate-500">
            No paused HITL exceptions. Submissions exhausting 3 retries appear here.
          </p>
        ) : (
          <div className="space-y-2">
            {exceptions.map((item) => (
              <button
                key={item.submission_id}
                onClick={() => selectSubmission(item.submission_id)}
                className={`w-full rounded-lg border p-3 text-left text-xs transition ${
                  selected?.submission_id === item.submission_id
                    ? "border-rose-500 bg-rose-500/10"
                    : "border-slate-800 bg-slate-950/70 hover:border-slate-700"
                }`}
              >
                <div className="font-semibold text-slate-100">
                  {item.applicant_name || "Pending Identification"}
                </div>
                <div className="mt-1 font-mono text-[11px] text-slate-500">
                  {item.submission_id.slice(0, 12)}...
                </div>
                <div className="mt-2">
                  <StatusBadge status={item.final_status} />
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Right Split-Screen: Raw Source + Editable COPE */}
      <div className="lg:col-span-9">
        {!selected ? (
          <div className="flex h-72 items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-900/40 text-xs text-slate-500">
            Select an HITL exception from the left queue to inspect source logs and override COPE fields.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            {/* Source Text + Error Logs */}
            <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h3 className="text-sm font-semibold text-white">Source Markdown & Retry Errors</h3>
              <div className="max-h-48 space-y-1.5 overflow-y-auto">
                {selected.error_logs.map((err, i) => (
                  <div
                    key={i}
                    className="rounded border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-200"
                  >
                    <div className="font-semibold">
                      [{err.stage} #{err.attempt}] {err.error_code}
                    </div>
                    <div>{err.message}</div>
                  </div>
                ))}
              </div>
              <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] text-slate-300">
                {selected.parsed_markdown || selected.raw_email_text || "No extracted text available."}
              </pre>
            </div>

            {/* COPE Correction Form */}
            <form
              onSubmit={handleResolve}
              className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/70 p-5 text-xs"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">Verified COPE Override</h3>
                <span
                  className={`rounded px-2 py-0.5 font-mono text-[11px] ${
                    tivValid
                      ? "bg-emerald-500/20 text-emerald-300"
                      : "bg-rose-500/20 text-rose-300"
                  }`}
                >
                  Sum={componentSum.toLocaleString()} vs TIV={form.total_insured_value.toLocaleString()}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <label className="block">
                  <span className="text-slate-400">Applicant Name</span>
                  <input
                    required
                    value={form.applicant_name}
                    onChange={(e) => setForm({ ...form, applicant_name: e.target.value })}
                    className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-400">Broker Name</span>
                  <input
                    required
                    value={form.broker_name}
                    onChange={(e) => setForm({ ...form, broker_name: e.target.value })}
                    className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-400">NAICS (6-digit)</span>
                  <input
                    required
                    value={form.naics_code}
                    onChange={(e) => setForm({ ...form, naics_code: e.target.value })}
                    className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-400">State / Flood Zone</span>
                  <div className="mt-1 flex gap-1.5">
                    <input
                      required
                      maxLength={2}
                      value={form.state_code}
                      onChange={(e) => setForm({ ...form, state_code: e.target.value.toUpperCase() })}
                      className="w-16 rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-slate-100"
                    />
                    <input
                      required
                      value={form.flood_zone}
                      onChange={(e) => setForm({ ...form, flood_zone: e.target.value.toUpperCase() })}
                      className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-slate-100"
                    />
                  </div>
                </label>
                <label className="block">
                  <span className="text-slate-400">Building Limit ($)</span>
                  <input
                    type="number"
                    value={form.building_limit}
                    onChange={(e) => setForm({ ...form, building_limit: Number(e.target.value) })}
                    className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-400">BPP Contents ($)</span>
                  <input
                    type="number"
                    value={form.bpp_contents_limit}
                    onChange={(e) => setForm({ ...form, bpp_contents_limit: Number(e.target.value) })}
                    className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-400">Business Income ($)</span>
                  <input
                    type="number"
                    value={form.business_income_limit}
                    onChange={(e) =>
                      setForm({ ...form, business_income_limit: Number(e.target.value) })
                    }
                    className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-400">Total Insured Value ($)</span>
                  <input
                    type="number"
                    value={form.total_insured_value}
                    onChange={(e) =>
                      setForm({ ...form, total_insured_value: Number(e.target.value) })
                    }
                    className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                  />
                </label>
              </div>

              <label className="block">
                <span className="text-slate-400">Underwriter Reviewer Notes (Audit Trail)</span>
                <textarea
                  required
                  minLength={3}
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Document source verification for COPE override..."
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 p-2 text-slate-100"
                />
              </label>

              {feedback && (
                <div
                  className={`rounded border p-2.5 ${
                    feedback.type === "ok"
                      ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                      : "border-rose-500/40 bg-rose-500/10 text-rose-200"
                  }`}
                >
                  {feedback.text}
                </div>
              )}

              <button
                type="submit"
                disabled={submitting || !tivValid}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
              >
                {submitting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <CheckCircle2 className="h-4 w-4" />
                )}
                Approve & Resume Stage 3 Triage
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}
