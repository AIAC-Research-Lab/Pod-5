import * as React from "react";
import { RoleGuard } from "@/modules/auth";
import { ClaimDetailPage } from "@/modules/claims";

export default async function ManagerClaimDetailRoute({
  params,
}: {
  params: Promise<{ sessionId: string }>;
}): Promise<React.ReactElement> {
  const { sessionId } = await params;
  return (
    <RoleGuard allowedRoles={["MANAGER"]}>
      <ClaimDetailPage sessionId={decodeURIComponent(sessionId)} />
    </RoleGuard>
  );
}

