import * as React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

type StatusVariant =
  | "APPROVED"
  | "REJECTED"
  | "HUMAN_REVIEW"
  | "PROCESSING"
  | "AWAITING_HUMAN_APPROVAL"
  | "COMPLETED"
  | "LOW"
  | "MEDIUM"
  | "HIGH"
  | "CRITICAL"
  | "ACTIVE"
  | "EXPIRED"
  | "CANCELLED"
  | string;

const VARIANT_STYLES: Record<
  string,
  { className: string; icon: React.ComponentType<{ className?: string }>; label: string }
> = {
  APPROVED: {
    className:
      "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
    icon: CheckCircle2,
    label: "Approved",
  },
  COMPLETED: {
    className:
      "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
    icon: CheckCircle2,
    label: "Completed",
  },
  ACTIVE: {
    className:
      "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
    icon: CheckCircle2,
    label: "Active",
  },
  LOW: {
    className:
      "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
    icon: CheckCircle2,
    label: "Low Risk",
  },
  REJECTED: {
    className:
      "border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400",
    icon: XCircle,
    label: "Rejected",
  },
  EXPIRED: {
    className:
      "border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400",
    icon: XCircle,
    label: "Expired",
  },
  CANCELLED: {
    className:
      "border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400",
    icon: XCircle,
    label: "Cancelled",
  },
  HIGH: {
    className:
      "border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400",
    icon: ShieldAlert,
    label: "High Risk",
  },
  CRITICAL: {
    className:
      "border-rose-500/40 bg-rose-500/15 text-rose-600 dark:text-rose-400",
    icon: ShieldAlert,
    label: "Critical",
  },
  HUMAN_REVIEW: {
    className:
      "border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-400",
    icon: AlertTriangle,
    label: "Human Review",
  },
  AWAITING_HUMAN_APPROVAL: {
    className:
      "border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-400",
    icon: Clock,
    label: "Awaiting Approval",
  },
  MEDIUM: {
    className:
      "border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-400",
    icon: AlertTriangle,
    label: "Medium Risk",
  },
  PROCESSING: {
    className:
      "border-sky-500/30 bg-sky-500/10 text-sky-600 dark:text-sky-400",
    icon: Clock,
    label: "Processing",
  },
};

interface StatusBadgeProps {
  status: StatusVariant;
  className?: string;
}

export function StatusBadge({
  status,
  className,
}: StatusBadgeProps): React.ReactElement {
  const normalized = status.toUpperCase();
  const config = VARIANT_STYLES[normalized] ?? {
    className: "border-border bg-muted text-muted-foreground",
    icon: Clock,
    label: status.replaceAll("_", " "),
  };
  const Icon = config.icon;

  return (
    <Badge
      variant="outline"
      className={cn(
        "inline-flex items-center gap-1.5 font-medium tracking-tight",
        config.className,
        className,
      )}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{config.label}</span>
    </Badge>
  );
}

