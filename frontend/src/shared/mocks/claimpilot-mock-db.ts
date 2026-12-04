import type { AuthTokenPayload, UserProfile } from "@/modules/auth";
import type {
  ClaimAnalysis,
  ClaimHistoryRecord,
  HumanDecision,
} from "@/modules/claims";
import type { DashboardMetrics } from "@/modules/dashboard";
import type { NotificationItem } from "@/modules/notifications";
import { ApiError } from "@/shared/api-client";
import {
  toClaimId,
  toNotificationId,
  toSessionId,
  toUserId,
} from "@/shared/types/id";

export interface MockCredentialAccount {
  email: string;
  password: string;
  user: UserProfile;
}

export const MOCK_ACCOUNTS: MockCredentialAccount[] = [
  {
    email: "manager@claimpilot.ai",
    password: "DevManagerPass!2026",
    user: {
      userId: toUserId("usr-mgr-001"),
      email: "manager@claimpilot.ai",
      fullName: "Elena Vance (Lead Adjuster)",
      role: "MANAGER",
      linkedPolicyNumber: null,
      createdAt: "2026-01-10T09:00:00Z",
    },
  },
  {
    email: "customer@claimpilot.ai",
    password: "DevCustomerPass!2026",
    user: {
      userId: toUserId("usr-cust-001"),
      email: "customer@claimpilot.ai",
      fullName: "Marcus Sterling",
      role: "CUSTOMER",
      linkedPolicyNumber: "POL-AUTO-2026-8841",
      createdAt: "2026-02-01T10:30:00Z",
    },
  },
  {
    email: "priya.nair@claimpilot.ai",
    password: "DevCustomerPass!2026",
    user: {
      userId: toUserId("usr-cust-002"),
      email: "priya.nair@claimpilot.ai",
      fullName: "Priya Nair",
      role: "CUSTOMER",
      linkedPolicyNumber: "POL-HOME-2026-4410",
      createdAt: "2026-02-14T14:15:00Z",
    },
  },
];

