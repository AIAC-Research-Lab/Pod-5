import { ApiError } from "@/shared/api-client";
import { toNotificationId, toSessionId, toUserId } from "@/shared/types/id";
import type {
  NotificationItem,
  NotificationSeverity,
  NotificationType,
} from "./notifications.types";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asNotificationType(value: unknown): NotificationType {
  if (
    value === "NEW_CLAIM" ||
    value === "FRAUD_FLAG" ||
    value === "DECISION_SENT"
  ) {
    return value;
  }
  return "NEW_CLAIM";
}

function asSeverity(value: unknown): NotificationSeverity {
  if (value === "info" || value === "warning" || value === "critical") {
    return value;
  }
  return "info";
}

export function parseNotificationList(raw: unknown): NotificationItem[] {
  if (!Array.isArray(raw)) {
    throw new ApiError(
      "Expected array of NotificationResponse from API.",
      500,
      "CONTRACT_DRIFT",
    );
  }
  return raw.filter(isRecord).map((row) => ({
    id: toNotificationId(String(row.id ?? "")),
    recipientRole: row.recipient_role === "MANAGER" ? "MANAGER" : "CUSTOMER",
    recipientUserId:
      typeof row.recipient_user_id === "string"
        ? toUserId(row.recipient_user_id)
        : null,
    sessionId: toSessionId(String(row.session_id ?? "")),
    type: asNotificationType(row.type),
    severity: asSeverity(row.severity),
    title: String(row.title ?? "Notification"),
    message: String(row.message ?? ""),
    isRead: Boolean(row.is_read),
    createdAt: typeof row.created_at === "string" ? row.created_at : null,
  }));
}

