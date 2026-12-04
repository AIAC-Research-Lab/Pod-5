import * as React from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { RoleGuard } from "@/modules/auth";
import { ClaimDetailPage } from "@/modules/claims";

export default async function ClaimDetailRoute({
  params,
}: {
  params: Promise<{ sessionId: string }>;
}): Promise<React.ReactElement> {
  const { sessionId } = await params;
  return (
    <React.Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <RoleGuard>
        <ClaimDetailPage sessionId={decodeURIComponent(sessionId)} />
      </RoleGuard>
    </React.Suspense>
  );
}
