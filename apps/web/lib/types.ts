export type Language = "en" | "hi" | "mr";

export interface PassengerMini {
  id: string;
  name: string;
  initials: string;
  phone_masked: string;
  preferred_language: Language;
  preferred_language_label: string;
  consent_status: "granted" | "pending" | "opted_out";
  consent_label: string;
}

export interface JourneyRef {
  id: string;
  route: string;
  service_name: string;
  completed_at: string;
  delay_minutes: number;
}

export interface Feedback {
  overall_rating: number | null;
  categories: { key: string; label: string; rating: number | null }[];
  would_recommend: boolean | null;
  suggestion: string | null;
}

export interface Complaint {
  id: string;
  call_id: string;
  category: string;
  category_label: string;
  severity: "low" | "medium" | "high" | "critical";
  severity_label: string;
  description: string;
  follow_up_requested: boolean;
  status: "open" | "in_review" | "resolved";
  created_at: string;
  resolved_at: string | null;
  passenger_name: string;
  route: string;
  rating: number | null;
}

export interface CallTurn {
  id: string;
  sequence: number;
  speaker: "agent" | "passenger";
  text: string;
  language: Language;
  language_label: string;
  at_ms: number;
}

export interface ToolEvent {
  id: number;
  tool: string;
  label: string;
  latency_ms: number;
  created_at: string;
  request: Record<string, unknown> | null;
  response: Record<string, unknown> | null;
}

export interface CallSummary {
  id: string;
  status: string;
  status_label: string;
  mode: "mock" | "live";
  provider: string;
  is_test: boolean;
  language: Language;
  language_label: string;
  passenger: PassengerMini | null;
  journey: JourneyRef | null;
  rating: number | null;
  duration_seconds: number;
  duration_label: string;
  started_at: string;
  ended_at: string | null;
  summary: string | null;
  sentiment: "positive" | "neutral" | "negative" | null;
  has_complaint: boolean;
  complaint_status: string | null;
}

export interface CallDetail extends CallSummary {
  recipient_phone_masked: string;
  provider_call_id: string | null;
  recording_url: string | null;
  cost_amount: number;
  cost_currency: string;
  error_message: string | null;
  feedback: Feedback | null;
  complaint: Complaint | null;
  turns: CallTurn[];
  tool_events: ToolEvent[];
}

export interface Company {
  id: string;
  name: string;
  short_name: string;
  support_phone: string;
  support_phone_masked: string;
  timezone: string;
  brand_color: string;
}

export interface Campaign {
  id: string;
  name: string;
  status: "active" | "paused";
  call_window_start: string;
  call_window_end: string;
  max_attempts: number;
  retry_delay_minutes: number;
  daily_cap: number;
  languages: Language[];
  language_labels: string[];
  updated_at: string;
}

export interface Question {
  id: string;
  key: string;
  label_en: string;
  label_hi: string;
  label_mr: string;
  enabled: boolean;
  sort_order: number;
}

export interface OverviewStats {
  eligible_journeys: number;
  calls_attempted: number;
  calls_completed: number;
  answer_rate: number;
  completion_rate: number;
  coverage_rate: number;
  avg_rating: number | null;
  complaints_open: number;
  complaints_total: number;
  opt_outs: number;
  today_calls: number;
  today_completed: number;
}

export interface TrendPoint {
  date: string;
  label: string;
  attempted: number;
  completed: number;
}

export interface LanguageMixItem {
  language: Language;
  label: string;
  count: number;
  percent: number;
}

export interface OverviewData {
  company: Company;
  campaign: Campaign | null;
  demo: { call_mode: string; demo_mode: boolean; bolna_configured: boolean };
  stats: OverviewStats;
  trend: TrendPoint[];
  language_mix: LanguageMixItem[];
  recent_calls: CallSummary[];
  recent_conversations: CallSummary[];
  complaints: Complaint[];
  recent_activity: { last_call_at: string | null; updated_at: string };
}

export interface JourneyItem {
  id: string;
  route: string;
  origin: string;
  destination: string;
  service_name: string;
  bus_number: string;
  seat: string;
  scheduled_departure: string;
  actual_departure: string;
  completed_at: string;
  delay_minutes: number;
  status: string;
  passenger: PassengerMini;
  eligible: boolean;
  call_count: number;
  last_call: CallSummary | null;
}

export interface JourneyListResponse {
  items: JourneyItem[];
  summary: { total: number; eligible: number; ready_to_call: number; called: number };
}

export interface PassengerListItem extends PassengerMini {
  total_journeys: number;
  calls_attempted: number;
  calls_completed: number;
  avg_rating: number | null;
  last_journey_at: string | null;
}

export interface PassengerListResponse {
  items: PassengerListItem[];
  summary: { total: number; consented: number; pending: number; opted_out: number };
}

export interface CallListResponse {
  items: CallSummary[];
  total: number;
}

export interface CampaignResponse {
  campaign: Campaign;
  questions: Question[];
  updated_at: string;
}

export interface IntegrationStatus {
  timestamp: string;
  demo_mode: boolean;
  call_mode: string;
  live_call_ready: boolean;
  bolna: {
    configured: boolean;
    api_key_present: boolean;
    agent_id_present: boolean;
    agent_id_tail: string | null;
    from_number_present: boolean;
    webhook_token_present: boolean;
    public_url_configured: boolean;
    webhook_url: string | null;
    tools_base: string | null;
    message: string;
  };
  database: { kind: string; label: string; ready: boolean };
  worker: {
    status: string;
    ready: boolean;
    last_seen_at: string | null;
    age_seconds: number | null;
    version: string | null;
  };
  simulator: { ready: boolean; mode: string; message: string };
  agent_tools: { token_present: boolean; base: string | null };
  warnings: string[];
}

export interface SimulatorMessage {
  speaker: "agent" | "passenger";
  text: string;
  language: Language;
}

export interface SimulatorTool {
  tool: string;
  label: string;
  latency_ms: number;
  at: string;
}

export interface SimulatorResponse {
  call_id: string;
  state: string;
  language: Language;
  messages: SimulatorMessage[];
  quick_replies: string[];
  tools: SimulatorTool[];
  progress: { answered: number; total: number };
  done: boolean;
  summary: string | null;
  duration_seconds?: number | null;
  journey?: {
    id: string;
    route: string;
    passenger_name: string;
    delay_minutes: number;
  };
}
