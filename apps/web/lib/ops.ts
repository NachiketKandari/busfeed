import type { Language } from "@/lib/types";

export type IssueCategory =
  | "safety"
  | "punctuality"
  | "cleanliness"
  | "staff"
  | "stop_boarding"
  | "bus_condition"
  | "other";

export type IssueSeverity = "low" | "medium" | "high" | "critical";
export type IssueStatus = "open" | "in_review" | "resolved";
export type AlertType =
  | "stop_mismatch"
  | "safety"
  | "operational"
  | "passenger"
  | "other";
export type AlertSeverity = "warning" | "urgent";
export type AlertStatus = "open" | "acknowledged" | "resolved";
export type TripStatus = "scheduled" | "in_progress" | "completed" | "cancelled";
export type StopStatus = "pending" | "arrived" | "departed";
export type CallStatus =
  | "queued"
  | "ringing"
  | "in_progress"
  | "completed"
  | "no_answer"
  | "failed"
  | "declined";
export type CallJobStatus =
  | "scheduled"
  | "queued"
  | "dialing"
  | "completed"
  | "no_answer"
  | "failed"
  | "cancelled";

export interface OpsTripRef {
  id: string;
  route: string;
  service: string;
  bus_number: string;
  conductor: string;
  service_date: string;
  status: TripStatus;
  next_stop_name: string | null;
}

export interface OpsStopRef {
  id: string;
  sequence: number;
  name: string;
  status: StopStatus;
}

export interface OpsPerson {
  id: string;
  name: string;
  phone_masked: string;
  seat: string | null;
  language: Language;
}

export interface OpsTurn {
  sequence: number;
  speaker: string;
  text: string;
  language: Language;
  at_ms: number;
}

export interface OpsToolEvent {
  id: string;
  tool: string;
  source: string;
  latency_ms: number | null;
  error: string | null;
  created_at: string;
}