const INITIAL_SESSIONS: Record<string, ClaimAnalysis> = {
  "sess-valid-001": {
    sessionId: toSessionId("sess-valid-001"),
    customerUserId: toUserId("usr-cust-001"),
    status: "AWAITING_HUMAN_APPROVAL",
    extractedClaim: {
      policyNumber: "POL-AUTO-2026-8841",
      claimantName: "Marcus Sterling",
      incidentDate: "2026-11-28",
      filingDate: "2026-11-30",
      damageType: "collision",
      claimedAmount: 4850,
      lineItems: [
        { description: "Front bumper assembly replacement", amount: 2150 },
        { description: "LED headlamp housing (driver side)", amount: 1450 },
        { description: "Paint & calibration labor (12 hrs)", amount: 1250 },
      ],
      visualAssessment: {
        damageDetected: true,
        severity: "moderate",
        matchesClaimedType: true,
        notes:
          "Front-left impact damage visible on bumper fascia and headlamp mount. Consistent with low-speed urban collision.",
      },
      fieldProvenance: {
        policy_number: {
          sourceFile: "01_valid_claim.pdf",
          pageNumber: 1,
          fieldConfidence: 0.99,
        },
        claimed_amount: {
          sourceFile: "01_valid_claim.pdf",
          pageNumber: 2,
          fieldConfidence: 0.96,
        },
        incident_date: {
          sourceFile: "01_valid_claim.pdf",
          pageNumber: 1,
          fieldConfidence: 0.97,
        },
      },
      extractionConfidence: 0.97,
      extractionWarnings: [],
    },
    policyDetails: {
      found: true,
      policyNumber: "POL-AUTO-2026-8841",
      holderName: "Marcus Sterling",
      policyType: "Comprehensive Auto",
      status: "ACTIVE",
      startDate: "2026-01-01",
      endDate: "2026-12-31",
      coverageLimit: 50000,
      deductible: 500,
      waitingPeriodDays: 14,
      coveredDamages: ["collision", "theft", "fire", "glass"],
      exclusions: ["racing", "wear_and_tear", "intentional_damage"],
    },
    rulesResult: {
      passedAllRules: true,
      payoutBreakdown: {
        claimedAmount: 4850,
        deductible: 500,
        coverageLimit: 50000,
        netPayableEstimate: 4350,
      },
      passedRules: [
        {
          code: "POLICY_ACTIVE",
          title: "Policy Active",
          message: "Policy POL-AUTO-2026-8841 is active on incident date.",
          severity: "info",
        },
        {
          code: "WAITING_PERIOD_MET",
          title: "Waiting Period Satisfied",
          message: "Incident occurred 331 days after policy inception.",
          severity: "info",
        },
        {
          code: "COVERAGE_MATCH",
          title: "Damage Type Covered",
          message: "Collision is explicitly covered under Comprehensive Auto.",
          severity: "info",
        },
        {
          code: "LIMIT_WITHIN_CAP",
          title: "Within Coverage Limit",
          message: "Claimed amount $4,850.00 is within $50,000.00 limit.",
          severity: "info",
        },
      ],
      failedRules: [],
    },
    fraudResult: {
      fraudScore: 12,
      riskLevel: "LOW",
      triggeredFlags: [
        {
          code: "CLEAN_HISTORY",
          title: "No Prior Anomalies",
          message: "No duplicate claims or visual mismatches detected.",
          severity: "info",
          points: 12,
        },
      ],
    },
    agentRecommendation: "APPROVED",
    reasoning:
      "All deterministic policy checks passed with high extraction confidence (97%). Visual inspection corroborates front-left collision damage, no duplicate filings exist, and fraud score is 12/100 (LOW). Recommended payout after $500 deductible is $4,350.00.",
    executionTrace: [
      {
        step: 1,
        node: "ingest_node",
        status: "completed",
        latencyMs: 840,
        summary: "Extracted 7 fields from 01_valid_claim.pdf (conf 0.97).",
      },
      {
        step: 2,
        node: "verify_policy_node",
        status: "completed",
        latencyMs: 115,
        summary: "Policy POL-AUTO-2026-8841 verified ACTIVE; 0 duplicates found.",
      },
      {
        step: 3,
        node: "adjudicate_node",
        status: "completed",
        latencyMs: 92,
        summary: "4/4 rules passed; fraud score 12 (LOW); net payable $4,350.00.",
      },
      {
        step: 4,
        node: "synthesize_node",
        status: "awaiting_approval",
        latencyMs: 410,
        summary: "Recommended APPROVED. Paused at HITL manager gate.",
      },
    ],
  },
  "sess-mismatch-006": {
    sessionId: toSessionId("sess-mismatch-006"),
    customerUserId: toUserId("usr-cust-002"),
    status: "AWAITING_HUMAN_APPROVAL",
    extractedClaim: {
      policyNumber: "POL-HOME-2026-4410",
      claimantName: "Priya Nair",
      incidentDate: "2026-12-01",
      filingDate: "2026-12-02",
      damageType: "water_damage",
      claimedAmount: 18400,
      lineItems: [
        { description: "Emergency water extraction & drying", amount: 6200 },
        { description: "Hardwood flooring replacement (420 sq ft)", amount: 8900 },
        { description: "Drywall & baseboard remediation", amount: 3300 },
      ],
      visualAssessment: {
        damageDetected: true,
        severity: "unclear",
        matchesClaimedType: false,
        notes:
          "Uploaded image (blurry_scan.png) is low-resolution and appears to show exterior siding wear rather than interior water damage.",
      },
      fieldProvenance: {
        policy_number: {
          sourceFile: "06_blurry_scan.pdf",
          pageNumber: 1,
          fieldConfidence: 0.94,
        },
        claimed_amount: {
          sourceFile: "06_blurry_scan.pdf",
          pageNumber: 1,
          fieldConfidence: 0.72,
        },
      },
      extractionConfidence: 0.68,
      extractionWarnings: [
        "Uploaded photo resolution below 480p threshold.",
        "Visual damage classification does not match claimed water_damage.",
      ],
    },
    policyDetails: {
      found: true,
      policyNumber: "POL-HOME-2026-4410",
      holderName: "Priya Nair",
      policyType: "Homeowners Premier",
      status: "ACTIVE",
      startDate: "2026-03-01",
      endDate: "2027-02-28",
      coverageLimit: 120000,
      deductible: 1000,
      waitingPeriodDays: 30,
      coveredDamages: ["water_damage", "fire", "theft"],
      exclusions: ["flood", "neglect", "wear_and_tear"],
    },
    rulesResult: {
      passedAllRules: true,
      payoutBreakdown: {
        claimedAmount: 18400,
        deductible: 1000,
        coverageLimit: 120000,
        netPayableEstimate: 17400,
      },
      passedRules: [
        {
          code: "POLICY_ACTIVE",
          title: "Policy Active",
          message: "Policy POL-HOME-2026-4410 is active.",
          severity: "info",
        },
        {
          code: "COVERAGE_MATCH",
          title: "Damage Type Covered",
          message: "Water damage is covered under Homeowners Premier.",
          severity: "info",
        },
      ],
      failedRules: [],
    },
    fraudResult: {
      fraudScore: 68,
      riskLevel: "HIGH",
      triggeredFlags: [
        {
          code: "VISUAL_MISMATCH",
          title: "Visual Evidence Mismatch",
          message:
            "Submitted photograph does not corroborate interior water damage.",
          severity: "critical",
          points: 35,
        },
        {
          code: "LOW_OCR_CONFIDENCE",
          title: "Low Extraction Confidence",
          message: "Document scan quality yielded 68% extraction confidence.",
          severity: "warning",
          points: 18,
        },
        {
          code: "HIGH_CLAIM_AMOUNT",
          title: "Elevated Claim Value",
          message: "Claimed amount $18,400 exceeds 90th percentile for water claims.",
          severity: "warning",
          points: 15,
        },
      ],
    },
    agentRecommendation: "HUMAN_REVIEW",
    reasoning:
      "Policy rules pass on paper, but visual inspection flagged a mismatch between blurry_scan.png and the claimed water damage, alongside low extraction confidence (68%). Escalated for Senior Adjuster review.",
    executionTrace: [
      {
        step: 1,
        node: "ingest_node",
        status: "completed",
        latencyMs: 1120,
        summary: "Extracted claim data with 2 quality warnings (conf 0.68).",
      },
      {
        step: 2,
        node: "verify_policy_node",
        status: "completed",
        latencyMs: 98,
        summary: "Policy POL-HOME-2026-4410 verified ACTIVE.",
      },
      {
        step: 3,
        node: "adjudicate_node",
        status: "completed",
        latencyMs: 110,
        summary: "Fraud score 68 (HIGH) due to visual mismatch & blurry scan.",
      },
      {
        step: 4,
        node: "synthesize_node",
        status: "awaiting_approval",
        latencyMs: 495,
        summary: "Recommended HUMAN_REVIEW. Paused at HITL manager gate.",
      },
    ],
  },
  "sess-expired-002": {
    sessionId: toSessionId("sess-expired-002"),
    customerUserId: toUserId("usr-cust-001"),
    status: "COMPLETED",
    extractedClaim: {
      policyNumber: "POL-AUTO-2025-1102",
      claimantName: "Marcus Sterling",
      incidentDate: "2026-10-14",
      filingDate: "2026-10-16",
      damageType: "collision",
      claimedAmount: 3200,
      lineItems: [{ description: "Rear quarter panel repair", amount: 3200 }],
      visualAssessment: null,
      fieldProvenance: {},
      extractionConfidence: 0.94,
      extractionWarnings: [],
    },
    policyDetails: {
      found: true,
      policyNumber: "POL-AUTO-2025-1102",
      holderName: "Marcus Sterling",
      policyType: "Standard Auto",
      status: "EXPIRED",
      startDate: "2025-01-01",
      endDate: "2025-12-31",
      coverageLimit: 25000,
      deductible: 500,
      waitingPeriodDays: 14,
      coveredDamages: ["collision"],
      exclusions: ["racing"],
    },
    rulesResult: {
      passedAllRules: false,
      payoutBreakdown: {
        claimedAmount: 3200,
        deductible: 500,
        coverageLimit: 25000,
        netPayableEstimate: 0,
      },
      passedRules: [],
      failedRules: [
        {
          code: "POLICY_EXPIRED",
          title: "Policy Expired",
          message:
            "Policy POL-AUTO-2025-1102 expired on 2025-12-31 prior to incident date 2026-10-14.",
          severity: "critical",
        },
      ],
    },
    fraudResult: {
      fraudScore: 25,
      riskLevel: "LOW",
      triggeredFlags: [],
    },
    agentRecommendation: "REJECTED",
    reasoning:
      "Claim short-circuited for rejection because policy POL-AUTO-2025-1102 was EXPIRED on the date of loss.",
    executionTrace: [
      {
        step: 1,
        node: "ingest_node",
        status: "completed",
        latencyMs: 710,
        summary: "Extracted claim fields from 02_expired_policy.pdf.",
      },
      {
        step: 2,
        node: "verify_policy_node",
        status: "completed",
        latencyMs: 85,
        summary: "Policy status EXPIRED detected.",
      },
      {
        step: 3,
        node: "adjudicate_node",
        status: "completed",
        latencyMs: 42,
        summary: "Failed rule POLICY_EXPIRED. Net payable $0.00.",
      },
      {
        step: 4,
        node: "finalize_node",
        status: "completed",
        latencyMs: 65,
        summary: "Finalized decision REJECTED and notified customer.",
      },
    ],
  },
};

