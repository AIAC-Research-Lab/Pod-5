import type { UserProfile } from "@/modules/auth";
import { apiClient, USE_MOCKS } from "@/shared/api-client";
import { ANALYTICS_EVENTS } from "@/shared/constants/analytics";
import { mockDb } from "@/shared/mocks/claimpilot-mock-db";
import { track } from "@/shared/services/analytics";
import { parseNotificationList } from "../types/notifications.schema";
import type { NotificationItem } from "../types/notifications.types";

export const notificationsService = {
  async list(
    user: UserProfile,
    unreadOnly = false,
    signal?: AbortSignal,
  ): Promise<NotificationItem[]> {
    if (USE_MOCKS) {
      return mockDb.getNotifications(user, unreadOnly);
    }
    const query = unreadOnly ? "?unread_only=true" : "";
    const raw = await apiClient.get<unknown>(`/api/notifications${query}`, {
      signal,
    });
    return parseNotificationList(raw);
  },

  async markRead(id: string): Promise<void> {
    if (USE_MOCKS) {
      mockDb.markNotificationRead(id);
      track(ANALYTICS_EVENTS.NOTIFICATION_READ, { notification_id: id });
      return;
    }
    await apiClient.patch<unknown>(`/api/notifications/${id}/read`);
    track(ANALYTICS_EVENTS.NOTIFICATION_READ, { notification_id: id });
  },
};

