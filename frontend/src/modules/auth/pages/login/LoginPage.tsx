"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowRight,
  Eye,
  EyeOff,
  House,
  Lock,
  Mail,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, USE_MOCKS } from "@/shared/api-client";
import { ThemeToggle } from "@/shared/components/ThemeToggle";
import { APP_ROUTES, sanitizeRedirectPath } from "@/shared/constants/routes";
import { MOCK_ACCOUNTS } from "@/shared/mocks/claimpilot-mock-db";
import { useAuth } from "../../stores/auth.context";

export function LoginPage(): React.ReactElement {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { login, user, isAuthenticated } = useAuth();

  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [showPassword, setShowPassword] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  React.useEffect(() => {
    if (isAuthenticated && user) {
      const fallback =
        user.role === "MANAGER"
          ? APP_ROUTES.MANAGER_PORTAL
          : APP_ROUTES.CUSTOMER_PORTAL;
      const target = sanitizeRedirectPath(searchParams.get("next"), fallback);
      router.replace(target);
    }
  }, [isAuthenticated, user, router, searchParams]);

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const signedInUser = await login({ email, password });
      const fallback =
        signedInUser.role === "MANAGER"
          ? APP_ROUTES.MANAGER_PORTAL
          : APP_ROUTES.CUSTOMER_PORTAL;
      const target = sanitizeRedirectPath(searchParams.get("next"), fallback);
      router.replace(target);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to sign in. Please verify your credentials.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemoAccount = (demoEmail: string, demoPassword: string): void => {
    setEmail(demoEmail);
    setPassword(demoPassword);
    setError(null);
  };

  return (
    <div className="relative flex min-h-screen flex-col justify-between bg-background px-4 py-6 sm:px-8">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <Link
            href={APP_ROUTES.HOME}
            className="flex items-center gap-2.5 rounded-md transition-opacity hover:opacity-85 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <span className="text-base font-semibold tracking-tight text-foreground">
                ClaimPilot
              </span>
              <span className="ml-2 rounded border border-border bg-muted px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                {USE_MOCKS ? "Mock Mode" : "Live API"}
              </span>
            </div>
          </Link>

          <Link
            href={APP_ROUTES.HOME}
            className="inline-flex items-center gap-1.5 rounded-md border border-border/60 bg-background/60 px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <House className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Home</span>
          </Link>
        </div>
        <ThemeToggle />
      </header>

      <main className="mx-auto my-8 grid w-full max-w-5xl items-center gap-10 lg:grid-cols-12">
        <section className="space-y-5 lg:col-span-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-primary/25 bg-primary/10 px-3 py-1 text-xs font-medium text-primary">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Autonomous Extraction · Human-Led Adjudication</span>
          </div>
          <h1 className="text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            Precision insurance claims intelligence.
          </h1>
          <p className="max-w-lg text-sm leading-relaxed text-muted-foreground">
            ClaimPilot combines multimodal document ingestion, deterministic
            policy rule verification, real-time fraud scoring, and a
            human-in-the-loop adjuster workbench.
          </p>
          <div className="grid grid-cols-3 gap-3 pt-2">
            <div className="rounded-lg border border-border bg-card/60 p-3">
              <p className="font-mono text-lg font-semibold text-foreground tabular-nums">
                4-Node
              </p>
              <p className="text-xs text-muted-foreground">LangGraph Pipeline</p>
            </div>
            <div className="rounded-lg border border-border bg-card/60 p-3">
              <p className="font-mono text-lg font-semibold text-foreground tabular-nums">
                SSE Live
              </p>
              <p className="text-xs text-muted-foreground">Execution Trace</p>
            </div>
            <div className="rounded-lg border border-border bg-card/60 p-3">
              <p className="font-mono text-lg font-semibold text-foreground tabular-nums">
                RBAC
              </p>
              <p className="text-xs text-muted-foreground">Customer & Manager</p>
            </div>
          </div>
        </section>

        <section className="lg:col-span-6">
          <Card className="border-border/80 bg-card/90 shadow-lg backdrop-blur-sm">
            <CardHeader>
              <CardTitle className="text-xl">Sign in to ClaimPilot</CardTitle>
              <CardDescription>
                Authenticate with your policyholder or claims manager account.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <form onSubmit={handleSubmit} className="space-y-4">
                <div className="space-y-1.5">
                  <Label htmlFor="email">Email address</Label>
                  <div className="relative">
                    <Mail
                      className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <Input
                      id="email"
                      type="email"
                      autoComplete="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@claimpilot.ai"
                      className="pl-9"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="password">Password</Label>
                  <div className="relative">
                    <Lock
                      className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <Input
                      id="password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="current-password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="pl-9 pr-16"
                    />
                    <div className="absolute right-1.5 top-1/2 flex -translate-y-1/2 items-center gap-0.5">
                      {password.length > 0 && (
                        <button
                          type="button"
                          onClick={() => setPassword("")}
                          aria-label="Clear password"
                          title="Clear password"
                          className="rounded p-1 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          <X className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => setShowPassword((prev) => !prev)}
                        aria-label={
                          showPassword ? "Hide password" : "Show password"
                        }
                        aria-pressed={showPassword}
                        title={showPassword ? "Hide password" : "Show password"}
                        className="rounded p-1 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        {showPassword ? (
                          <EyeOff className="h-4 w-4" aria-hidden="true" />
                        ) : (
                          <Eye className="h-4 w-4" aria-hidden="true" />
                        )}
                      </button>
                    </div>
                  </div>
                </div>

                {error && (
                  <div
                    role="alert"
                    className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
                  >
                    {error}
                  </div>
                )}

                <Button
                  type="submit"
                  className="w-full gap-2"
                  disabled={submitting}
                >
                  <span>{submitting ? "Signing in..." : "Sign in"}</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </form>

              {USE_MOCKS && (
                <div className="space-y-2.5 border-t border-border pt-4">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-medium text-muted-foreground">
                      Quick Demo Accounts (Mock Mode)
                    </p>
                    <span className="text-[11px] text-muted-foreground">
                      Click a card to populate
                    </span>
                  </div>
                  <div className="grid gap-2.5 sm:grid-cols-2">
                    {MOCK_ACCOUNTS.slice(0, 2).map((acc) => {
                      const isSelected = email === acc.email;
                      return (
                        <button
                          key={acc.user.userId}
                          type="button"
                          onClick={() =>
                            fillDemoAccount(acc.email, acc.password)
                          }
                          aria-pressed={isSelected}
                          className={`flex cursor-pointer flex-col items-start rounded-md border px-3 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                            isSelected
                              ? "border-primary bg-primary/10"
                              : "border-border bg-muted/40 hover:border-primary/40 hover:bg-accent"
                          }`}
                        >
                          <div className="flex w-full items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-foreground">
                              {acc.user.role === "MANAGER"
                                ? "Claims Manager"
                                : "Policyholder"}
                            </span>
                            {isSelected && (
                              <span className="font-mono text-[10px] font-medium text-primary">
                                Selected
                              </span>
                            )}
                          </div>
                          <span className="mt-0.5 font-mono text-[11px] text-foreground/85">
                            {acc.email}
                          </span>
                          <span className="mt-1 text-[10px] text-muted-foreground">
                            Demo credentials:{" "}
                            <code className="font-mono text-foreground/80">
                              {acc.password}
                            </code>
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </section>
      </main>

      <footer className="mx-auto flex w-full max-w-5xl items-center justify-between border-t border-border/60 pt-4 text-xs text-muted-foreground">
        <span>ClaimPilot Adjudication Platform</span>
        <span className="font-mono">JWT RBAC · SSE Observability</span>
      </footer>
    </div>
  );
}