const INITIAL_HISTORY: ClaimHistoryRecord[] = [
  {
    claimId: toClaimId("CLM-2026-0914"),
    sessionId: toSessionId("sess-valid-001"),
    customerUserId: toUserId("usr-cust-001"),
    policyNumber: "POL-AUTO-2026-8841",
    incidentDate: "2026-11-28",
    filingDate: "2026-11-30",
    damageType: "collision",
    claimedAmount: 4850,
    netPayable: 4350,
    fraudScore: 12,
    riskLevel: "LOW",
    agentRecommendation: "APPROVED",
    finalDecision: "PENDING",
    wasOverridden: false,
    reviewerNotes: null,
    resolvedAt: null,
  },
  {
    claimId: toClaimId("CLM-2026-0915"),
    sessionId: toSessionId("sess-mismatch-006"),
    customerUserId: toUserId("usr-cust-002"),
    policyNumber: "POL-HOME-2026-4410",
    incidentDate: "2026-12-01",
    filingDate: "2026-12-02",
    damageType: "water_damage",
    claimedAmount: 18400,
    netPayable: 17400,
    fraudScore: 68,
    riskLevel: "HIGH",
    agentRecommendation: "HUMAN_REVIEW",
    finalDecision: "PENDING",
    wasOverridden: false,
    reviewerNotes: null,
    resolvedAt: null,
  },
  {
    claimId: toClaimId("CLM-2026-0881"),
    sessionId: toSessionId("sess-expired-002"),
    customerUserId: toUserId("usr-cust-001"),
    policyNumber: "POL-AUTO-2025-1102",
    incidentDate: "2026-10-14",
    filingDate: "2026-10-16",
    damageType: "collision",
    claimedAmount: 3200,
    netPayable: 0,
    fraudScore: 25,
    riskLevel: "LOW",
    agentRecommendation: "REJECTED",
    finalDecision: "REJECTED",
    wasOverridden: false,
    reviewerNotes: "Confirmed expired policy on incident date.",
    resolvedAt: "2026-10-17T11:20:00Z",
  },
  {
    claimId: toClaimId("CLM-2026-0872"),
    sessionId: toSessionId("sess-valid-001"),
    customerUserId: toUserId("usr-cust-002"),
    policyNumber: "POL-HOME-2026-4410",
    incidentDate: "2026-09-12",
    filingDate: "2026-09-13",
    damageType: "fire",
    claimedAmount: 11200,
    netPayable: 10200,
    fraudScore: 18,
    riskLevel: "LOW",
    agentRecommendation: "APPROVED",
    finalDecision: "APPROVED",
    wasOverridden: false,
    reviewerNotes: "Kitchen smoke damage verified by adjuster.",
    resolvedAt: "2026-09-15T15:45:00Z",
  },
  {
    claimId: toClaimId("CLM-2026-0860"),
    sessionId: toSessionId("sess-valid-001"),
    customerUserId: toUserId("usr-cust-001"),
    policyNumber: "POL-AUTO-2026-8841",
    incidentDate: "2026-08-05",
    filingDate: "2026-08-06",
    damageType: "theft",
    claimedAmount: 7600,
    netPayable: 7100,
    fraudScore: 44,
    riskLevel: "MEDIUM",
    agentRecommendation: "HUMAN_REVIEW",
    finalDecision: "APPROVED",
    wasOverridden: true,
    reviewerNotes: "Police report verified; approved despite late filing.",
    resolvedAt: "2026-08-08T09:10:00Z",
  },
];

