import type {
  CommercialPropertySubmission,
  Disposition,
  RuleTrace,
  SSEEventPayload,
  SubmissionDetail,
  SubmissionSummary,
  SubmitResponse,
} from "../types/underwriting";

const INITIAL_DEMO_RECORDS: SubmissionDetail[] = [
  {
    submission_id: "3d98b81b-404a-4f15-a6f6-681e18996f7d",
    bundle_sha256: "a1d655e04991427756fbd42e7278dd0b546909a8ef64bb623241d6b714ee28d0",
    applicant_name: "Midwest Precision Logistics LLC",
    broker_name: "Aon Commercial Risk",
    total_insured_value: 4000000,
    state_code: "OH",
    disposition: "AUTO_QUOTE",
    final_status: "RELEASED",
    ingestion_attempts: 1,
    extraction_attempts: 1,
    verifier_attempts: 1,
    verifier_flags: [],
    degraded_rag_mode: false,
    created_at: "2026-12-13T13:19:00Z",
    updated_at: "2026-12-13T13:19:02Z",
    raw_email_text: "Please quote attached Commercial Property ACORD 140, SOV, and 5-year Loss Runs.",
    attachment_paths: ["BDD-01-AUTO-WAREHOUSE.pdf"],
    parsed_markdown: "ACORD 140 COMMERCIAL PROPERTY SECTION\nApplicant: Midwest Precision Logistics LLC\nTIV: $4,000,000",
    detected_forms: ["ACORD_140", "SOV", "LOSS_RUN"],
    extracted_cope: {
      applicant_name: "Midwest Precision Logistics LLC",
      broker_name: "Aon Commercial Risk",
      effective_date: "2027-01-15",
      policy_period_months: 12,
      currency_code: "USD",
      has_acord_140: true,
      has_sov: true,
      has_loss_runs: true,
      loss_run_years_covered: 5,
      iso_construction_class: 5,
      year_built: 2018,
      roof_last_updated_year: 2022,
      square_footage: 45000,
      stories: 2,
      naics_code: "493110",
      occupancy_description: "General Warehousing and Storage",
      hazard_grade: "Low",
      vacancy_pct: 5,
      sprinklered: "Full",
      central_station_fire_alarm: true,
      ppc_score: 3,
      hydrant_distance_ft: 250,
      state_code: "OH",
      flood_zone: "X",
      wildfire_risk_tier: "Low",
      wind_hail_tier: "Inland",
      adjacent_hazard: false,
      building_limit: 2500000,
      bpp_contents_limit: 1000000,
      business_income_limit: 500000,
      total_insured_value: 4000000,
      deductible: 10000,
      claims_count_5yr: 0,
      incurred_losses_5yr: 0,
    },
    extracted_payload_sha256: "f483b219e84d9f55b95ac1e1d49c240010f7b3090a7716a9f09f8d0e3c9c921a",
    triage_snapshot_sha256: "f483b219e84d9f55b95ac1e1d49c240010f7b3090a7716a9f09f8d0e3c9c921a",
    triggered_rules: [
      {
        rule_id: "RULE-AUTO-001",
        priority: 5,
        disposition: "AUTO_QUOTE",
        matched: true,
        description:
          "Clean first-pass extraction, TIV < $5M, ISO Class >= 4, Full sprinklers, zero 5yr claims/losses, Inland wind/hail, Flood Zone X.",
        actual_values: {
          ingestion_attempts: 1,
          extraction_attempts: 1,
          total_insured_value: 4000000,
          iso_construction_class: 5,
          sprinklered: "Full",
          claims_count_5yr: 0,
          incurred_losses_5yr: 0,
          wind_hail_tier: "Inland",
          flood_zone: "X",
        },
      },
    ],
    guideline_citations: [
      "[UW-MAN-5.1] Straight-Through Auto-Quote Authority: Section 5.1: First-pass verified submissions with TIV < $5M, ISO Class >= 4, Full NFPA-13 sprinklers, zero 5-year claims/losses, Inland wind, and Flood Zone X qualify for automated quote release.",
    ],
    broker_checklist: [],
    error_logs: [],
    telemetry: [],
    hitl_resolution_notes: null,
  },
  {
    submission_id: "9851980f-9e1b-4515-b469-13570841d86d",
    bundle_sha256: "7b39f10b2f3cc374f13f1c7cb9b0f2d987e4d1230a1e91d3b5cc54e84c521011",
    applicant_name: "Biscayne Bay Retail Plaza LLC",
    broker_name: "Risk Strategies",
    total_insured_value: 9000000,
    state_code: "FL",
    disposition: "SENIOR_REFERRAL",
    final_status: "RELEASED",
    ingestion_attempts: 1,
    extraction_attempts: 1,
    verifier_attempts: 1,
    verifier_flags: [],
    degraded_rag_mode: false,
    created_at: "2026-12-13T13:15:00Z",
    updated_at: "2026-12-13T13:15:03Z",
    raw_email_text: "Miami FL coastal retail plaza in Tier 1 Wind and Flood Zone AE.",
    attachment_paths: ["BDD-10-REF-COASTAL-FLOOD.pdf"],
    parsed_markdown: "ACORD 140 COMMERCIAL PROPERTY SECTION\nApplicant: Biscayne Bay Retail Plaza LLC\nState: FL / Flood Zone AE",
    detected_forms: ["ACORD_140", "SOV", "LOSS_RUN"],
    extracted_cope: {
      applicant_name: "Biscayne Bay Retail Plaza LLC",
      broker_name: "Risk Strategies",
      effective_date: "2027-02-10",
      policy_period_months: 12,
      currency_code: "USD",
      has_acord_140: true,
      has_sov: true,
      has_loss_runs: true,
      loss_run_years_covered: 5,
      iso_construction_class: 5,
      year_built: 2014,
      roof_last_updated_year: 2020,
      square_footage: 40000,
      stories: 2,
      naics_code: "531120",
      occupancy_description: "Lessors of Nonresidential Buildings",
      hazard_grade: "Low",
      vacancy_pct: 8,
      sprinklered: "Full",
      central_station_fire_alarm: true,
      ppc_score: 2,
      hydrant_distance_ft: 200,
      state_code: "FL",
      flood_zone: "AE",
      wildfire_risk_tier: "Low",
      wind_hail_tier: "Tier_1_Coastal",
      adjacent_hazard: false,
      building_limit: 7000000,
      bpp_contents_limit: 1000000,
      business_income_limit: 1000000,
      total_insured_value: 9000000,
      deductible: 50000,
      claims_count_5yr: 0,
      incurred_losses_5yr: 0,
    },
    extracted_payload_sha256: "b7c09042cb2f0bb84a207cf9eb2aa6f04e84a9b1b1c99a01fa22cf2116bc44d0",
    triage_snapshot_sha256: "b7c09042cb2f0bb84a207cf9eb2aa6f04e84a9b1b1c99a01fa22cf2116bc44d0",
    triggered_rules: [
      {
        rule_id: "RULE-REF-003",
        priority: 3,
        disposition: "SENIOR_REFERRAL",
        matched: true,
        description: "Catastrophe exposure: Tier 1 Coastal wind/hail or SFHA flood zone (A/AE/V/VE).",
        actual_values: {
          wind_hail_tier: "Tier_1_Coastal",
          flood_zone: "AE",
        },
      },
    ],
    guideline_citations: [
      "[UW-MAN-4.3] Tier 1 Coastal Wind & SFHA Flood Exposure: Section 4.3: Locations in Wind/Hail Tier 1 Coastal counties or FEMA Special Flood Hazard Areas (Zones A, AE, V, VE) require CAT modeling and Senior Underwriter sublimit/percentage deductible approval.",
    ],
    broker_checklist: [],
    error_logs: [],
    telemetry: [],
    hitl_resolution_notes: null,
  },
  {
    submission_id: "73d63642-7f9a-498f-9214-83bb890aa110",
    bundle_sha256: "44f97e10291aa83b0f5e15a6c7b7e5f873f29a8f1f30c2a3a5e8f814bb4f8a22",
    applicant_name: "Beacon Hill Medical Office LLC",
    broker_name: "NFP Corp",
    total_insured_value: 5500000,
    state_code: "MA",
    disposition: "INCOMPLETE_SUBMISSION",
    final_status: "RELEASED",
    ingestion_attempts: 1,
    extraction_attempts: 1,
    verifier_attempts: 1,
    verifier_flags: [],
    degraded_rag_mode: false,
    created_at: "2026-12-13T13:14:00Z",
    updated_at: "2026-12-13T13:14:02Z",
    raw_email_text: "ACORD 140 & SOV for Beacon Hill Medical Office; loss runs pending from prior carrier.",
    attachment_paths: ["BDD-15-INC-MISSING-LOSS-RUNS.pdf"],
    parsed_markdown: "ACORD 140 COMMERCIAL PROPERTY SECTION\nApplicant: Beacon Hill Medical Office LLC\nNo carrier Loss Runs enclosed.",
    detected_forms: ["ACORD_140", "SOV", "LOSS_RUN"],
    extracted_cope: {
      applicant_name: "Beacon Hill Medical Office LLC",
      broker_name: "NFP Corp",
      effective_date: "2027-03-01",
      policy_period_months: 12,
      currency_code: "USD",
      has_acord_140: true,
      has_sov: true,
      has_loss_runs: false,
      loss_run_years_covered: 0,
      iso_construction_class: 5,
      year_built: 2017,
      roof_last_updated_year: 2017,
      square_footage: 30000,
      stories: 3,
      naics_code: "621111",
      occupancy_description: "Offices of Physicians",
      hazard_grade: "Low",
      vacancy_pct: 5,
      sprinklered: "Full",
      central_station_fire_alarm: true,
      ppc_score: 2,
      hydrant_distance_ft: 150,
      state_code: "MA",
      flood_zone: "X",
      wildfire_risk_tier: "Low",
      wind_hail_tier: "Inland",
      adjacent_hazard: false,
      building_limit: 4000000,
      bpp_contents_limit: 1000000,
      business_income_limit: 500000,
      total_insured_value: 5500000,
      deductible: 10000,
      claims_count_5yr: null,
      incurred_losses_5yr: null,
    },
    extracted_payload_sha256: "9b1e39d66316e7e9d918b7e34a62f811314d62bf08fd6eb5cb071ff73d68f401",
    triage_snapshot_sha256: "9b1e39d66316e7e9d918b7e34a62f811314d62bf08fd6eb5cb071ff73d68f401",
    triggered_rules: [
      {
        rule_id: "RULE-INC-001",
        priority: 2,
        disposition: "INCOMPLETE_SUBMISSION",
        matched: true,
        description: "Missing ACORD 140, Loss Runs, or fewer than 3 years of loss history.",
        actual_values: {
          has_acord_140: true,
          has_loss_runs: false,
          loss_run_years_covered: 0,
        },
      },
    ],
    guideline_citations: [],
    broker_checklist: [
      "Provide currently valued carrier-issued Loss Runs covering at least 3 years (5 years preferred).",
      "Supply missing mandatory COPE/valuation fields: claims_count_5yr, incurred_losses_5yr.",
    ],
    error_logs: [],
    telemetry: [],
    hitl_resolution_notes: null,
  },
  {
    submission_id: "20c7ba82-36c1-44f2-a312-9cd785200201",
    bundle_sha256: "6cf911258e529d6cc41ef7fb706f91889a787db0a7e67f680f5d4282f6841c09",
    applicant_name: "Liberty Pyrotechnics Manufacturing",
    broker_name: "Apex Specialty",
    total_insured_value: 3500000,
    state_code: "IN",
    disposition: "DECLINE",
    final_status: "RELEASED",
    ingestion_attempts: 1,
    extraction_attempts: 1,
    verifier_attempts: 1,
    verifier_flags: [],
    degraded_rag_mode: false,
    created_at: "2026-12-13T13:13:00Z",
    updated_at: "2026-12-13T13:13:02Z",
    raw_email_text: "Submission for Liberty Pyrotechnics Manufacturing warehouse in IN.",
    attachment_paths: ["BDD-17-DEC-PROHIBITED-PYRO.pdf"],
    parsed_markdown: "ACORD 140 COMMERCIAL PROPERTY SECTION\nApplicant: Liberty Pyrotechnics Manufacturing\nNAICS: 325998 Prohibited Class",
    detected_forms: ["ACORD_140", "SOV", "LOSS_RUN"],
    extracted_cope: {
      applicant_name: "Liberty Pyrotechnics Manufacturing",
      broker_name: "Apex Specialty",
      effective_date: "2027-01-20",
      policy_period_months: 12,
      currency_code: "USD",
      has_acord_140: true,
      has_sov: true,
      has_loss_runs: true,
      loss_run_years_covered: 5,
      iso_construction_class: 3,
      year_built: 2011,
      roof_last_updated_year: 2019,
      square_footage: 25000,
      stories: 1,
      naics_code: "325998",
      occupancy_description: "Pyrotechnics and Fireworks Manufacturing",
      hazard_grade: "Prohibited",
      vacancy_pct: 0,
      sprinklered: "Full",
      central_station_fire_alarm: true,
      ppc_score: 4,
      hydrant_distance_ft: 300,
      state_code: "IN",
      flood_zone: "X",
      wildfire_risk_tier: "Low",
      wind_hail_tier: "Inland",
      adjacent_hazard: true,
      building_limit: 2000000,
      bpp_contents_limit: 1000000,
      business_income_limit: 500000,
      total_insured_value: 3500000,
      deductible: 25000,
      claims_count_5yr: 0,
      incurred_losses_5yr: 0,
    },
    extracted_payload_sha256: "e8a12438f9f1a09bc8817d56abfe12ab3c761f1bf9d6a6b89e4b45e1320b983f",
    triage_snapshot_sha256: "e8a12438f9f1a09bc8817d56abfe12ab3c761f1bf9d6a6b89e4b45e1320b983f",
    triggered_rules: [
      {
        rule_id: "RULE-DEC-001",
        priority: 1,
        disposition: "DECLINE",
        matched: true,
        description: "Occupancy hazard grade is Prohibited.",
        actual_values: { hazard_grade: "Prohibited" },
      },
    ],
    guideline_citations: [
      "[UW-MAN-3.1] Prohibited Occupancy Classes: Section 3.1: Risks involving Prohibited occupancies (explosives, pyrotechnics, cannabis cultivation/dispensaries, or unapproved hazmat storage) fall outside binding treaty authority and must be declined immediately.",
    ],
    broker_checklist: [],
    error_logs: [],
    telemetry: [],
    hitl_resolution_notes: null,
  },
  {
    submission_id: "b9b1982a-5bb9-482d-b4a7-a2962fa84815",
    bundle_sha256: "2535305a5216d9332ed278ac4d729aa2aa54905fe9a1781bc887a674fc05d060",
    applicant_name: null,
    broker_name: null,
    total_insured_value: null,
    state_code: null,
    disposition: null,
    final_status: "HITL_EXCEPTION",
    ingestion_attempts: 3,
    extraction_attempts: 0,
    verifier_attempts: 0,
    verifier_flags: [],
    degraded_rag_mode: false,
    created_at: "2026-12-13T13:42:00Z",
    updated_at: "2026-12-13T13:42:01Z",
    raw_email_text: "Please quote attached Commercial Property ACORD 140, SOV, and 5-year Loss Runs.",
    attachment_paths: ["DEMO-SCANNED-BLURRY.pdf"],
    parsed_markdown:
      "### Broker Email Body\n\nPlease quote attached Commercial Property ACORD 140, SOV, and 5-year Loss Runs.\n\n---\n\n### Document: DEMO-SCANNED-BLURRY.pdf\n\n#### Page 1\nACORD 140 blurry scan page 1 - illegible fax",
    detected_forms: ["ACORD_140"],
    extracted_cope: null,
    extracted_payload_sha256: null,
    triage_snapshot_sha256: null,
    triggered_rules: [],
    guideline_citations: [],
    broker_checklist: [],
    error_logs: [
      {
        stage: "stage1_ingest",
        attempt: 1,
        error_code: "LOW_CHAR_DENSITY_SCANNED_PDF",
        message: "PDF page(s) [1] have character density below 150.0 chars/page (likely scanned or blank image PDF).",
        field_path: "char_density_per_page",
        timestamp: "2026-12-13T13:42:00Z",
      },
      {
        stage: "stage1_ingest",
        attempt: 2,
        error_code: "LOW_CHAR_DENSITY_SCANNED_PDF",
        message: "PDF page(s) [1] have character density below 150.0 chars/page (likely scanned or blank image PDF).",
        field_path: "char_density_per_page",
        timestamp: "2026-12-13T13:42:00Z",
      },
      {
        stage: "stage1_ingest",
        attempt: 3,
        error_code: "LOW_CHAR_DENSITY_SCANNED_PDF",
        message: "PDF page(s) [1] have character density below 150.0 chars/page (likely scanned or blank image PDF).",
        field_path: "char_density_per_page",
        timestamp: "2026-12-13T13:42:01Z",
      },
    ],
    telemetry: [],
    hitl_resolution_notes: null,
  },
];

