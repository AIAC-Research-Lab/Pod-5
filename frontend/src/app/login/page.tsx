import * as React from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { LoginPage } from "@/modules/auth";

export default function LoginRoute(): React.ReactElement {
  return (
    <React.Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center p-6">
          <Skeleton className="h-96 w-full max-w-md" />
        </div>
      }
    >
      <LoginPage />
    </React.Suspense>
  );
}

