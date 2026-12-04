import type { NotificationId, SessionId, UserId } from "@/shared/types/id";
import type { UserRole } from "@/modules/auth";

export type NotificationType = "NEW_CLAIM" | "FRAUD_FLAG" | "DECISION_SENT";
export type NotificationSeverity = "info" | "warning" | "critical";

export interface NotificationItem {
  id: NotificationId;
  recipientRole: UserRole;
  recipientUserId: UserId | null;
  sessionId: SessionId;
  type: NotificationType;
  severity: NotificationSeverity;
  title: string;
  message: string;
  isRead: boolean;
  createdAt: string | null;
}