const demoStore: Map<string, SubmissionDetail> = new Map(
  INITIAL_DEMO_RECORDS.map((r) => [r.submission_id, structuredClone(r)])
);

function toSummary(detail: SubmissionDetail): SubmissionSummary {
  return {
    submission_id: detail.submission_id,
    bundle_sha256: detail.bundle_sha256,
    applicant_name: detail.applicant_name,
    broker_name: detail.broker_name,
    total_insured_value: detail.total_insured_value,
    state_code: detail.state_code,
    disposition: detail.disposition,
    final_status: detail.final_status,
    ingestion_attempts: detail.ingestion_attempts,
    extraction_attempts: detail.extraction_attempts,
    verifier_attempts: detail.verifier_attempts,
    verifier_flags: detail.verifier_flags,
    degraded_rag_mode: detail.degraded_rag_mode,
    created_at: detail.created_at,
    updated_at: detail.updated_at,
  };
}

export function listDemoSubmissions(params?: {
  disposition?: string;
  final_status?: string;
}): { items: SubmissionSummary[]; count: number } {
  let rows = Array.from(demoStore.values()).sort((a, b) =>
    (b.created_at || "").localeCompare(a.created_at || "")
  );
  if (params?.disposition && params.disposition !== "ALL") {
    rows = rows.filter((r) => r.disposition === params.disposition);
  }
  if (params?.final_status && params.final_status !== "ALL") {
    rows = rows.filter((r) => r.final_status === params.final_status);
  }
  return { items: rows.map(toSummary), count: rows.length };
}

