import * as React from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { RoleGuard } from "@/modules/auth";
import { MyClaimsPage } from "@/modules/claims";

export default function CustomerPortalRoute(): React.ReactElement {
  return (
    <React.Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <RoleGuard allowedRoles={["CUSTOMER"]}>
        <MyClaimsPage />
      </RoleGuard>
    </React.Suspense>
  );
}
