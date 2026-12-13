import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BookOpen, CheckSquare, FileCheck2, Search, ShieldAlert, X } from "lucide-react";
import { getSubmission, listSubmissions } from "../api/client";
import type { Disposition, SubmissionDetail } from "../types/underwriting";
import { DispositionBadge, StatusBadge } from "./DispositionBadge";

const DISPOSITION_FILTERS: Array<"ALL" | Disposition> = [
  "ALL",
  "AUTO_QUOTE",
  "STANDARD_QUEUE",
  "SENIOR_REFERRAL",
  "INCOMPLETE_SUBMISSION",
  "DECLINE",
];

function formatMoney(val: number | null | undefined, currency = "USD") {
  if (val === null || val === undefined) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(val);
}

export function TriageQueueView() {
  const [dispositionFilter, setDispositionFilter] = useState<string>("ALL");
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedDetail, setSelectedDetail] = useState<SubmissionDetail | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["submissions", dispositionFilter],
    queryFn: () => listSubmissions({ disposition: dispositionFilter }),
    refetchInterval: 4000,
  });

  const items = (data?.items || []).filter((item) => {
    if (!searchTerm.trim()) return true;
    const q = searchTerm.toLowerCase();
    return (
      (item.applicant_name || "").toLowerCase().includes(q) ||
      (item.broker_name || "").toLowerCase().includes(q) ||
      item.submission_id.toLowerCase().includes(q)
    );
  });

  const openDrawer = async (submissionId: string) => {
    const detail = await getSubmission(submissionId);
    setSelectedDetail(detail);
  };

  return (
    <div className="space-y-5">
      {/* Filter Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="flex flex-wrap gap-1.5">
          {DISPOSITION_FILTERS.map((disp) => (
            <button
              key={disp}
              onClick={() => setDispositionFilter(disp)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                dispositionFilter === disp
                  ? "bg-sky-500 text-slate-950"
                  : "bg-slate-800/80 text-slate-300 hover:bg-slate-700"
              }`}
            >
              {disp.replace("_", " ")}
            </button>
          ))}
        </div>
        <div className="relative w-full sm:w-64">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search applicant, broker, ID..."
            className="w-full rounded-lg border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-3 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
          />
        </div>
      </div>

      {/* Queue Table */}
      <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/70 shadow-xl">
        <table className="min-w-full divide-y divide-slate-800 text-left text-xs">
          <thead className="bg-slate-950/70 text-[11px] uppercase tracking-wider text-slate-400">
            <tr>
              <th className="px-4 py-3">Applicant / Submission</th>
              <th className="px-4 py-3">Broker</th>
              <th className="px-4 py-3">State</th>
              <th className="px-4 py-3">TIV</th>
              <th className="px-4 py-3">Disposition</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Retries</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {isLoading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                  Loading underwriting queue...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                  No submissions match the selected filter.
                </td>
              </tr>
            ) : (
              items.map((row) => (
                <tr
                  key={row.submission_id}
                  onClick={() => openDrawer(row.submission_id)}
                  className="cursor-pointer transition hover:bg-slate-800/50"
                >
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-100">
                      {row.applicant_name || "Unextracted Applicant"}
                    </div>
                    <div className="font-mono text-[11px] text-slate-500">
                      {row.submission_id.slice(0, 8)}...
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{row.broker_name || "—"}</td>
                  <td className="px-4 py-3 text-slate-300">{row.state_code || "—"}</td>
                  <td className="px-4 py-3 font-mono text-slate-200">
                    {formatMoney(row.total_insured_value)}
                  </td>
                  <td className="px-4 py-3">
                    <DispositionBadge disposition={row.disposition} />
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={row.final_status} />
                  </td>
                  <td className="px-4 py-3 text-slate-400">
                    I:{row.ingestion_attempts} / E:{row.extraction_attempts}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Slide-over COPE & Citation Drawer */}
      {selectedDetail && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-xs">
          <div className="h-full w-full max-w-2xl overflow-y-auto border-l border-slate-800 bg-slate-950 p-6 shadow-2xl">
            <div className="mb-5 flex items-start justify-between border-b border-slate-800 pb-4">
              <div>
                <h3 className="text-lg font-bold text-white">
                  {selectedDetail.applicant_name || "Submission Audit Detail"}
                </h3>
                <p className="font-mono text-xs text-slate-400">{selectedDetail.submission_id}</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <DispositionBadge disposition={selectedDetail.disposition} />
                  <StatusBadge status={selectedDetail.final_status} />
                </div>
              </div>
              <button
                onClick={() => setSelectedDetail(null)}
                className="rounded-lg border border-slate-800 p-1.5 text-slate-400 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {selectedDetail.extracted_cope && (
              <div className="mb-6 grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3.5 text-xs">
                  <div className="mb-1.5 font-semibold text-sky-300">Construction (C)</div>
                  <div>ISO Class: {selectedDetail.extracted_cope.iso_construction_class}</div>
                  <div>
                    Built: {selectedDetail.extracted_cope.year_built} | Roof:{" "}
                    {selectedDetail.extracted_cope.roof_last_updated_year ?? "Unknown"}
                  </div>
                  <div>
                    Area: {selectedDetail.extracted_cope.square_footage.toLocaleString()} sq ft (
                    {selectedDetail.extracted_cope.stories} stories)
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3.5 text-xs">
                  <div className="mb-1.5 font-semibold text-sky-300">Occupancy (O)</div>
                  <div>NAICS: {selectedDetail.extracted_cope.naics_code}</div>
                  <div>{selectedDetail.extracted_cope.occupancy_description}</div>
                  <div>
                    Hazard: {selectedDetail.extracted_cope.hazard_grade} | Vacancy:{" "}
                    {selectedDetail.extracted_cope.vacancy_pct}%
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3.5 text-xs">
                  <div className="mb-1.5 font-semibold text-sky-300">Protection (P)</div>
                  <div>Sprinklers: {selectedDetail.extracted_cope.sprinklered}</div>
                  <div>
                    Central Alarm:{" "}
                    {selectedDetail.extracted_cope.central_station_fire_alarm ? "Yes" : "No"}
                  </div>
                  <div>
                    PPC {selectedDetail.extracted_cope.ppc_score} | Hydrant{" "}
                    {selectedDetail.extracted_cope.hydrant_distance_ft} ft
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3.5 text-xs">
                  <div className="mb-1.5 font-semibold text-sky-300">Exposure & Losses (E)</div>
                  <div>
                    {selectedDetail.extracted_cope.state_code} | Flood Zone{" "}
                    {selectedDetail.extracted_cope.flood_zone}
                  </div>
                  <div>
                    Wind: {selectedDetail.extracted_cope.wind_hail_tier} | Wildfire:{" "}
                    {selectedDetail.extracted_cope.wildfire_risk_tier}
                  </div>
                  <div>
                    TIV:{" "}
                    {formatMoney(
                      selectedDetail.extracted_cope.total_insured_value,
                      selectedDetail.extracted_cope.currency_code
                    )}{" "}
                    | 5yr Claims: {selectedDetail.extracted_cope.claims_count_5yr ?? "N/A"}
                  </div>
                </div>
              </div>
            )}

            {/* Rule Traces */}
            <div className="mb-5">
              <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <FileCheck2 className="h-4 w-4 text-sky-400" /> Deterministic Rule Trace
              </h4>
              <div className="space-y-2">
                {selectedDetail.triggered_rules.map((rule) => (
                  <div
                    key={rule.rule_id}
                    className="rounded-lg border border-slate-800 bg-slate-900/60 p-3 text-xs"
                  >
                    <div className="font-semibold text-slate-100">
                      [{rule.rule_id}] {rule.description}
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {Object.entries(rule.actual_values || {}).map(([k, v]) => (
                        <span
                          key={k}
                          className="break-all rounded border border-slate-800 bg-slate-950/80 px-2 py-0.5 font-mono text-[11px] text-slate-300"
                        >
                          <span className="text-slate-500">{k}:</span> {String(v)}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Guideline Citations */}
            {selectedDetail.guideline_citations.length > 0 && (
              <div className="mb-5">
                <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <BookOpen className="h-4 w-4 text-amber-400" /> Underwriting Manual Citations
                </h4>
                <div className="space-y-2">
                  {selectedDetail.guideline_citations.map((cit, i) => (
                    <div
                      key={i}
                      className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-100"
                    >
                      {cit}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Broker Follow-up Checklist */}
            {selectedDetail.broker_checklist.length > 0 && (
              <div className="mb-5">
                <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <CheckSquare className="h-4 w-4 text-violet-400" /> Broker Follow-Up Checklist
                </h4>
                <ul className="list-disc space-y-1 pl-5 text-xs text-violet-200">
                  {selectedDetail.broker_checklist.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Error Logs */}
            {selectedDetail.error_logs.length > 0 && (
              <div>
                <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <ShieldAlert className="h-4 w-4 text-rose-400" /> Retry & Validation Logs
                </h4>
                <div className="space-y-1.5">
                  {selectedDetail.error_logs.map((err, i) => (
                    <div
                      key={i}
                      className="rounded border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-200"
                    >
                      <span className="font-semibold">
                        [{err.stage} #{err.attempt}] {err.error_code}:
                      </span>{" "}
                      {err.message}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