const INITIAL_NOTIFICATIONS: NotificationItem[] = [
  {
    id: toNotificationId("notif-001"),
    recipientRole: "MANAGER",
    recipientUserId: null,
    sessionId: toSessionId("sess-mismatch-006"),
    type: "FRAUD_FLAG",
    severity: "critical",
    title: "High Fraud Risk Flagged (68/100)",
    message:
      "Claim for POL-HOME-2026-4410 triggered VISUAL_MISMATCH and LOW_OCR_CONFIDENCE.",
    isRead: false,
    createdAt: "2026-12-04T12:15:00Z",
  },
  {
    id: toNotificationId("notif-002"),
    recipientRole: "MANAGER",
    recipientUserId: null,
    sessionId: toSessionId("sess-valid-001"),
    type: "NEW_CLAIM",
    severity: "info",
    title: "New Claim Awaiting HITL Approval",
    message:
      "Marcus Sterling submitted a $4,850.00 collision claim. Agent recommends APPROVED.",
    isRead: false,
    createdAt: "2026-12-04T11:40:00Z",
  },
  {
    id: toNotificationId("notif-003"),
    recipientRole: "CUSTOMER",
    recipientUserId: toUserId("usr-cust-001"),
    sessionId: toSessionId("sess-expired-002"),
    type: "DECISION_SENT",
    severity: "warning",
    title: "Claim Decision: Rejected",
    message:
      "Your claim for POL-AUTO-2025-1102 was rejected because the policy was expired on the incident date.",
    isRead: false,
    createdAt: "2026-10-17T11:20:00Z",
  },
];

