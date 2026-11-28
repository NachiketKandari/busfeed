import type { ReactNode } from "react";

import { Badge as ShadcnBadge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const TONE_CLASSES = {
  neutral: "border-border bg-secondary text-[var(--ink-soft)]",
  success: "border-[#cde5d4] bg-[var(--green-soft)] text-[#286b4e]",
  warning: "border-[#eed9b2] bg-[var(--warning-soft)] text-[#986119]",
  danger: "border-[#f0ccc3] bg-[var(--red-soft)] text-[#9c3d2a]",
  info: "border-[#cde0e2] bg-[#eaf3f3] text-[#3b6f77]",
  accent: "border-[#f0d1ae] bg-[var(--orange-pale)] text-[var(--orange-deep)]",
} as const;

export function Badge({
  children,
  tone = "neutral",
  dot = false,
  className = "",
}: {
  children: ReactNode;
  tone?: keyof typeof TONE_CLASSES;
  dot?: boolean;
  className?: string;
}) {
  return (
    <ShadcnBadge
      className={cn(
        "h-5 gap-1 rounded-[2px] border px-1.5 py-0.5 text-[10px] font-bold tracking-[0.06em] uppercase",
        TONE_CLASSES[tone],
        className,
      )}
    >
      {dot ? <span className="size-1 rounded-full bg-current" aria-hidden="true" /> : null}
      {children}
    </ShadcnBadge>
  );
}

export function StatusBadge({
  status,
  label,
  dot = false,
}: {
  status: string;
  label: string;
  dot?: boolean;
}) {
  const tone =
    status === "completed" || status === "active" || status === "resolved"
      ? "success"
      : status === "in_progress" || status === "queued" || status === "ringing" || status === "in_review"
        ? "info"
        : status === "no_answer" || status === "pending"
          ? "warning"
          : status === "failed" || status === "declined" || status === "opted_out"
            ? "danger"
            : "neutral";
  return (
    <Badge tone={tone} dot={dot}>
      {label}
    </Badge>
  );
}
