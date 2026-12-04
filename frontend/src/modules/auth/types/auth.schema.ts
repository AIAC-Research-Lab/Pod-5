import { ApiError } from "@/shared/api-client";
import { toUserId } from "@/shared/types/id";
import type { AuthTokenPayload, UserProfile, UserRole } from "./auth.types";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asRole(value: unknown): UserRole {
  if (value === "CUSTOMER" || value === "MANAGER") return value;
  throw new ApiError("Invalid user role in API response.", 500, "CONTRACT_DRIFT");
}

function requireString(obj: Record<string, unknown>, key: string): string {
  const val = obj[key];
  if (typeof val !== "string" || val.length === 0) {
    throw new ApiError(
      `Missing or invalid string field '${key}' in API response.`,
      500,
      "CONTRACT_DRIFT",
    );
  }
  return val;
}

export function parseUserProfile(raw: unknown): UserProfile {
  if (!isRecord(raw)) {
    throw new ApiError("Expected user object from API.", 500, "CONTRACT_DRIFT");
  }
  return {
    userId: toUserId(requireString(raw, "user_id")),
    email: requireString(raw, "email"),
    fullName: requireString(raw, "full_name"),
    role: asRole(raw.role),
    linkedPolicyNumber:
      typeof raw.linked_policy_number === "string"
        ? raw.linked_policy_number
        : null,
    createdAt: typeof raw.created_at === "string" ? raw.created_at : null,
  };
}

export function parseAuthTokenPayload(raw: unknown): AuthTokenPayload {
  if (!isRecord(raw)) {
    throw new ApiError("Expected token response object.", 500, "CONTRACT_DRIFT");
  }
  return {
    accessToken: requireString(raw, "access_token"),
    tokenType:
      typeof raw.token_type === "string" ? raw.token_type : "bearer",
    user: parseUserProfile(raw.user),
  };
}