class MockDatabase {
  private sessions = new Map<string, ClaimAnalysis>(
    Object.entries(INITIAL_SESSIONS),
  );
  private history: ClaimHistoryRecord[] = [...INITIAL_HISTORY];
  private notifications: NotificationItem[] = [...INITIAL_NOTIFICATIONS];
  private currentUser: UserProfile | null = null;

  login(email: string, password: string): AuthTokenPayload {
    const normalized = email.trim().toLowerCase();
    const match = MOCK_ACCOUNTS.find(
      (acc) => acc.email === normalized && acc.password === password,
    );
    if (!match) {
      throw new ApiError("Invalid email or password.", 401, "UNAUTHORIZED");
    }
    this.currentUser = match.user;
    const header = btoa(JSON.stringify({ alg: "HS256", typ: "JWT" }));
    const payload = btoa(
      JSON.stringify({
        sub: match.user.userId,
        role: match.user.role,
        exp: Math.floor(Date.now() / 1000) + 86400,
      }),
    );
    return {
      accessToken: `${header}.${payload}.mock-signature`,
      tokenType: "bearer",
      user: match.user,
    };
  }

  getMe(token: string | null): UserProfile {
    if (!token) {
      throw new ApiError("Missing authentication credentials.", 401, "UNAUTHORIZED");
    }
    if (this.currentUser) return this.currentUser;
    try {
      const parts = token.split(".");
      if (parts.length === 3) {
        const decoded = JSON.parse(atob(parts[1])) as { sub?: string };
        const found = MOCK_ACCOUNTS.find((a) => a.user.userId === decoded.sub);
        if (found) {
          this.currentUser = found.user;
          return found.user;
        }
      }
    } catch {
      // Fall through to 401.
    }
    throw new ApiError("Invalid authentication token.", 401, "UNAUTHORIZED");
  }

