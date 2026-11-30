export type TripStatus = "scheduled" | "in_progress" | "completed" | "cancelled";
export type StopStatus = "pending" | "arrived" | "departed";
export type AlertSeverity = "warning" | "urgent";
export type AlertStatus = "open" | "acknowledged" | "resolved";
export type AlertType = "stop_mismatch" | "safety" | "operational" | "passenger" | "other";
export type AlertSource = "agent" | "conductor" | "ops" | "system";
export type ExceptionType =
  | "passenger_did_not_get_off"
  | "stop_changed"
  | "safety_medical"
  | "other";

export interface ConductorException {
  id: string;
  stop_id: string;
  stop_name: string;
  exception_type: ExceptionType;
  note: string | null;
  created_by: string;
  created_at: string;
}

export interface ConductorAlert {
  id: string;
  type: AlertType;
  severity: AlertSeverity;
  status: AlertStatus;
  source: AlertSource;
  message: string;
  trip_id: string;
  stop_id: string | null;
  stop_name: string | null;
  passenger_id: string | null;
  passenger_name: string | null;
  seat: string | null;
  still_onboard: boolean | null;
  created_at: string;
  acknowledged_at: string | null;
  acknowledged_by: string | null;
}

export interface ConductorStop {
  id: string;
  sequence: number;
  name: string;
  scheduled_arrival_at: string;
  actual_arrival_at: string | null;
  status: StopStatus;
  passengers_destined: number;
  calls_queued: number;
  calls_completed: number;
  calls_failed: number;
  exceptions: ConductorException[];
  is_next: boolean;
}

export interface ManifestSummary {
  total: number;
}

export interface ConductorTripListItem {
  id: string;
  route: string;
  service: string;
  bus_number: string;
  conductor: string;
  service_date: string;
  status: TripStatus;
  scheduled_start_at: string;
}

export interface ConductorTripView {
  id: string;
  route: string;
  service: string;
  bus_number: string;
  conductor: string;
  service_date: string;
  status: TripStatus;
  calls_paused: boolean;
  next_stop_id: string | null;
  stops: ConductorStop[];
  alerts: ConductorAlert[];
  exceptions: ConductorException[];
  manifest: ManifestSummary;
  server_time: string;
}

export interface ArrivalResult {
  trip_id: string;
  stop_id: string;
  stop_name: string;
  already_arrived: boolean;
  calls_paused: boolean;
  jobs_created: number;
  jobs_queued: number;
  message: string;
  trip: ConductorTripView;
}

export interface UndoArrivalResult {
  trip_id: string;
  stop_id: string;
  stop_name: string;
  jobs_cancelled: number;
  jobs_kept: number;
  message: string;
  trip: ConductorTripView;
}

export interface TranscriptionResult {
  text: string;
  language: string | null;
  confidence: number | null;
  provider: string;
}

export interface ExceptionResult {
  exception: ConductorException;
  alert: ConductorAlert | null;
}