export function getDemoSubmission(submissionId: string): SubmissionDetail {
  const found = demoStore.get(submissionId);
  if (!found) {
    throw new Error(`Submission ${submissionId} not found`);
  }
  return structuredClone(found);
}

function evaluateDeterministicTriageDemo(
  cope: CommercialPropertySubmission,
  ingestionAttempts: number,
  extractionAttempts: number
): { disposition: Disposition; rules: RuleTrace[]; citations: string[]; checklist: string[] } {
  if (
    cope.hazard_grade === "Prohibited" ||
    cope.vacancy_pct > 40 ||
    cope.total_insured_value > 100_000_000 ||
    (cope.iso_construction_class === 1 &&
      cope.sprinklered === "None" &&
      cope.total_insured_value > 5_000_000)
  ) {
    return {
      disposition: "DECLINE",
      rules: [
        {
          rule_id: "RULE-DEC-001",
          priority: 1,
          disposition: "DECLINE",
          matched: true,
          description: "Priority 1 Decline criteria triggered.",
          actual_values: {
            hazard_grade: cope.hazard_grade,
            vacancy_pct: cope.vacancy_pct,
            total_insured_value: cope.total_insured_value,
          },
        },
      ],
      citations: [
        "[UW-MAN-3.1] Prohibited / Capacity Guidelines: Risk falls outside underwriting treaty authority.",
      ],
      checklist: [],
    };
  }

  if (!cope.has_acord_140 || !cope.has_loss_runs || cope.loss_run_years_covered < 3) {
    return {
      disposition: "INCOMPLETE_SUBMISSION",
      rules: [
        {
          rule_id: "RULE-INC-001",
          priority: 2,
          disposition: "INCOMPLETE_SUBMISSION",
          matched: true,
          description: "Missing ACORD 140, Loss Runs, or < 3 years of loss history.",
          actual_values: {
            has_acord_140: cope.has_acord_140,
            has_loss_runs: cope.has_loss_runs,
            loss_run_years_covered: cope.loss_run_years_covered,
          },
        },
      ],
      citations: [],
      checklist: ["Provide signed ACORD 140 and 3+ years of valued carrier Loss Runs."],
    };
  }

  const sfha = new Set(["A", "AE", "V", "VE"]);
  if (
    (cope.total_insured_value >= 25_000_000 && cope.total_insured_value <= 100_000_000) ||
    (cope.claims_count_5yr ?? 0) >= 3 ||
    (cope.incurred_losses_5yr ?? 0) > 250_000 ||
    cope.wind_hail_tier === "Tier_1_Coastal" ||
    sfha.has(cope.flood_zone.toUpperCase())
  ) {
    return {
      disposition: "SENIOR_REFERRAL",
      rules: [
        {
          rule_id: "RULE-REF-003",
          priority: 3,
          disposition: "SENIOR_REFERRAL",
          matched: true,
          description: "Senior Referral triggered (TIV, losses, or CAT flood/wind tier).",
          actual_values: {
            total_insured_value: cope.total_insured_value,
            wind_hail_tier: cope.wind_hail_tier,
            flood_zone: cope.flood_zone,
          },
        },
      ],
      citations: [
        "[UW-MAN-4.3] Senior Underwriter CAT / High-Value Referral guidelines apply.",
      ],
      checklist: [],
    };
  }

  if (
    ingestionAttempts === 1 &&
    extractionAttempts === 1 &&
    cope.total_insured_value < 5_000_000 &&
    cope.iso_construction_class >= 4 &&
    cope.sprinklered === "Full" &&
    (cope.claims_count_5yr ?? 0) === 0 &&
    (cope.incurred_losses_5yr ?? 0) === 0 &&
    cope.wind_hail_tier === "Inland" &&
    cope.flood_zone.toUpperCase() === "X"
  ) {
    return {
      disposition: "AUTO_QUOTE",
      rules: [
        {
          rule_id: "RULE-AUTO-001",
          priority: 5,
          disposition: "AUTO_QUOTE",
          matched: true,
          description: "Eligible for straight-through Auto-Quote.",
          actual_values: { total_insured_value: cope.total_insured_value },
        },
      ],
      citations: ["[UW-MAN-5.1] Straight-Through Auto-Quote Authority."],
      checklist: [],
    };
  }

  return {
    disposition: "STANDARD_QUEUE",
    rules: [
      {
        rule_id: "RULE-STD-001",
        priority: 4,
        disposition: "STANDARD_QUEUE",
        matched: true,
        description:
          "Complete in-appetite submission routed to standard underwriter queue (or downgraded by Retry Authority Floor).",
        actual_values: {
          ingestion_attempts: ingestionAttempts,
          extraction_attempts: extractionAttempts,
          total_insured_value: cope.total_insured_value,
        },
      },
    ],
    citations: [],
    checklist: [],
  };
}

