import { Badge } from "@/components/Badge";
import {
  ALERT_STATUS_LABELS,
  ALERT_TYPE_LABELS,
  ISSUE_CATEGORY_LABELS,
  ISSUE_SEVERITY_LABELS,
  ISSUE_STATUS_LABELS,
  LANGUAGE_LABELS,
  TRIP_STATUS_LABELS,
  alertStatusTone,
  alertTypeTone,
  issueStatusTone,
  jobStatusTone,
  ratingTone,
  severityTone,
  tripStatusTone,
} from "@/lib/ops";
import type {
  AlertSeverity,
  AlertStatus,
  AlertType,
  CallJobStatus,
  IssueCategory,
  IssueSeverity,
  IssueStatus,
  TripStatus,
} from "@/lib/ops";

export function SeverityBadge({ severity }: { severity: IssueSeverity }) {
  return (
    <Badge tone={severityTone(severity)} dot>
      {ISSUE_SEVERITY_LABELS[severity] ?? severity}
    </Badge>
  );
}

export function IssueStatusBadge({ status }: { status: IssueStatus }) {
  return (
    <Badge tone={issueStatusTone(status)} dot>
      {ISSUE_STATUS_LABELS[status] ?? status}
    </Badge>
  );
}

export function CategoryBadge({ category }: { category: IssueCategory }) {
  return <Badge tone="neutral">{ISSUE_CATEGORY_LABELS[category] ?? category}</Badge>;
}

export function AlertTypeBadge({
  type,
  severity,
}: {
  type: AlertType;
  severity?: AlertSeverity;
}) {
  return (
    <Badge tone={alertTypeTone(type)} dot>
      {ALERT_TYPE_LABELS[type] ?? type}
      {severity === "urgent" ? " · urgent" : ""}
    </Badge>
  );
}

export function AlertStatusBadge({ status }: { status: AlertStatus }) {
  return (
    <Badge tone={alertStatusTone(status)}>
      {ALERT_STATUS_LABELS[status] ?? status}
    </Badge>
  );
}

export function TripStatusBadge({ status }: { status: TripStatus }) {
  return (
    <Badge tone={tripStatusTone(status)} dot>
      {TRIP_STATUS_LABELS[status] ?? status}
    </Badge>
  );
}

export function JobStatusBadge({ status }: { status: CallJobStatus }) {
  const labels: Record<string, string> = {
    scheduled: "Scheduled",
    queued: "Queued",
    dialing: "Dialing",
    completed: "Completed",
    no_answer: "No answer",
    failed: "Failed",
    cancelled: "Cancelled",
  };
  return (
    <Badge tone={jobStatusTone(status)} dot>
      {labels[status] ?? status}
    </Badge>
  );
}

export function RatingBadge({ rating }: { rating: number | null }) {
  return (
    <Badge tone={ratingTone(rating)}>
      {rating === null ? "No rating" : `${rating}/5`}
    </Badge>
  );
}

export function LanguageBadge({ language }: { language: string }) {
  return <Badge tone="neutral">{LANGUAGE_LABELS[language] ?? language}</Badge>;
}

export function LiveTesterBadge({ live }: { live: boolean }) {
  return live ? (
    <Badge tone="accent" dot>
      Live tester
    </Badge>
  ) : (
    <Badge tone="neutral">Synthetic</Badge>
  );
}
