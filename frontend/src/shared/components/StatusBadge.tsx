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
      "border-[#22C55E]/30 bg-[#22C55E]/10 text-[#16A34A] dark:text-[#22C55E]",
    icon: CheckCircle2,
    label: "Approved",
  },
  COMPLETED: {
    className:
      "border-[#22C55E]/30 bg-[#22C55E]/10 text-[#16A34A] dark:text-[#22C55E]",
    icon: CheckCircle2,
    label: "Completed",
  },
  ACTIVE: {
    className:
      "border-[#22C55E]/30 bg-[#22C55E]/10 text-[#16A34A] dark:text-[#22C55E]",
    icon: CheckCircle2,
    label: "Active",
  },
  LOW: {
    className:
      "border-[#22C55E]/30 bg-[#22C55E]/10 text-[#16A34A] dark:text-[#22C55E]",
    icon: CheckCircle2,
    label: "Low Risk",
  },
  REJECTED: {
    className:
      "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#DC2626] dark:text-[#EF4444]",
    icon: XCircle,
    label: "Rejected",
  },
  EXPIRED: {
    className:
      "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#DC2626] dark:text-[#EF4444]",
    icon: XCircle,
    label: "Expired",
  },
  CANCELLED: {
    className:
      "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#DC2626] dark:text-[#EF4444]",
    icon: XCircle,
    label: "Cancelled",
  },
  HIGH: {
    className:
      "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#DC2626] dark:text-[#EF4444]",
    icon: ShieldAlert,
    label: "High Risk",
  },
  CRITICAL: {
    className:
      "border-[#EF4444]/40 bg-[#EF4444]/15 text-[#DC2626] dark:text-[#EF4444]",
    icon: ShieldAlert,
    label: "Critical",
  },
  HUMAN_REVIEW: {
    className:
      "border-[#F59E0B]/30 bg-[#F59E0B]/10 text-[#D97706] dark:text-[#F59E0B]",
    icon: AlertTriangle,
    label: "Human Review",
  },
  AWAITING_HUMAN_APPROVAL: {
    className:
      "border-[#F59E0B]/30 bg-[#F59E0B]/10 text-[#D97706] dark:text-[#F59E0B]",
    icon: Clock,
    label: "Awaiting Approval",
  },
  MEDIUM: {
    className:
      "border-[#F59E0B]/30 bg-[#F59E0B]/10 text-[#D97706] dark:text-[#F59E0B]",
    icon: AlertTriangle,
    label: "Medium Risk",
  },
  PROCESSING: {
    className:
      "border-[#00B7FF]/30 bg-[#00B7FF]/10 text-[#006BFF] dark:text-[#00B7FF]",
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

