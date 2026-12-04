"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { APP_ROUTES } from "@/shared/constants/routes";
import { useAuth } from "../stores/auth.context";
import type { UserRole } from "../types/auth.types";

interface RoleGuardProps {
  allowedRoles?: UserRole[];
  children: React.ReactNode;
}

export function RoleGuard({
  allowedRoles,
  children,
}: RoleGuardProps): React.ReactElement | null {
  const { user, isLoading, isAuthenticated } = useAuth();
  const router = useRouter();

  React.useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      const currentPath =
        typeof window !== "undefined"
          ? window.location.pathname
          : APP_ROUTES.HOME;
      const nextParam = encodeURIComponent(currentPath || APP_ROUTES.HOME);
      router.replace(`${APP_ROUTES.LOGIN}?next=${nextParam}`);
    }
  }, [isLoading, isAuthenticated, router]);

  if (isLoading) {
    return (
      <div className="space-y-4 p-6">
        <Skeleton className="h-8 w-56" />
        <div className="grid gap-4 md:grid-cols-3">
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
        </div>
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return null;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const fallbackRoute =
      user.role === "MANAGER"
        ? APP_ROUTES.MANAGER_PORTAL
        : APP_ROUTES.CUSTOMER_PORTAL;

    return (
      <div className="flex min-h-[60vh] items-center justify-center p-6">
        <div className="max-w-md rounded-xl border border-border bg-card p-6 text-center shadow-sm">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-rose-500/10 text-rose-500">
            <ShieldAlert className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold text-foreground">
            Access Restricted
          </h2>
          <p className="mt-1.5 text-sm text-muted-foreground">
            Your account role ({user.role}) does not have permission to view this
            workspace.
          </p>
          <Button
            type="button"
            className="mt-5"
            onClick={() => router.replace(fallbackRoute)}
          >
            Go to Your Workspace
          </Button>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}

