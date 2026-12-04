"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  ArrowRight,
  FilePlus2,
  LayoutDashboard,
  ShieldCheck,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/modules/auth";
import { ApiError, USE_MOCKS } from "@/shared/api-client";
import { AnimatedBackground } from "@/shared/components/AnimatedBackground";
import { ThemeToggle } from "@/shared/components/ThemeToggle";
import { APP_ROUTES } from "@/shared/constants/routes";
import { MOCK_ACCOUNTS } from "@/shared/mocks/claimpilot-mock-db";

export default function HomePage(): React.ReactElement {
  const { user, isAuthenticated, login } = useAuth();
  const router = useRouter();
  const [busyRole, setBusyRole] = React.useState<"CUSTOMER" | "MANAGER" | null>(
    null,
  );
  const [error, setError] = React.useState<string | null>(null);

  const handleDemoLogin = async (role: "CUSTOMER" | "MANAGER"): Promise<void> => {
    if (!USE_MOCKS) {
      router.push(APP_ROUTES.LOGIN);
      return;
    }

    const account = MOCK_ACCOUNTS.find((acc) => acc.user.role === role);
    if (!account) {
      router.push(APP_ROUTES.LOGIN);
      return;
    }

    setError(null);
    setBusyRole(role);
    try {
      await login({ email: account.email, password: account.password });
      router.push(
        role === "MANAGER"
          ? APP_ROUTES.MANAGER_PORTAL
          : APP_ROUTES.CUSTOMER_PORTAL,
      );
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to sign in with demo credentials.",
      );
    } finally {
      setBusyRole(null);
    }
  };

  return (
    <div className="relative isolate flex min-h-screen flex-col justify-between overflow-hidden bg-background text-foreground">
      <AnimatedBackground />
      <header className="relative z-10 border-b border-border/70 bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-4 sm:px-8">
          <Link
            href={APP_ROUTES.HOME}
            className="flex items-center gap-2.5 rounded-md transition-opacity hover:opacity-85 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <span className="text-base font-semibold tracking-tight">
                ClaimPilot
              </span>
              <Badge
                variant="outline"
                className="ml-2 font-mono text-[10px] uppercase"
              >
                {USE_MOCKS ? "Mock Mode" : "Live API"}
              </Badge>
            </div>
          </Link>

          <div className="flex items-center gap-2.5">
            <ThemeToggle />
            {isAuthenticated && user ? (
              <Link
                href={
                  user.role === "MANAGER"
                    ? APP_ROUTES.MANAGER_PORTAL
                    : APP_ROUTES.CUSTOMER_PORTAL
                }
              >
                <Button size="sm" className="gap-1.5">
                  <span>
                    {user.role === "MANAGER"
                      ? "Open Manager Portal"
                      : "Open Customer Portal"}
                  </span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </Link>
            ) : (
              <Link href={APP_ROUTES.LOGIN}>
                <Button variant="outline" size="sm">
                  Sign in
                </Button>
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="relative z-10 mx-auto w-full max-w-6xl space-y-10 px-4 py-12 sm:px-8">
        {/* Hero / Product Introduction */}
        <section className="grid items-center gap-8 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-primary/25 bg-primary/10 px-3 py-1 text-xs font-medium text-primary">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              <span>ClaimPilot · Insurance Claims Intelligence Platform</span>
            </div>
            <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl">
              Multimodal claim intake meets human-led adjudication.
            </h1>
            <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
              ClaimPilot orchestrates document extraction, deterministic policy
              rule verification, fraud anomaly scoring, and real-time LangGraph
              SSE observability—pausing at a Human-in-the-Loop (HITL) gate for
              senior adjuster approval.
            </p>

            {isAuthenticated && user && (
              <div className="flex flex-wrap items-center gap-3 rounded-lg border border-primary/30 bg-primary/5 p-3.5">
                <span className="text-xs font-medium text-foreground">
                  Signed in as <strong>{user.fullName}</strong> ({user.role})
                </span>
                <Link
                  href={
                    user.role === "MANAGER"
                      ? APP_ROUTES.MANAGER_PORTAL
                      : APP_ROUTES.CUSTOMER_PORTAL
                  }
                >
                  <Button size="sm" className="gap-1.5">
                    <span>
                      Go to{" "}
                      {user.role === "MANAGER"
                        ? "Manager Portal"
                        : "Customer Portal"}
                    </span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </div>
            )}
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:col-span-5">
            <Card className="border-border/80 bg-card/80">
              <CardHeader className="pb-2">
                <Activity className="h-4 w-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-sm">Live SSE Pipeline</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Real-time visibility across ingestion, policy check, fraud
                scoring, and synthesis.
              </CardContent>
            </Card>
            <Card className="border-border/80 bg-card/80">
              <CardHeader className="pb-2">
                <ShieldCheck
                  className="h-4 w-4 text-emerald-500"
                  aria-hidden="true"
                />
                <CardTitle className="text-sm">Strict RBAC</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Isolated Customer and Manager portals backed by JWT role guards.
              </CardContent>
            </Card>
            <Card className="border-border/80 bg-card/80">
              <CardHeader className="pb-2">
                <UserCheck
                  className="h-4 w-4 text-amber-500"
                  aria-hidden="true"
                />
                <CardTitle className="text-sm">HITL Overrides</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Adjusters can override extracted fields, re-evaluate, and
                finalize payouts.
              </CardContent>
            </Card>
            <Card className="border-border/80 bg-card/80">
              <CardHeader className="pb-2">
                <FilePlus2
                  className="h-4 w-4 text-sky-500"
                  aria-hidden="true"
                />
                <CardTitle className="text-sm">Mock & Live API</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Toggle between offline mock scenarios and the FastAPI backend.
              </CardContent>
            </Card>
          </div>
        </section>

        {error && (
          <div
            role="alert"
            className="rounded-md border border-destructive/30 bg-destructive/10 px-4 py-2.5 text-xs text-destructive"
          >
            {error}
          </div>
        )}

        {/* Role-Specific Demo Login & Portal Entry Cards */}
        <section className="grid gap-6 md:grid-cols-2">
          <Card className="border-border/80 bg-card shadow-sm">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-lg">
                  <FilePlus2
                    className="h-5 w-5 text-primary"
                    aria-hidden="true"
                  />
                  Customer Portal
                </CardTitle>
                <Badge variant="outline" className="font-mono text-[10px]">
                  ROLE: CUSTOMER
                </Badge>
              </div>
              <CardDescription className="text-xs">
                Submit new claim evidence, track adjudication progress, and
                receive final payout notifications.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap items-center gap-3">
              <Button
                type="button"
                disabled={busyRole !== null}
                onClick={() => void handleDemoLogin("CUSTOMER")}
                className="gap-1.5"
              >
                <span>
                  {busyRole === "CUSTOMER"
                    ? "Signing in..."
                    : "Customer Demo Login"}
                </span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
              <Link href={APP_ROUTES.CUSTOMER_PORTAL}>
                <Button type="button" variant="outline">
                  Go to /customer
                </Button>
              </Link>
              <Link href={APP_ROUTES.CUSTOMER_NEW_CLAIM}>
                <Button type="button" variant="ghost">
                  New Claim
                </Button>
              </Link>
            </CardContent>
          </Card>

          <Card className="border-primary/30 bg-card shadow-sm">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-lg">
                  <LayoutDashboard
                    className="h-5 w-5 text-primary"
                    aria-hidden="true"
                  />
                  Manager Portal
                </CardTitle>
                <Badge variant="outline" className="font-mono text-[10px]">
                  ROLE: MANAGER
                </Badge>
              </div>
              <CardDescription className="text-xs">
                Monitor claims KPIs, inspect live SSE execution traces, override
                extracted fields, and finalize HITL decisions.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap items-center gap-3">
              <Button
                type="button"
                disabled={busyRole !== null}
                onClick={() => void handleDemoLogin("MANAGER")}
                className="gap-1.5"
              >
                <span>
                  {busyRole === "MANAGER"
                    ? "Signing in..."
                    : "Manager Demo Login"}
                </span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
              <Link href={APP_ROUTES.MANAGER_PORTAL}>
                <Button type="button" variant="outline">
                  Go to /manager
                </Button>
              </Link>
            </CardContent>
          </Card>
        </section>
      </main>

      <footer className="relative z-10 border-t border-border/60 py-4">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between px-4 text-xs text-muted-foreground sm:px-8">
          <span>ClaimPilot · Pod-5 Insurance Claims Intelligence</span>
          <span className="font-mono">Next.js 16 · FastAPI · LangGraph</span>
        </div>
      </footer>
    </div>
  );
}
