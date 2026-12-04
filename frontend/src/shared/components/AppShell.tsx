"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  FilePlus2,
  FileText,
  History,
  House,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
} from "lucide-react";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { useAuth } from "@/modules/auth";
import { NotificationBell } from "@/modules/notifications";
import { USE_MOCKS } from "@/shared/api-client";
import { APP_ROUTES } from "@/shared/constants/routes";
import { ThemeToggle } from "./ThemeToggle";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: Array<"CUSTOMER" | "MANAGER">;
}

const NAV_ITEMS: NavItem[] = [
  {
    label: "Home",
    href: APP_ROUTES.HOME,
    icon: House,
    roles: ["CUSTOMER", "MANAGER"],
  },
  {
    label: "Manager Portal",
    href: APP_ROUTES.MANAGER_PORTAL,
    icon: LayoutDashboard,
    roles: ["MANAGER"],
  },
  {
    label: "Claim History",
    href: APP_ROUTES.CLAIM_HISTORY,
    icon: History,
    roles: ["MANAGER"],
  },
  {
    label: "Customer Portal",
    href: APP_ROUTES.CUSTOMER_PORTAL,
    icon: FileText,
    roles: ["CUSTOMER"],
  },
  {
    label: "Submit Claim",
    href: APP_ROUTES.CUSTOMER_NEW_CLAIM,
    icon: FilePlus2,
    roles: ["CUSTOMER"],
  },
  {
    label: "Submit Claim",
    href: APP_ROUTES.CLAIM_SUBMIT,
    icon: FilePlus2,
    roles: ["MANAGER"],
  },
];

function getInitials(name: string): string {
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function AppShell({
  children,
}: {
  children: React.ReactNode;
}): React.ReactElement {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = React.useState(false);

  const visibleNav = React.useMemo(
    () =>
      NAV_ITEMS.filter((item) =>
        user ? item.roles.includes(user.role) : false,
      ),
    [user],
  );

  const handleLogout = (): void => {
    logout();
    router.replace(APP_ROUTES.LOGIN);
  };

  const renderNavLinks = (onNavigate?: () => void): React.ReactNode => (
    <nav aria-label="Primary navigation" className="space-y-1">
      {visibleNav.map((item) => {
        const Icon = item.icon;
        const active =
          pathname === item.href ||
          (item.href !== "/" && pathname.startsWith(`${item.href}/`));
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            className={`flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
              active
                ? "bg-sidebar-accent text-sidebar-accent-foreground shadow-xs"
                : "text-sidebar-foreground/75 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground"
            }`}
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-sidebar-border bg-sidebar lg:flex">
        <div className="flex h-14 items-center border-b border-sidebar-border px-4">
          <Link
            href={APP_ROUTES.HOME}
            className="flex items-center gap-2.5 rounded-md transition-opacity hover:opacity-85 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="flex flex-col">
              <span className="text-sm font-semibold tracking-tight">
                ClaimPilot
              </span>
              <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                {USE_MOCKS ? "Mock Sandbox" : "Live FastAPI"}
              </span>
            </div>
          </Link>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-4">
          {renderNavLinks()}
        </div>

        {user && (
          <div className="border-t border-sidebar-border p-3">
            <div className="flex items-center gap-2.5 rounded-md bg-background/60 p-2">
              <Avatar className="h-8 w-8">
                <AvatarFallback className="bg-primary/15 text-xs font-semibold text-primary">
                  {getInitials(user.fullName)}
                </AvatarFallback>
              </Avatar>
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-semibold text-foreground">
                  {user.fullName}
                </p>
                <Badge
                  variant="outline"
                  className="mt-0.5 h-4 px-1.5 font-mono text-[9px] uppercase"
                >
                  {user.role}
                </Badge>
              </div>
            </div>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={handleLogout}
              className="mt-2 w-full justify-start gap-2 text-xs text-muted-foreground hover:text-destructive"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Sign out</span>
            </Button>
          </div>
        )}
      </aside>

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-background/85 px-4 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-2.5">
            <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
              <SheetTrigger
                render={
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label="Open navigation menu"
                    className="h-8 w-8 lg:hidden"
                  />
                }
              >
                <Menu className="h-4 w-4" aria-hidden="true" />
              </SheetTrigger>
              <SheetContent side="left" className="w-64 p-0">
                <SheetHeader className="border-b border-border px-4 py-3 text-left">
                  <SheetTitle>
                    <Link
                      href={APP_ROUTES.HOME}
                      onClick={() => setMobileOpen(false)}
                      className="inline-flex items-center gap-2 text-sm transition-opacity hover:opacity-85"
                    >
                      <ShieldCheck className="h-4 w-4 text-primary" aria-hidden="true" />
                      <span>ClaimPilot</span>
                    </Link>
                  </SheetTitle>
                </SheetHeader>
                <div className="p-3">{renderNavLinks(() => setMobileOpen(false))}</div>
                {user && (
                  <div className="border-t border-border p-3">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={handleLogout}
                      className="w-full justify-start gap-2 text-xs text-muted-foreground hover:text-destructive"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      Sign out
                    </Button>
                  </div>
                )}
              </SheetContent>
            </Sheet>

            <span className="text-xs font-medium text-muted-foreground">
              {user?.linkedPolicyNumber
                ? `Policy: ${user.linkedPolicyNumber}`
                : "Claims Adjudication Workstation"}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <NotificationBell />
            <ThemeToggle />
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}

