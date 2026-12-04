"use client";

import * as React from "react";
import { useAuth } from "@/modules/auth";
import { notificationsService } from "../services/notifications.service";
import type { NotificationItem } from "../types/notifications.types";

interface UseNotificationsResult {
  items: NotificationItem[];
  unreadCount: number;
  isLoading: boolean;
  error: string | null;
  refresh: () => void;
  markAsRead: (id: string) => Promise<void>;
}

export function useNotifications(): UseNotificationsResult {
  const { user, isAuthenticated } = useAuth();
  const [items, setItems] = React.useState<NotificationItem[]>([]);
  const [isLoading, setIsLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [reloadTick, setReloadTick] = React.useState(0);

  const refresh = React.useCallback(() => {
    setReloadTick((t) => t + 1);
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();

    async function loadNotifications(): Promise<void> {
      if (!isAuthenticated || !user) {
        setItems([]);
        return;
      }
      setIsLoading(true);
      setError(null);
      try {
        const data = await notificationsService.list(
          user,
          false,
          controller.signal,
        );
        if (!controller.signal.aborted) {
          setItems(data);
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(
          err instanceof Error ? err.message : "Failed to load notifications.",
        );
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    }

    void loadNotifications();
    return () => controller.abort();
  }, [user, isAuthenticated, reloadTick]);

  const markAsRead = React.useCallback(async (id: string) => {
    setItems((prev) =>
      prev.map((item) => (item.id === id ? { ...item, isRead: true } : item)),
    );
    try {
      await notificationsService.markRead(id);
    } catch {
      refresh();
    }
  }, [refresh]);

  const unreadCount = React.useMemo(
    () => items.filter((item) => !item.isRead).length,
    [items],
  );

  return {
    items,
    unreadCount,
    isLoading,
    error,
    refresh,
    markAsRead,
  };
}

