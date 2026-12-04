import * as React from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";

type BrandLogoSize = "sm" | "md" | "lg" | "xl";

const SIZE_MAP: Record<
  BrandLogoSize,
  { px: number; textClass: string; gapClass: string }
> = {
  sm: { px: 28, textClass: "text-sm", gapClass: "gap-2" },
  md: { px: 36, textClass: "text-base", gapClass: "gap-2.5" },
  lg: { px: 48, textClass: "text-xl", gapClass: "gap-3" },
  xl: { px: 64, textClass: "text-2xl", gapClass: "gap-3.5" },
};

interface BrandLogoProps {
  size?: BrandLogoSize;
  showWordmark?: boolean;
  subtitle?: React.ReactNode;
  href?: string;
  onClick?: () => void;
  className?: string;
  alt?: string;
}

export function BrandLogo({
  size = "md",
  showWordmark = true,
  subtitle,
  href,
  onClick,
  className,
  alt = "ClaimPilot logo",
}: BrandLogoProps): React.ReactElement {
  const { px, textClass, gapClass } = SIZE_MAP[size];

  const content = (
    <span className={cn("inline-flex items-center", gapClass, className)}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src="/claimpilot-logo.svg"
        alt={alt}
        width={px}
        height={px}
        className="shrink-0 select-none drop-shadow-xs dark:drop-shadow-[0_0_10px_rgba(56,189,248,0.28)]"
      />
      {showWordmark && (
        <span className="flex flex-col">
          <span
            className={cn(
              "font-semibold tracking-tight text-foreground",
              textClass,
            )}
          >
            ClaimPilot
          </span>
          {subtitle}
        </span>
      )}
    </span>
  );

  if (href) {
    return (
      <Link
        href={href}
        onClick={onClick}
        className="inline-flex items-center rounded-md transition-opacity hover:opacity-85 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {content}
      </Link>
    );
  }

  return content;
}

