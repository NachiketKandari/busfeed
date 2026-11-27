export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  return `${new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value))} IST`;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

export function formatShortDate(value: string | null | undefined): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

export function formatTime(value: string | null | undefined): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

export function formatClock(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, "0")}`;
}

export function formatTranscriptTime(ms: number): string {
  return formatClock(Math.floor(ms / 1000));
}

export function formatPercent(value: number, digits = 0): string {
  return `${value.toFixed(digits)}%`;
}

export function formatCurrency(value: number, currency: string): string {
  if (!value) return "—";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: currency || "INR",
    maximumFractionDigits: 2,
  }).format(value);
}

export function greetingForNow(): string {
  const hour = Number(
    new Intl.DateTimeFormat("en-IN", {
      hour: "numeric",
      hour12: false,
      timeZone: "Asia/Kolkata",
    }).format(new Date()),
  );
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

export function todayLabel(): string {
  return new Intl.DateTimeFormat("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone: "Asia/Kolkata",
  }).format(new Date());
}

export function statusTone(status: string): "success" | "warning" | "danger" | "neutral" | "info" {
  switch (status) {
    case "completed":
    case "active":
    case "resolved":
      return "success";
    case "in_progress":
    case "ringing":
    case "queued":
    case "in_review":
      return "info";
    case "no_answer":
    case "pending":
      return "warning";
    case "failed":
    case "declined":
    case "opted_out":
      return "danger";
    default:
      return "neutral";
  }
}

export function ratingTone(rating: number | null): "good" | "mixed" | "bad" | "none" {
  if (rating === null) return "none";
  if (rating >= 4) return "good";
  if (rating === 3) return "mixed";
  return "bad";
}

export function sentimentTone(sentiment: string | null): string {
  if (sentiment === "positive") return "Positive";
  if (sentiment === "negative") return "Negative";
  if (sentiment === "neutral") return "Neutral";
  return "No sentiment";
}

export function languageName(code: string): string {
  return { en: "English", hi: "Hindi", mr: "Marathi" }[code] ?? code;
}

export function shortRoute(route: string): string {
  return route.replace("→", "→");
}