export function resolveDemoHitlSubmission(
  submissionId: string,
  correctedCope: CommercialPropertySubmission,
  reviewerNotes: string
): SubmissionDetail {
  const existing = demoStore.get(submissionId);
  if (!existing) {
    throw new Error(`Submission ${submissionId} not found`);
  }
  const ingAttempts = Math.max(1, existing.ingestion_attempts);
  const extAttempts = Math.max(1, existing.extraction_attempts);
  const res = evaluateDeterministicTriageDemo(correctedCope, ingAttempts, extAttempts);
  const updated: SubmissionDetail = {
    ...existing,
    applicant_name: correctedCope.applicant_name,
    broker_name: correctedCope.broker_name,
    total_insured_value: correctedCope.total_insured_value,
    state_code: correctedCope.state_code,
    extracted_cope: correctedCope,
    disposition: res.disposition,
    final_status: "RELEASED",
    triggered_rules: res.rules,
    guideline_citations: res.citations,
    broker_checklist: res.checklist,
    hitl_resolution_notes: reviewerNotes,
    verifier_attempts: 1,
    updated_at: new Date().toISOString(),
  };
  demoStore.set(submissionId, updated);
  return structuredClone(updated);
}

const activeSimulations = new Map<string, "auto" | "coastal" | "hitl">();

