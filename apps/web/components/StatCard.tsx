import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

const TONE_CLASSES = {
  default: "border-border bg-card",
  dark: "border-transparent bg-primary text-primary-foreground",
  accent: "border-[#efd4b5] bg-[var(--orange-pale)]",
} as const;

export function StatCard({
  label,
  value,
  hint,
  icon,
  tone = "default",
  children,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: ReactNode;
  tone?: keyof typeof TONE_CLASSES;
  children?: ReactNode;
}) {
  const dark = tone === "dark";

  return (
    <Card
      className={cn(
        "relative gap-0 overflow-hidden rounded-[4px] p-4 shadow-none ring-0",
        TONE_CLASSES[tone],
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <span
          className={cn(
            "text-[10px] font-bold tracking-[0.06em] uppercase",
            dark ? "text-white/65" : "text-muted-foreground",
          )}
        >
          {label}
        </span>
        {icon ? (
          <span
            className={cn(
              "grid size-7 shrink-0 place-items-center",
              dark ? "text-[#f0c08f]" : "text-[var(--orange-deep)]",
            )}
          >
            {icon}
          </span>
        ) : null}
      </div>
      <div
        className={cn(
          "mt-2 font-sans text-[24px] font-semibold leading-none tracking-[-0.02em] tabular-nums",
          dark ? "text-primary-foreground" : "text-foreground",
        )}
      >
        {value}
      </div>
      {hint ? (
        <div
          className={cn(
            "mt-1 text-[10.5px] leading-snug",
            dark ? "text-white/65" : "text-muted-foreground",
          )}
        >
          {hint}
        </div>
      ) : null}
      {children}
    </Card>
  );
}
