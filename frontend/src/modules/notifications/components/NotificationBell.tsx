"use client";

import * as React from "react";
import Link from "next/link";
import { Bell, Check, ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { useAuth } from "@/modules/auth";
import { APP_ROUTES } from "@/shared/constants/routes";
import { formatDateTime } from "@/shared/utils/format";
import { useNotifications } from "../hooks/useNotifications";

const SEVERITY_DOT: Record<string, string> = {
  info: "bg-sky-500",
  warning: "bg-amber-500",
  critical: "bg-rose-500",
};

export function NotificationBell(): React.ReactElement {
  const { user } = useAuth();
  const { items, unreadCount, markAsRead, refresh } = useNotifications();
  const [open, setOpen] = React.useState(false);

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        render={
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label={`Notifications (${unreadCount} unread)`}
            className="relative h-8 w-8 rounded-md border border-border/60 bg-background/60 hover:bg-accent"
          />
        }
      >
        <Bell className="h-4 w-4" aria-hidden="true" />
        {unreadCount > 0 && (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 font-mono text-[10px] font-semibold text-white">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </SheetTrigger>

      <SheetContent side="right" className="w-full sm:max-w-md">
        <SheetHeader className="border-b border-border pb-3">
          <div className="flex items-center justify-between pr-6">
            <SheetTitle className="text-base">Notifications</SheetTitle>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={refresh}
              className="h-7 text-xs"
            >
              Refresh
            </Button>
          </div>
          <SheetDescription className="text-xs">
            Role-scoped claim alerts, fraud flags, and adjudication updates.
          </SheetDescription>
        </SheetHeader>

        <div className="mt-4 space-y-2.5 overflow-y-auto pr-1">
          {items.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border p-8 text-center text-xs text-muted-foreground">
              No notifications yet.
            </div>
          ) : (
            items.map((item) => (
              <div
                key={item.id}
                className={`rounded-lg border p-3 transition-colors ${
                  item.isRead
                    ? "border-border/60 bg-card/40 opacity-75"
                    : "border-primary/30 bg-card shadow-xs"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={`h-2 w-2 rounded-full ${
                        SEVERITY_DOT[item.severity] ?? "bg-sky-500"
                      }`}
                    />
                    <span className="text-xs font-semibold text-foreground">
                      {item.title}
                    </span>
                  </div>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {item.type}
                  </Badge>
                </div>

                <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                  {item.message}
                </p>

                <div className="mt-2.5 flex items-center justify-between text-[11px] text-muted-foreground">
                  <span className="font-mono">
                    {formatDateTime(item.createdAt)}
                  </span>
                  <div className="flex items-center gap-2">
                    {!item.isRead && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => void markAsRead(item.id)}
                        className="h-6 gap-1 px-2 text-[11px]"
                      >
                        <Check className="h-3 w-3" aria-hidden="true" />
                        Mark read
                      </Button>
                    )}
                    {item.sessionId && (
                      <Link
                        href={
                          user?.role === "MANAGER"
                            ? APP_ROUTES.MANAGER_CLAIM_DETAIL(item.sessionId)
                            : APP_ROUTES.CLAIM_DETAIL(item.sessionId)
                        }
                        onClick={() => setOpen(false)}
                        className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                      >
                        <span>Inspect</span>
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </Link>
                    )}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}

