import { ApiError } from "@/shared/api-client";
import { toClaimId, toSessionId, toUserId } from "@/shared/types/id";
import type {
  AgentRecommendation,
  ClaimAnalysis,
  ClaimHistoryRecord,
  ClaimStatus,
  ExecutionTraceStep,
  ExtractedClaim,
  FieldProvenance,
  FraudFlagItem,
  FraudResult,
  LineItem,
  PolicyDetails,
  RiskLevel,
  RuleEvaluationItem,
  RulesResult,
  SeverityLevel,
} from "./claims.types";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asString(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}

function asNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function asSeverity(value: unknown): SeverityLevel {
  if (value === "info" || value === "warning" || value === "critical") {
    return value;
  }
  return "info";
}

function asClaimStatus(value: unknown): ClaimStatus {
  if (
    value === "PROCESSING" ||
    value === "AWAITING_HUMAN_APPROVAL" ||
    value === "COMPLETED"
  ) {
    return value;
  }
  return "PROCESSING";
}

function asRecommendation(value: unknown): AgentRecommendation {
  if (
    value === "APPROVED" ||
    value === "REJECTED" ||
    value === "HUMAN_REVIEW"
  ) {
    return value;
  }
  return "HUMAN_REVIEW";
}

function asRiskLevel(value: unknown): RiskLevel {
  if (
    value === "LOW" ||
    value === "MEDIUM" ||
    value === "HIGH" ||
    value === "CRITICAL"
  ) {
    return value;
  }
  return "MEDIUM";
}

function parseLineItems(raw: unknown): LineItem[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter(isRecord).map((item) => ({
    description: asString(item.description) ?? "Item",
    amount: asNumber(item.amount) ?? 0,
  }));
}

function parseFieldProvenance(raw: unknown): Record<string, FieldProvenance> {
  if (!isRecord(raw)) return {};
  const result: Record<string, FieldProvenance> = {};
  for (const [key, val] of Object.entries(raw)) {
    if (!isRecord(val)) continue;
    result[key] = {
      sourceFile: asString(val.source_file) ?? asString(val.sourceFile) ?? "document",
      pageNumber: asNumber(val.page_number) ?? asNumber(val.pageNumber),
      fieldConfidence:
        asNumber(val.field_confidence) ?? asNumber(val.fieldConfidence) ?? 0.85,
    };
  }
  return result;
}

function parseExtractedClaim(raw: unknown): ExtractedClaim {
  if (!isRecord(raw)) {
    return {
      policyNumber: null,
      claimantName: null,
      incidentDate: null,
      filingDate: null,
      damageType: null,
      claimedAmount: null,
      lineItems: [],
      visualAssessment: null,
      fieldProvenance: {},
      extractionConfidence: 0,
      extractionWarnings: [],
    };
  }

  const vaRaw = isRecord(raw.visual_assessment)
    ? raw.visual_assessment
    : isRecord(raw.visualAssessment)
      ? raw.visualAssessment
      : null;

  return {
    policyNumber: asString(raw.policy_number) ?? asString(raw.policyNumber),
    claimantName: asString(raw.claimant_name) ?? asString(raw.claimantName),
    incidentDate: asString(raw.incident_date) ?? asString(raw.incidentDate),
    filingDate: asString(raw.filing_date) ?? asString(raw.filingDate),
    damageType: asString(raw.damage_type) ?? asString(raw.damageType),
    claimedAmount: asNumber(raw.claimed_amount) ?? asNumber(raw.claimedAmount),
    lineItems: parseLineItems(raw.line_items ?? raw.lineItems),
    visualAssessment: vaRaw
      ? {
          damageDetected: Boolean(
            vaRaw.damage_detected ?? vaRaw.damageDetected ?? true,
          ),
          severity: asString(vaRaw.severity) ?? "moderate",
          matchesClaimedType: Boolean(
            vaRaw.matches_claimed_type ?? vaRaw.matchesClaimedType ?? true,
          ),
          notes: asString(vaRaw.notes) ?? "",
        }
      : null,
    fieldProvenance: parseFieldProvenance(
      raw.field_provenance ?? raw.fieldProvenance,
    ),
    extractionConfidence:
      asNumber(raw.extraction_confidence) ??
      asNumber(raw.extractionConfidence) ??
      0.85,
    extractionWarnings: Array.isArray(raw.extraction_warnings)
      ? raw.extraction_warnings.filter((w): w is string => typeof w === "string")
      : [],
  };
}

function parsePolicyDetails(raw: unknown): PolicyDetails | null {
  if (!isRecord(raw)) return null;
  return {
    found: Boolean(raw.found ?? true),
    policyNumber: asString(raw.policy_number) ?? asString(raw.policyNumber),
    holderName: asString(raw.holder_name) ?? asString(raw.holderName),
    policyType: asString(raw.policy_type) ?? asString(raw.policyType),
    status: asString(raw.status),
    startDate: asString(raw.start_date) ?? asString(raw.startDate),
    endDate: asString(raw.end_date) ?? asString(raw.endDate),
    coverageLimit: asNumber(raw.coverage_limit) ?? asNumber(raw.coverageLimit),
    deductible: asNumber(raw.deductible),
    waitingPeriodDays:
      asNumber(raw.waiting_period_days) ?? asNumber(raw.waitingPeriodDays),
    coveredDamages: Array.isArray(raw.covered_damages)
      ? raw.covered_damages.filter((d): d is string => typeof d === "string")
      : [],
    exclusions: Array.isArray(raw.exclusions)
      ? raw.exclusions.filter((d): d is string => typeof d === "string")
      : [],
  };
}

