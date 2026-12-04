import type { UserProfile } from "@/modules/auth";
import { apiClient, USE_MOCKS } from "@/shared/api-client";
import { ANALYTICS_EVENTS } from "@/shared/constants/analytics";
import { mockDb } from "@/shared/mocks/claimpilot-mock-db";
import { track } from "@/shared/services/analytics";
import {
  parseClaimAnalysis,
  parseClaimHistoryList,
} from "../types/claims.schema";
import type {
  ClaimAnalysis,
  ClaimHistoryRecord,
  FinalizeClaimPayload,
  ReEvaluatePayload,
} from "../types/claims.types";

export const claimsService = {
  async analyzeClaim(
    files: File[],
    formNotes: string,
    user: UserProfile,
    signal?: AbortSignal,
  ): Promise<ClaimAnalysis> {
    if (USE_MOCKS) {
      const result = mockDb.analyzeClaim(files, formNotes, user);
      track(ANALYTICS_EVENTS.CLAIM_SUBMITTED, {
        session_id: result.sessionId,
        file_count: files.length,
      });
      return result;
    }

    const formData = new FormData();
    for (const file of files) {
      formData.append("files", file);
    }
    formData.append("form_notes", formNotes);

    const raw = await apiClient.post<unknown>("/api/claims/analyze", formData, {
      signal,
      replaySafe: false,
      timeoutMs: 60_000,
    });
    const parsed = parseClaimAnalysis(raw);
    track(ANALYTICS_EVENTS.CLAIM_SUBMITTED, {
      session_id: parsed.sessionId,
      file_count: files.length,
    });
    return parsed;
  },

  async getSession(
    sessionId: string,
    user: UserProfile,
    signal?: AbortSignal,
  ): Promise<ClaimAnalysis> {
    if (USE_MOCKS) {
      return mockDb.getSession(sessionId, user);
    }
    const raw = await apiClient.get<unknown>(
      `/api/claims/${encodeURIComponent(sessionId)}`,
      { signal },
    );
    return parseClaimAnalysis(raw);
  },

  async getMyClaims(
    user: UserProfile,
    signal?: AbortSignal,
  ): Promise<ClaimHistoryRecord[]> {
    if (USE_MOCKS) {
      return mockDb.getMyClaims(user);
    }
    const raw = await apiClient.get<unknown>("/api/claims/my-claims", {
      signal,
    });
    return parseClaimHistoryList(raw);
  },

  async getHistory(
    limit = 50,
    signal?: AbortSignal,
  ): Promise<ClaimHistoryRecord[]> {
    if (USE_MOCKS) {
      return mockDb.getHistory(limit);
    }
    const raw = await apiClient.get<unknown>(
      `/api/claims/history?limit=${limit}`,
      { signal },
    );
    return parseClaimHistoryList(raw);
  },

  async reEvaluate(
    sessionId: string,
    payload: ReEvaluatePayload,
    signal?: AbortSignal,
  ): Promise<ClaimAnalysis> {
    if (USE_MOCKS) {
      const result = mockDb.reEvaluate(
        sessionId,
        payload.fieldOverrides,
        payload.adjusterFeedback,
      );
      track(ANALYTICS_EVENTS.CLAIM_RE_EVALUATED, { session_id: sessionId });
      return result;
    }

    const raw = await apiClient.post<unknown>(
      `/api/claims/${encodeURIComponent(sessionId)}/re-evaluate`,
      {
        field_overrides: payload.fieldOverrides,
        adjuster_feedback: payload.adjusterFeedback,
      },
      { signal, replaySafe: false },
    );
    const parsed = parseClaimAnalysis(raw);
    track(ANALYTICS_EVENTS.CLAIM_RE_EVALUATED, { session_id: sessionId });
    return parsed;
  },

  async finalize(
    sessionId: string,
    payload: FinalizeClaimPayload,
    signal?: AbortSignal,
  ): Promise<ClaimAnalysis> {
    if (USE_MOCKS) {
      const result = mockDb.finalize(
        sessionId,
        payload.humanDecision,
        payload.reviewerNotes,
      );
      track(ANALYTICS_EVENTS.CLAIM_FINALIZED, {
        session_id: sessionId,
        decision: payload.humanDecision,
      });
      return result;
    }

    const raw = await apiClient.post<unknown>(
      `/api/claims/${encodeURIComponent(sessionId)}/finalize`,
      {
        human_decision: payload.humanDecision,
        reviewer_notes: payload.reviewerNotes,
      },
      { signal, replaySafe: false },
    );
    const parsed = parseClaimAnalysis(raw);
    track(ANALYTICS_EVENTS.CLAIM_FINALIZED, {
      session_id: sessionId,
      decision: payload.humanDecision,
    });
    return parsed;
  },
};

