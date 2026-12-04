import * as React from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { RoleGuard } from "@/modules/auth";
import { ManagerDashboardPage } from "@/modules/dashboard";

export default function ManagerPortalRoute(): React.ReactElement {
  return (
    <React.Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <RoleGuard allowedRoles={["MANAGER"]}>
        <ManagerDashboardPage />
      </RoleGuard>
    </React.Suspense>
  );
}
