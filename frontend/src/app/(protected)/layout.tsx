import * as React from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { AppShell } from "@/shared/components/AppShell";

export default function ProtectedLayout({
  children,
}: {
  children: React.ReactNode;
}): React.ReactElement {
  return (
    <React.Suspense
      fallback={
        <div className="space-y-4 p-6">
          <Skeleton className="h-8 w-56" />
          <Skeleton className="h-64 w-full" />
        </div>
      }
    >
      <AppShell>{children}</AppShell>
    </React.Suspense>
  );
}