  analyzeClaim(
    files: File[],
    formNotes: string,
    user: UserProfile,
  ): ClaimAnalysis {
    const idSuffix = Math.random().toString(36).slice(2, 8);
    const sessionId = toSessionId(`sess-live-${idSuffix}`);
    const fileName = files[0]?.name ?? "uploaded_claim.pdf";
    const lowerName = fileName.toLowerCase();
    const isBlurryOrMismatch =
      lowerName.includes("blur") || lowerName.includes("mismatch");
    const isExcluded = lowerName.includes("exclu");

    const claimedAmount = isBlurryOrMismatch ? 14200 : isExcluded ? 6400 : 3950;
    const deductible = 500;
    const netPayable = isExcluded ? 0 : Math.max(0, claimedAmount - deductible);
    const fraudScore = isBlurryOrMismatch ? 71 : isExcluded ? 38 : 14;
    const riskLevel =
      fraudScore >= 60 ? "HIGH" : fraudScore >= 30 ? "MEDIUM" : "LOW";
    const recommendation = isExcluded
      ? "REJECTED"
      : isBlurryOrMismatch
        ? "HUMAN_REVIEW"
        : "APPROVED";

    const analysis: ClaimAnalysis = {
      sessionId,
      customerUserId: user.role === "CUSTOMER" ? user.userId : null,
      status: "AWAITING_HUMAN_APPROVAL",
      extractedClaim: {
        policyNumber: user.linkedPolicyNumber ?? "POL-AUTO-2026-8841",
        claimantName: user.fullName,
        incidentDate: "2026-12-02",
        filingDate: "2026-12-04",
        damageType: isExcluded ? "flood" : "collision",
        claimedAmount,
        lineItems: [
          { description: `Primary assessment (${fileName})`, amount: claimedAmount },
        ],
        visualAssessment: {
          damageDetected: true,
          severity: isBlurryOrMismatch ? "unclear" : "moderate",
          matchesClaimedType: !isBlurryOrMismatch,
          notes: formNotes
            ? `Adjuster note: ${formNotes}`
            : "Automated vision check completed.",
        },
        fieldProvenance: {
          policy_number: {
            sourceFile: fileName,
            pageNumber: 1,
            fieldConfidence: 0.96,
          },
          claimed_amount: {
            sourceFile: fileName,
            pageNumber: 1,
            fieldConfidence: isBlurryOrMismatch ? 0.71 : 0.95,
          },
        },
        extractionConfidence: isBlurryOrMismatch ? 0.71 : 0.95,
        extractionWarnings: isBlurryOrMismatch
          ? ["Low image clarity detected on uploaded evidence."]
          : [],
      },
      policyDetails: {
        found: true,
        policyNumber: user.linkedPolicyNumber ?? "POL-AUTO-2026-8841",
        holderName: user.fullName,
        policyType: "Comprehensive Auto",
        status: "ACTIVE",
        startDate: "2026-01-01",
        endDate: "2026-12-31",
        coverageLimit: 50000,
        deductible,
        waitingPeriodDays: 14,
        coveredDamages: ["collision", "theft", "fire"],
        exclusions: ["flood", "racing", "wear_and_tear"],
      },
      rulesResult: {
        passedAllRules: !isExcluded,
        payoutBreakdown: {
          claimedAmount,
          deductible,
          coverageLimit: 50000,
          netPayableEstimate: netPayable,
        },
        passedRules: [
          {
            code: "POLICY_ACTIVE",
            title: "Policy Active",
            message: "Policy is active on the reported incident date.",
            severity: "info",
          },
        ],
        failedRules: isExcluded
          ? [
              {
                code: "EXCLUDED_PERIL",
                title: "Excluded Damage Type",
                message: "Flood damage is excluded under this policy.",
                severity: "critical",
              },
            ]
          : [],
      },
      fraudResult: {
        fraudScore,
        riskLevel,
        triggeredFlags: isBlurryOrMismatch
          ? [
              {
                code: "VISUAL_MISMATCH",
                title: "Visual Evidence Mismatch",
                message: "Uploaded image does not match claimed damage.",
                severity: "critical",
                points: 40,
              },
            ]
          : [],
      },
      agentRecommendation: recommendation,
      reasoning: `Processed ${fileName}. ${
        isExcluded
          ? "Excluded peril detected; recommending rejection."
          : isBlurryOrMismatch
            ? "Visual mismatch flagged; recommending human review."
            : `All rules passed with net payable $${netPayable.toLocaleString()}.`
      }`,
      executionTrace: [
        {
          step: 1,
          node: "ingest_node",
          status: "completed",
          latencyMs: 790,
          summary: `Ingested ${fileName}.`,
        },
        {
          step: 2,
          node: "verify_policy_node",
          status: "completed",
          latencyMs: 95,
          summary: "Verified policy status and duplicate check.",
        },
        {
          step: 3,
          node: "adjudicate_node",
          status: "completed",
          latencyMs: 88,
          summary: `Fraud score ${fraudScore} (${riskLevel}).`,
        },
        {
          step: 4,
          node: "synthesize_node",
          status: "awaiting_approval",
          latencyMs: 360,
          summary: `Recommended ${recommendation}. Awaiting manager approval.`,
        },
      ],
    };

    this.sessions.set(sessionId, analysis);
    this.history.unshift({
      claimId: toClaimId(`CLM-2026-${Math.floor(1000 + Math.random() * 8999)}`),
      sessionId,
      customerUserId: analysis.customerUserId,
      policyNumber: analysis.extractedClaim.policyNumber ?? "POL-AUTO-2026-8841",
      incidentDate: analysis.extractedClaim.incidentDate ?? "2026-12-02",
      filingDate: analysis.extractedClaim.filingDate,
      damageType: analysis.extractedClaim.damageType ?? "collision",
      claimedAmount,
      netPayable,
      fraudScore,
      riskLevel,
      agentRecommendation: recommendation,
      finalDecision: "PENDING",
      wasOverridden: false,
      reviewerNotes: null,
      resolvedAt: null,
    });

    this.notifications.unshift({
      id: toNotificationId(`notif-${Date.now()}`),
      recipientRole: "MANAGER",
      recipientUserId: null,
      sessionId,
      type: fraudScore >= 60 ? "FRAUD_FLAG" : "NEW_CLAIM",
      severity: fraudScore >= 60 ? "critical" : "info",
      title:
        fraudScore >= 60
          ? `High Fraud Risk (${fraudScore}/100)`
          : "New Claim Submitted",
      message: `${user.fullName} submitted ${fileName} ($${claimedAmount.toLocaleString()}).`,
      isRead: false,
      createdAt: new Date().toISOString(),
    });

    return analysis;
  }

