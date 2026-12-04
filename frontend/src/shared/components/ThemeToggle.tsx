"use client";

import * as React from "react";
import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";
import { ANALYTICS_EVENTS } from "@/shared/constants/analytics";
import { track } from "@/shared/services/analytics";

const emptySubscribe = (): (() => void) => () => {};

export function ThemeToggle(): React.ReactElement {
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = React.useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );

  const isDark = mounted ? resolvedTheme === "dark" : true;

  const handleToggle = React.useCallback(() => {
    const nextTheme = isDark ? "light" : "dark";
    setTheme(nextTheme);
    track(ANALYTICS_EVENTS.THEME_CHANGED, { theme: nextTheme });
  }, [isDark, setTheme]);

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      onClick={handleToggle}
      aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
      title={isDark ? "Switch to light theme" : "Switch to dark theme"}
      className="h-8 w-8 rounded-md border border-border/60 bg-background/60 hover:bg-accent"
    >
      {isDark ? (
        <Sun className="h-4 w-4 text-amber-400" aria-hidden="true" />
      ) : (
        <Moon className="h-4 w-4 text-slate-700" aria-hidden="true" />
      )}
    </Button>
  );
}
