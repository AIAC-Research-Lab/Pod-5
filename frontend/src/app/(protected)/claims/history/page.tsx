import * as React from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { RoleGuard } from "@/modules/auth";
import { ClaimHistoryPage } from "@/modules/claims";

export default function ClaimHistoryRoute(): React.ReactElement {
  return (
    <React.Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <RoleGuard allowedRoles={["MANAGER"]}>
        <ClaimHistoryPage />
      </RoleGuard>
    </React.Suspense>
  );
}