export function createDemoSubmission(
  files: File[],
  rawEmailText: string
): SubmitResponse {
  const id = crypto.randomUUID ? crypto.randomUUID() : `demo-${Date.now()}`;
  const lower = `${files.map((f) => f.name).join(" ")} ${rawEmailText}`.toLowerCase();
  const scenario: "auto" | "coastal" | "hitl" =
    lower.includes("blurry") || lower.includes("scan") || lower.includes("hitl")
      ? "hitl"
      : lower.includes("coastal") || lower.includes("ae") || lower.includes("referral")
        ? "coastal"
        : "auto";

  activeSimulations.set(id, scenario);
  const pending: SubmissionDetail = {
    ...structuredClone(INITIAL_DEMO_RECORDS[0]),
    submission_id: id,
    applicant_name: null,
    broker_name: null,
    total_insured_value: null,
    state_code: null,
    disposition: null,
    final_status: "PENDING",
    ingestion_attempts: 0,
    extraction_attempts: 0,
    verifier_attempts: 0,
    raw_email_text: rawEmailText,
    attachment_paths: files.map((f) => f.name),
    extracted_cope: null,
    triggered_rules: [],
    guideline_citations: [],
    broker_checklist: [],
    error_logs: [],
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };
  demoStore.set(id, pending);

  return {
    submission_id: id,
    bundle_sha256: pending.bundle_sha256,
    final_status: "PENDING",
    disposition: null,
    is_duplicate: false,
  };
}

