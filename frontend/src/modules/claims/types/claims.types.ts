import type { ClaimId, SessionId, UserId } from "@/shared/types/id";

export type ClaimStatus =
  | "PROCESSING"
  | "AWAITING_HUMAN_APPROVAL"
  | "COMPLETED";

export type AgentRecommendation = "APPROVED" | "REJECTED" | "HUMAN_REVIEW";
export type HumanDecision = "APPROVED" | "REJECTED";
export type SeverityLevel = "info" | "warning" | "critical";
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export interface ExecutionTraceStep {
  step: number;
  node: string;
  status: string;
  latencyMs: number;
  summary: string;
}

export interface LineItem {
  description: string;
  amount: number;
}

export interface VisualAssessment {
  damageDetected: boolean;
  severity: string;
  matchesClaimedType: boolean;
  notes: string;
}

export interface FieldProvenance {
  sourceFile: string;
  pageNumber: number | null;
  fieldConfidence: number;
}

export interface ExtractedClaim {
  policyNumber: string | null;
  claimantName: string | null;
  incidentDate: string | null;
  filingDate: string | null;
  damageType: string | null;
  claimedAmount: number | null;
  lineItems: LineItem[];
  visualAssessment: VisualAssessment | null;
  fieldProvenance: Record<string, FieldProvenance>;
  extractionConfidence: number;
  extractionWarnings: string[];
}

export interface PolicyDetails {
  found: boolean;
  policyNumber: string | null;
  holderName: string | null;
  policyType: string | null;
  status: string | null;
  startDate: string | null;
  endDate: string | null;
  coverageLimit: number | null;
  deductible: number | null;
  waitingPeriodDays: number | null;
  coveredDamages: string[];
  exclusions: string[];
}

export interface RuleEvaluationItem {
  code: string;
  title: string;
  message: string;
  severity: SeverityLevel;
}

export interface PayoutBreakdown {
  claimedAmount: number;
  deductible: number;
  coverageLimit: number;
  netPayableEstimate: number;
}

export interface RulesResult {
  passedAllRules: boolean;
  payoutBreakdown: PayoutBreakdown | null;
  passedRules: RuleEvaluationItem[];
  failedRules: RuleEvaluationItem[];
}

export interface FraudFlagItem {
  code: string;
  title: string;
  message: string;
  severity: SeverityLevel;
  points: number;
}

export interface FraudResult {
  fraudScore: number;
  riskLevel: RiskLevel;
  triggeredFlags: FraudFlagItem[];
}

export interface ClaimAnalysis {
  sessionId: SessionId;
  customerUserId: UserId | null;
  status: ClaimStatus;
  extractedClaim: ExtractedClaim;
  policyDetails: PolicyDetails | null;
  rulesResult: RulesResult | null;
  fraudResult: FraudResult | null;
  agentRecommendation: AgentRecommendation;
  reasoning: string;
  executionTrace: ExecutionTraceStep[];
}

export interface ClaimHistoryRecord {
  claimId: ClaimId;
  sessionId: SessionId;
  customerUserId: UserId | null;
  policyNumber: string;
  incidentDate: string;
  filingDate: string | null;
  damageType: string;
  claimedAmount: number;
  netPayable: number | null;
  fraudScore: number | null;
  riskLevel: string | null;
  agentRecommendation: string | null;
  finalDecision: string;
  wasOverridden: boolean;
  reviewerNotes: string | null;
  resolvedAt: string | null;
}

export interface ReEvaluatePayload {
  fieldOverrides: Record<string, unknown>;
  adjusterFeedback: string;
}

export interface FinalizeClaimPayload {
  humanDecision: HumanDecision;
  reviewerNotes: string;
}

export type ClaimSseEventType =
  | "step_started"
  | "tool_completed"
  | "agent_thought"
  | "awaiting_approval"
  | "error";

export interface ClaimStreamEvent {
  id: string;
  event: ClaimSseEventType;
  node: string;
  message: string;
  timestamp: string;
  latencyMs?: number;
  metadata?: Record<string, unknown>;
}