  getSession(sessionId: string, user: UserProfile): ClaimAnalysis {
    const session = this.sessions.get(sessionId);
    if (!session) {
      throw new ApiError(
        `Claim session '${sessionId}' not found.`,
        404,
        "NOT_FOUND",
      );
    }
    if (
      user.role === "CUSTOMER" &&
      session.customerUserId !== user.userId
    ) {
      throw new ApiError(
        "Customers can only view their own claim sessions.",
        403,
        "FORBIDDEN",
      );
    }
    return session;
  }

  getMyClaims(user: UserProfile): ClaimHistoryRecord[] {
    return this.history.filter((c) => c.customerUserId === user.userId);
  }

  getHistory(limit = 20): ClaimHistoryRecord[] {
    return this.history.slice(0, limit);
  }

  getMetrics(): DashboardMetrics {
    const totalClaims = this.history.length;
    const approvedClaims = this.history.filter(
      (c) => c.finalDecision === "APPROVED",
    ).length;
    const rejectedClaims = this.history.filter(
      (c) => c.finalDecision === "REJECTED",
    ).length;
    const pendingClaims = this.history.filter(
      (c) => c.finalDecision === "PENDING",
    ).length;
    const totalClaimedAmount = this.history.reduce(
      (acc, c) => acc + c.claimedAmount,
      0,
    );
    const totalNetPayable = this.history.reduce(
      (acc, c) => acc + (c.netPayable ?? 0),
      0,
    );

    const claimsByRiskLevel: Record<string, number> = {};
    const claimsByDecision: Record<string, number> = {};

    for (const item of this.history) {
      const risk = item.riskLevel ?? "UNKNOWN";
      claimsByRiskLevel[risk] = (claimsByRiskLevel[risk] ?? 0) + 1;
      claimsByDecision[item.finalDecision] =
        (claimsByDecision[item.finalDecision] ?? 0) + 1;
    }

    return {
      totalClaims,
      approvedClaims,
      rejectedClaims,
      pendingClaims,
      totalClaimedAmount,
      totalNetPayable,
      claimsByRiskLevel,
      claimsByDecision,
    };
  }

