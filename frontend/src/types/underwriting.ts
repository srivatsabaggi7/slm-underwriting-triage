export type Disposition =
  | "AUTO_QUOTE"
  | "STANDARD_QUEUE"
  | "SENIOR_REFERRAL"
  | "INCOMPLETE_SUBMISSION"
  | "DECLINE";

export type FinalStatus = "PENDING" | "RELEASED" | "HITL_EXCEPTION";

export interface CommercialPropertySubmission {
  applicant_name: string;
  broker_name: string;
  effective_date: string;
  policy_period_months: number;
  currency_code: string;

  has_acord_140: boolean;
  has_sov: boolean;
  has_loss_runs: boolean;
  loss_run_years_covered: number;

  iso_construction_class: number;
  year_built: number;
  roof_last_updated_year: number | null;
  square_footage: number;
  stories: number;

  naics_code: string;
  occupancy_description: string;
  hazard_grade: "Low" | "Moderate" | "High" | "Prohibited";
  vacancy_pct: number;

  sprinklered: "Full" | "Partial" | "None";
  central_station_fire_alarm: boolean;
  ppc_score: number;
  hydrant_distance_ft: number;

  state_code: string;
  flood_zone: string;
  wildfire_risk_tier: "Low" | "Moderate" | "High";
  wind_hail_tier: "Tier_1_Coastal" | "Tier_2" | "Inland";
  adjacent_hazard: boolean;

  building_limit: number;
  bpp_contents_limit: number;
  business_income_limit: number;
  total_insured_value: number;
  deductible: number;
  claims_count_5yr: number | null;
  incurred_losses_5yr: number | null;
}

export interface RuleTrace {
  rule_id: string;
  priority: number;
  disposition: Disposition;
  matched: boolean;
  description: string;
  actual_values: Record<string, unknown>;
}

export interface StageError {
  stage: string;
  attempt: number;
  error_code: string;
  message: string;
  field_path?: string | null;
  timestamp: string;
}

export interface StageTelemetry {
  stage: string;
  attempt: number;
  latency_ms: number;
  model_used?: string | null;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  status: string;
  metadata: Record<string, unknown>;
}

export interface SubmissionSummary {
  submission_id: string;
  bundle_sha256: string;
  applicant_name: string | null;
  broker_name: string | null;
  total_insured_value: number | null;
  state_code: string | null;
  disposition: Disposition | null;
  final_status: FinalStatus;
  ingestion_attempts: number;
  extraction_attempts: number;
  verifier_attempts: number;
  verifier_flags: string[];
  degraded_rag_mode: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface SubmissionDetail extends SubmissionSummary {
  raw_email_text: string;
  attachment_paths: string[];
  parsed_markdown: string | null;
  detected_forms: string[];
  extracted_cope: CommercialPropertySubmission | null;
  extracted_payload_sha256: string | null;
  triage_snapshot_sha256: string | null;
  triggered_rules: RuleTrace[];
  guideline_citations: string[];
  broker_checklist: string[];
  error_logs: StageError[];
  telemetry: StageTelemetry[];
  hitl_resolution_notes: string | null;
}

export interface SubmitResponse {
  submission_id: string;
  bundle_sha256: string;
  final_status: FinalStatus;
  disposition: Disposition | null;
  is_duplicate: boolean;
}

export interface SSEEventPayload {
  submission_id: string;
  event: string;
  timestamp: string;
  data: Record<string, unknown>;
}