function parseRuleList(raw: unknown): RuleEvaluationItem[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter(isRecord).map((r) => ({
    code: asString(r.code) ?? "RULE",
    title: asString(r.title) ?? "Rule Check",
    message: asString(r.message) ?? "",
    severity: asSeverity(r.severity),
  }));
}

function parseRulesResult(raw: unknown): RulesResult | null {
  if (!isRecord(raw)) return null;
  const payoutRaw = isRecord(raw.payout_breakdown)
    ? raw.payout_breakdown
    : isRecord(raw.payoutBreakdown)
      ? raw.payoutBreakdown
      : null;

  return {
    passedAllRules: Boolean(
      raw.passed_all_rules ?? raw.passedAllRules ?? false,
    ),
    payoutBreakdown: payoutRaw
      ? {
          claimedAmount:
            asNumber(payoutRaw.claimed_amount) ??
            asNumber(payoutRaw.claimedAmount) ??
            0,
          deductible: asNumber(payoutRaw.deductible) ?? 0,
          coverageLimit:
            asNumber(payoutRaw.coverage_limit) ??
            asNumber(payoutRaw.coverageLimit) ??
            0,
          netPayableEstimate:
            asNumber(payoutRaw.net_payable_estimate) ??
            asNumber(payoutRaw.netPayableEstimate) ??
            0,
        }
      : null,
    passedRules: parseRuleList(raw.passed_rules ?? raw.passedRules),
    failedRules: parseRuleList(raw.failed_rules ?? raw.failedRules),
  };
}

function parseFraudFlags(raw: unknown): FraudFlagItem[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter(isRecord).map((flag) => ({
    code: asString(flag.code) ?? "FLAG",
    title: asString(flag.title) ?? "Fraud Indicator",
    message: asString(flag.message) ?? "",
    severity: asSeverity(flag.severity),
    points: asNumber(flag.points) ?? 0,
  }));
}

function parseFraudResult(raw: unknown): FraudResult | null {
  if (!isRecord(raw)) return null;
  return {
    fraudScore: asNumber(raw.fraud_score) ?? asNumber(raw.fraudScore) ?? 0,
    riskLevel: asRiskLevel(raw.risk_level ?? raw.riskLevel),
    triggeredFlags: parseFraudFlags(
      raw.triggered_flags ?? raw.triggeredFlags,
    ),
  };
}

function parseExecutionTrace(raw: unknown): ExecutionTraceStep[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter(isRecord).map((step, index) => ({
    step: asNumber(step.step) ?? index + 1,
    node: asString(step.node) ?? "unknown_node",
    status: asString(step.status) ?? "completed",
    latencyMs: asNumber(step.latency_ms) ?? asNumber(step.latencyMs) ?? 0,
    summary: asString(step.summary) ?? "",
  }));
}

export function parseClaimAnalysis(raw: unknown): ClaimAnalysis {
  if (!isRecord(raw) || typeof raw.session_id !== "string") {
    throw new ApiError(
      "Invalid ClaimAnalysisResponse payload from API.",
      500,
      "CONTRACT_DRIFT",
    );
  }
  return {
    sessionId: toSessionId(raw.session_id),
    customerUserId:
      typeof raw.customer_user_id === "string"
        ? toUserId(raw.customer_user_id)
        : null,
    status: asClaimStatus(raw.status),
    extractedClaim: parseExtractedClaim(raw.extracted_claim),
    policyDetails: parsePolicyDetails(raw.policy_details),
    rulesResult: parseRulesResult(raw.rules_result),
    fraudResult: parseFraudResult(raw.fraud_result),
    agentRecommendation: asRecommendation(raw.agent_recommendation),
    reasoning: asString(raw.reasoning) ?? "",
    executionTrace: parseExecutionTrace(raw.execution_trace),
  };
}

export function parseClaimHistoryList(raw: unknown): ClaimHistoryRecord[] {
  if (!Array.isArray(raw)) {
    throw new ApiError(
      "Expected array of ClaimHistoryItem from API.",
      500,
      "CONTRACT_DRIFT",
    );
  }
  return raw.filter(isRecord).map((row) => ({
    claimId: toClaimId(asString(row.claim_id) ?? "unknown"),
    sessionId: toSessionId(asString(row.session_id) ?? "unknown"),
    customerUserId:
      typeof row.customer_user_id === "string"
        ? toUserId(row.customer_user_id)
        : null,
    policyNumber: asString(row.policy_number) ?? "—",
    incidentDate: asString(row.incident_date) ?? "—",
    filingDate: asString(row.filing_date),
    damageType: asString(row.damage_type) ?? "other",
    claimedAmount: asNumber(row.claimed_amount) ?? 0,
    netPayable: asNumber(row.net_payable),
    fraudScore: asNumber(row.fraud_score),
    riskLevel: asString(row.risk_level),
    agentRecommendation: asString(row.agent_recommendation),
    finalDecision: asString(row.final_decision) ?? "PENDING",
    wasOverridden: Boolean(row.was_overridden),
    reviewerNotes: asString(row.reviewer_notes),
    resolvedAt: asString(row.resolved_at),
  }));
}