  reEvaluate(
    sessionId: string,
    fieldOverrides: Record<string, unknown>,
    adjusterFeedback: string,
  ): ClaimAnalysis {
    const existing = this.sessions.get(sessionId);
    if (!existing) {
      throw new ApiError(`Claim session '${sessionId}' not found.`, 404, "NOT_FOUND");
    }

    const updatedClaim = { ...existing.extractedClaim };
    if (typeof fieldOverrides.claimed_amount === "number") {
      updatedClaim.claimedAmount = fieldOverrides.claimed_amount;
    }
    if (typeof fieldOverrides.damage_type === "string") {
      updatedClaim.damageType = fieldOverrides.damage_type;
    }
    if (typeof fieldOverrides.policy_number === "string") {
      updatedClaim.policyNumber = fieldOverrides.policy_number;
    }

    const claimedAmount = updatedClaim.claimedAmount ?? 0;
    const deductible = existing.policyDetails?.deductible ?? 500;
    const coverageLimit = existing.policyDetails?.coverageLimit ?? 50000;
    const netPayableEstimate = Math.max(
      0,
      Math.min(claimedAmount - deductible, coverageLimit),
    );

    const updated: ClaimAnalysis = {
      ...existing,
      extractedClaim: updatedClaim,
      rulesResult: existing.rulesResult
        ? {
            ...existing.rulesResult,
            payoutBreakdown: {
              claimedAmount,
              deductible,
              coverageLimit,
              netPayableEstimate,
            },
          }
        : null,
      reasoning: adjusterFeedback
        ? `Re-evaluated with adjuster feedback: "${adjusterFeedback}". Updated net payable estimate to $${netPayableEstimate.toLocaleString()}.`
        : existing.reasoning,
      executionTrace: [
        ...existing.executionTrace,
        {
          step: existing.executionTrace.length + 1,
          node: "re_evaluate_node",
          status: "awaiting_approval",
          latencyMs: 310,
          summary: `Re-evaluated with ${Object.keys(fieldOverrides).length} override(s).`,
        },
      ],
    };

    this.sessions.set(sessionId, updated);
    return updated;
  }

  finalize(
    sessionId: string,
    humanDecision: HumanDecision,
    reviewerNotes: string,
  ): ClaimAnalysis {
    const existing = this.sessions.get(sessionId);
    if (!existing) {
      throw new ApiError(`Claim session '${sessionId}' not found.`, 404, "NOT_FOUND");
    }
    if (existing.status === "COMPLETED") {
      throw new ApiError("Claim session is already finalized.", 409, "CONFLICT");
    }

    const updated: ClaimAnalysis = {
      ...existing,
      status: "COMPLETED",
      reasoning: reviewerNotes
        ? `${existing.reasoning}\n\nFinal Manager Decision (${humanDecision}): ${reviewerNotes}`
        : existing.reasoning,
      executionTrace: [
        ...existing.executionTrace,
        {
          step: existing.executionTrace.length + 1,
          node: "finalize_node",
          status: "completed",
          latencyMs: 95,
          summary: `Finalized as ${humanDecision}. Customer notification dispatched.`,
        },
      ],
    };
    this.sessions.set(sessionId, updated);

    this.history = this.history.map((row) =>
      row.sessionId === sessionId
        ? {
            ...row,
            finalDecision: humanDecision,
            wasOverridden: row.agentRecommendation !== humanDecision,
            reviewerNotes: reviewerNotes || null,
            netPayable:
              humanDecision === "APPROVED"
                ? (existing.rulesResult?.payoutBreakdown?.netPayableEstimate ??
                  row.netPayable)
                : 0,
            resolvedAt: new Date().toISOString(),
          }
        : row,
    );

    if (existing.customerUserId) {
      this.notifications.unshift({
        id: toNotificationId(`notif-${Date.now()}`),
        recipientRole: "CUSTOMER",
        recipientUserId: existing.customerUserId,
        sessionId: existing.sessionId,
        type: "DECISION_SENT",
        severity: humanDecision === "APPROVED" ? "info" : "warning",
        title: `Claim ${humanDecision === "APPROVED" ? "Approved" : "Rejected"}`,
        message: reviewerNotes || `Your claim has been ${humanDecision.toLowerCase()}.`,
        isRead: false,
        createdAt: new Date().toISOString(),
      });
    }

    return updated;
  }

  getNotifications(user: UserProfile, unreadOnly = false): NotificationItem[] {
    return this.notifications.filter((item) => {
      if (item.recipientRole !== user.role) return false;
      if (
        user.role === "CUSTOMER" &&
        item.recipientUserId !== user.userId
      ) {
        return false;
      }
      if (unreadOnly && item.isRead) return false;
      return true;
    });
  }

  markNotificationRead(id: string): void {
    this.notifications = this.notifications.map((item) =>
      item.id === id ? { ...item, isRead: true } : item,
    );
  }
}

export const mockDb = new MockDatabase();