export function subscribeDemoStream(
  submissionId: string,
  onEvent: (evt: SSEEventPayload) => void
): () => void {
  const scenario = activeSimulations.get(submissionId) || "auto";
  const timers: number[] = [];
  const push = (delayMs: number, event: string, data: Record<string, unknown>) => {
    const t = window.setTimeout(() => {
      onEvent({
        submission_id: submissionId,
        event,
        timestamp: new Date().toISOString(),
        data,
      });
    }, delayMs);
    timers.push(t);
  };

  push(150, "SUBMISSION_RECEIVED", { attachment_count: 1 });

  if (scenario === "hitl") {
    const template = structuredClone(INITIAL_DEMO_RECORDS[4]);
    push(450, "STAGE_1_VALIDATION_FAILED", { attempt: 1, error_code: "LOW_CHAR_DENSITY_SCANNED_PDF" });
    push(800, "STAGE_1_VALIDATION_FAILED", { attempt: 2, error_code: "LOW_CHAR_DENSITY_SCANNED_PDF" });
    push(1150, "STAGE_1_VALIDATION_FAILED", { attempt: 3, error_code: "LOW_CHAR_DENSITY_SCANNED_PDF" });
    const t = window.setTimeout(() => {
      demoStore.set(submissionId, {
        ...template,
        submission_id: submissionId,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      });
      onEvent({
        submission_id: submissionId,
        event: "HITL_EXCEPTION",
        timestamp: new Date().toISOString(),
        data: { final_status: "HITL_EXCEPTION" },
      });
    }, 1500);
    timers.push(t);
  } else {
    const template = structuredClone(
      scenario === "coastal" ? INITIAL_DEMO_RECORDS[1] : INITIAL_DEMO_RECORDS[0]
    );
    push(400, "STAGE_1_INGESTED", {
      attempt: 1,
      valid: true,
      detected_forms: ["ACORD_140", "SOV", "LOSS_RUN"],
    });
    push(850, "STAGE_2_EXTRACTED", {
      attempt: 1,
      valid: true,
      model_used: "gemini-3.5-flash-lite",
      degraded_rag_mode: false,
    });
    push(1250, "STAGE_3_TRIAGED", {
      disposition: template.disposition,
      triggered_rules: template.triggered_rules,
    });
    const t = window.setTimeout(() => {
      demoStore.set(submissionId, {
        ...template,
        submission_id: submissionId,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      });
      onEvent({
        submission_id: submissionId,
        event: "STAGE_4_RELEASED",
        timestamp: new Date().toISOString(),
        data: {
          final_status: "RELEASED",
          disposition: template.disposition,
          guideline_citations: template.guideline_citations,
        },
      });
    }, 1600);
    timers.push(t);
  }

  return () => timers.forEach((id) => window.clearTimeout(id));
}
