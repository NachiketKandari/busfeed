import type { ReactNode } from "react";

export function Badge({
  children,
  tone = "neutral",
  dot = false,
  className = "",
}: {
  children: ReactNode;
  tone?: "neutral" | "success" | "warning" | "danger" | "info" | "accent";
  dot?: boolean;
  className?: string;
}) {
  return (
    <span className={`badge badge-${tone} ${className}`.trim()}>
      {dot && <span className="badge-dot" />}
      {children}
    </span>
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
