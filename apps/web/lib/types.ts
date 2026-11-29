export type Language = "en" | "hi" | "mr";

export interface IntegrationStatus {
  timestamp: string;
  call_mode: string;
  live_call_ready: boolean;
  bolna: {
    configured: boolean;
    api_key_present: boolean;
    agent_id_present: boolean;
    agent_id_tail: string | null;
    agent_name: string | null;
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