export interface OpsIssueBrief {
  id: string;
  category: IssueCategory;
  severity: IssueSeverity;
  status: IssueStatus;
  description: string;
  owner_name: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface OpsAlert {
  id: string;
  type: AlertType;
  severity: AlertSeverity;
  status: AlertStatus;
  source: string;
  message: string;
  trip_id: string;
  trip_route: string;
  stop_id: string | null;
  stop_name: string | null;
  passenger_id: string | null;
  passenger_name: string | null;
  seat: string | null;
  still_onboard: boolean | null;
  reported_stop_name: string | null;
  created_at: string;
  acknowledged_at: string | null;
  acknowledged_by: string | null;
  resolved_at: string | null;
}

export interface OpsFeedbackSummary {
  call_id: string;
  trip_id: string;
  trip_route: string;
  trip_service: string;
  passenger_id: string;
  passenger_name: string;
  passenger_phone_masked: string;
  seat: string;
  language: Language;
  stop_id: string;
  stop_name: string;
  overall_rating: number | null;
  feedback_note: string | null;
  stop_confirmed: boolean | null;
  reported_stop_name: string | null;
  reached_safely: boolean | null;
  callback_requested: boolean;
  source: string;
  issue_id: string | null;
  issue_category: IssueCategory | null;
  issue_severity: IssueSeverity | null;
  issue_status: IssueStatus | null;
  created_at: string;
  call_status: CallStatus;
  provider: string;
}

export interface OpsFeedbackDetail extends OpsFeedbackSummary {
  trip: OpsTripRef;
  stop: OpsStopRef;
  conductor: string;
  bus_number: string;
  duration_seconds: number;
  recording_url: string | null;
  transcript: OpsTurn[];
  issue: OpsIssueBrief | null;
  alerts: OpsAlert[];
  tool_events: OpsToolEvent[];
}

export interface OpsIssueListItem {
  id: string;
  trip_id: string;
  trip_route: string;
  stop_id: string;
  stop_name: string;
  passenger_id: string;
  passenger_name: string;
  seat: string;
  category: IssueCategory;
  severity: IssueSeverity;
  status: IssueStatus;
  description: string;
  owner_name: string | null;
  resolution_note: string | null;
  created_at: string;
  resolved_at: string | null;
  call_id: string | null;
}

export interface OpsIssueNote {
  id: string;
  author: string;
  kind: "comment" | "status_change" | "resolution";
  note: string;
  created_at: string;
}

export interface OpsIssueDetail extends OpsIssueListItem {
  trip: OpsTripRef;
  stop: OpsStopRef;
  passenger: OpsPerson;
  feedback: {
    overall_rating: number | null;
    feedback_note: string | null;
    stop_confirmed: boolean | null;
    reported_stop_name: string | null;
    reached_safely: boolean | null;
    safety_detail: string | null;
    callback_requested: boolean;
    source: string;
    created_at: string;
  } | null;
  transcript: OpsTurn[];
  alerts: OpsAlert[];
  notes: OpsIssueNote[];
  call_status: CallStatus | null;
  provider: string | null;
  duration_seconds: number | null;
  recording_url: string | null;
}

export interface OpsTripStop {
  id: string;
  sequence: number;
  name: string;
  scheduled_arrival_at: string;
  actual_arrival_at: string | null;
  departed_at: string | null;
  status: StopStatus;
  passengers_destined: number;
  calls_queued: number;
  calls_completed: number;
  calls_failed: number;
  issues_open: number;
  alerts_open: number;
}

export interface OpsManifestRow {
  manifest_passenger_id: string;
  passenger_id: string;
  name: string;
  seat: string;
  phone_masked: string;
  language: Language;
  destination_stop_id: string;
  destination_stop_name: string;
  call_job_id: string | null;
  call_status: CallJobStatus | null;
  can_call: boolean;
  call_block_reason: string | null;
}

export interface OpsCallAttempt {
  id: string;
  attempt_number: number;
  provider: string;
  status: CallStatus;
  started_at: string | null;
  ended_at: string | null;
  duration_seconds: number;
  summary: string | null;
  error_message: string | null;
  has_feedback: boolean;
}

export interface OpsCallJob {
  id: string;
  stop_id: string;
  stop_name: string;
  passenger_name: string;
  phone_masked: string;
  status: CallJobStatus;
  due_at: string;
  attempt_count: number;
  max_attempts: number;
  last_error: string | null;
  attempts: OpsCallAttempt[];
}

export interface OpsManifestCreateResult {
  row: OpsManifestRow;
  message: string;
}

export interface OpsCallNowResult {
  job: OpsCallJob;
  message: string;
}

export interface OpsTripListItem {
  id: string;
  route: string;
  service: string;
  bus_number: string;
  conductor: string;
  service_date: string;
  status: TripStatus;
  stops_total: number;
  stops_completed: number;
  next_stop_name: string | null;
  manifest_total: number;
  calls_completed: number;
  calls_queued: number;
  calls_failed: number;
  open_issues: number;
  open_alerts: number;
  urgent_alerts: number;
}

export interface OpsTripDetail extends OpsTripListItem {
  scheduled_start_at: string;
  actual_start_at: string | null;
  completed_at: string | null;
  stops: OpsTripStop[];
  manifest: OpsManifestRow[];
  calls: OpsCallJob[];
  issues: OpsIssueListItem[];
  alerts: OpsAlert[];
  exceptions: {
    id: string;
    stop_id: string;
    stop_name: string;
    exception_type: string;
    note: string | null;
    created_by: string;
    created_at: string;
  }[];
  calls_paused: boolean;
  server_time: string;
}

export interface OpsHomeStats {
  open_urgent_alerts: number;
  open_issues: number;
  calls_completed_today: number;
  feedback_today: number;
  avg_rating_today: number | null;
  trips_today: number;
}

export interface WorkerHealth {
  status: string;
  ready: boolean;
  last_seen_at: string | null;
  age_seconds: number | null;
  version: string | null;
}

export interface OpsCallBudget {
  configured_inr: number | null;
  wallet_usd: number | null;
  wallet_inr: number | null;
  usd_inr_rate: number;
  spent_inr: number;
  remaining_inr: number | null;
  talked_minutes: number;
  rate_per_minute_inr: number | null;
  remaining_minutes: number | null;
  calls_completed: number;
  avg_cost_per_call_inr: number | null;
  calls_left: number | null;
  per_call_cap_seconds: number;
}

export interface OpsHome {
  server_time: string;
  calls_paused: boolean;
  pause_reason: string | null;
  worker: WorkerHealth;
  urgent_alerts: OpsAlert[];
  attention_issues: OpsIssueListItem[];
  today_trips: OpsTripListItem[];
  recent_feedback: OpsFeedbackSummary[];
  stats: OpsHomeStats;
  budget: OpsCallBudget;
}

export interface CallControlStatus {
  calls_paused: boolean;
  reason: string | null;
  updated_at: string | null;
}

export interface HealthResponse {
  status: string;
  worker: WorkerHealth;
}

export const ISSUE_CATEGORY_LABELS: Record<string, string> = {
  safety: "Safety",
  punctuality: "Punctuality",
  cleanliness: "Cleanliness",
  staff: "Staff",
  stop_boarding: "Stop / boarding",
  bus_condition: "Bus condition",
  other: "Other",
};

export const ISSUE_SEVERITY_LABELS: Record<string, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export const ISSUE_STATUS_LABELS: Record<string, string> = {
  open: "Open",
  in_review: "In review",
  resolved: "Resolved",
};

export const ALERT_TYPE_LABELS: Record<string, string> = {
  stop_mismatch: "Stop mismatch",
  safety: "Safety",
  operational: "Operational",
  passenger: "Passenger",
  other: "Other",
};

export const ALERT_STATUS_LABELS: Record<string, string> = {
  open: "Open",
  acknowledged: "Acknowledged",
  resolved: "Resolved",
};

export const TRIP_STATUS_LABELS: Record<string, string> = {
  scheduled: "Scheduled",
  in_progress: "In progress",
  completed: "Completed",
  cancelled: "Cancelled",
};

export const CALL_STATUS_LABELS: Record<string, string> = {
  queued: "Queued",
  ringing: "Ringing",
  in_progress: "In progress",
  completed: "Completed",
  no_answer: "No answer",
  failed: "Failed",
  declined: "Declined",
};

export const JOB_STATUS_LABELS: Record<string, string> = {
  scheduled: "Scheduled",
  queued: "Queued",
  dialing: "Dialing",
  completed: "Completed",
  no_answer: "No answer",
  failed: "Failed",
  cancelled: "Cancelled",
};

export const LANGUAGE_LABELS: Record<string, string> = {
  en: "English",
  hi: "Hinglish",
  mr: "Marathi",
};

export const FEEDBACK_SOURCE_LABELS: Record<string, string> = {
  agent: "Voice agent",
  webhook: "Call webhook",
  fallback: "Transcript fallback",
  simulator: "Demo call",
};

export function severityTone(
  severity: string,
): "danger" | "warning" | "info" | "neutral" {
  if (severity === "critical") return "danger";
  if (severity === "high") return "warning";
  if (severity === "medium") return "info";
  return "neutral";
}

export function issueStatusTone(
  status: string,
): "success" | "info" | "warning" | "neutral" {
  if (status === "resolved") return "success";
  if (status === "in_review") return "info";
  if (status === "open") return "warning";
  return "neutral";
}

export function alertTypeTone(
  type: string,
): "danger" | "warning" | "info" | "neutral" {
  if (type === "stop_mismatch" || type === "safety") return "danger";
  if (type === "operational") return "warning";
  if (type === "passenger") return "info";
  return "neutral";
}

export function alertStatusTone(
  status: string,
): "danger" | "info" | "success" | "warning" | "neutral" {
  if (status === "open") return "danger";
  if (status === "acknowledged") return "info";
  if (status === "resolved") return "success";
  return "neutral";
}

export function tripStatusTone(
  status: string,
): "success" | "info" | "warning" | "danger" | "neutral" {
  if (status === "completed") return "success";
  if (status === "in_progress") return "info";
  if (status === "scheduled") return "warning";
  if (status === "cancelled") return "danger";
  return "neutral";
}

export function jobStatusTone(
  status: string,
): "success" | "info" | "warning" | "danger" | "neutral" {
  if (status === "completed") return "success";
  if (status === "queued" || status === "dialing") return "info";
  if (status === "scheduled" || status === "no_answer") return "warning";
  if (status === "failed") return "danger";
  return "neutral";
}

export function ratingTone(
  rating: number | null,
): "success" | "warning" | "danger" | "neutral" {
  if (rating === null) return "neutral";
  if (rating >= 4) return "success";
  if (rating === 3) return "warning";
  return "danger";
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function percent(value: number, total: number): number {
  if (total <= 0) return 0;
  return Math.max(0, Math.min(100, Math.round((value / total) * 100)));
}

export function issueAge(createdAt: string): string {
  const created = new Date(createdAt).getTime();
  if (Number.isNaN(created)) return "—";
  const minutes = Math.max(0, Math.round((Date.now() - created) / 60000));
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

export interface RouteStopSummary {
  id: string;
  sequence: number;
  name: string;
  offset_minutes: number;
}

export interface OpsTripStatusUpdateResult {
  trip: OpsTripDetail;
  message: string;
  jobs_cancelled: number;
}

export interface OpsStopUndoResult {
  trip_id: string;
  stop_id: string;
  stop_name: string;
  jobs_cancelled: number;
  jobs_kept: number;
  message: string;
}

export interface OpsAuditEvent {
  id: string;
  trip_id: string;
  action: string;
  actor: string;
  summary: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface RouteSummary {
  id: string;
  code: string;
  name: string;
  origin: string;
  destination: string;
  service_name: string;
  stops: RouteStopSummary[];
  trips_count: number;
}

export interface NewTripInput {
  route_id: string;
  service_date: string;
  departure: string;
  bus_number: string;
  conductor_name: string;
  conductor_phone?: string | null;
}