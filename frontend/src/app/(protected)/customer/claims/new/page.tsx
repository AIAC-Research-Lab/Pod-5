import * as React from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { RoleGuard } from "@/modules/auth";
import { ClaimSubmitPage } from "@/modules/claims";

export default function CustomerNewClaimRoute(): React.ReactElement {
  return (
    <React.Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <RoleGuard allowedRoles={["CUSTOMER"]}>
        <ClaimSubmitPage />
      </RoleGuard>
    </React.Suspense>
  );
}
