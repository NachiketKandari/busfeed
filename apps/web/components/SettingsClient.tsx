"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock3,
  Database,
  KeyRound,
  Link2,
  Loader2,
  RefreshCcw,
  Save,
  Server,
  ShieldCheck,
  SlidersHorizontal,
  Trash2,
  Webhook,
  Wrench,
} from "lucide-react";

import { Badge } from "@/components/Badge";
import { clientFetch } from "@/lib/api";
import { formatTime } from "@/lib/format";
import type { Campaign, IntegrationStatus, Language, Question } from "@/lib/types";

const LANGUAGE_OPTIONS: { value: Language; label: string }[] = [
  { value: "en", label: "English" },
  { value: "hi", label: "Hinglish" },
  { value: "mr", label: "Marathi" },
];

export function SettingsClient({
  campaign: initialCampaign,
  questions: initialQuestions,
  integration,
}: {
  campaign: Campaign;
  questions: Question[];
  integration: IntegrationStatus;
}) {
  const router = useRouter();
  const [campaign, setCampaign] = useState(initialCampaign);
  const [questions, setQuestions] = useState(initialQuestions);
  const [campaignSaving, setCampaignSaving] = useState(false);
  const [questionSaving, setQuestionSaving] = useState(false);
  const [campaignMessage, setCampaignMessage] = useState<string | null>(null);
  const [questionMessage, setQuestionMessage] = useState<string | null>(null);
  const [campaignError, setCampaignError] = useState<string | null>(null);
  const [questionError, setQuestionError] = useState<string | null>(null);
  const [resetLoading, setResetLoading] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);

  function updateCampaign<K extends keyof Campaign>(key: K, value: Campaign[K]) {
    setCampaign((current) => ({ ...current, [key]: value }));
    setCampaignMessage(null);
    setCampaignError(null);
  }

  function toggleLanguage(language: Language) {
    const has = campaign.languages.includes(language);
    if (has && campaign.languages.length === 1) return;
    const next = has ? campaign.languages.filter((item) => item !== language) : [...campaign.languages, language];
    updateCampaign("languages", next);
  }

  async function saveCampaign() {
    setCampaignSaving(true);
    setCampaignMessage(null);
    setCampaignError(null);
    try {
      const updated = await clientFetch<Campaign>("/campaign", {
        method: "PATCH",
        body: JSON.stringify({
          status: campaign.status,
          call_window_start: campaign.call_window_start,
          call_window_end: campaign.call_window_end,
          max_attempts: campaign.max_attempts,
          retry_delay_minutes: campaign.retry_delay_minutes,
          daily_cap: campaign.daily_cap,
          languages: campaign.languages,
        }),
      });
      setCampaign(updated);
      setCampaignMessage("Campaign settings saved.");
    } catch (caught) {
      setCampaignError(caught instanceof Error ? caught.message : "Could not save the campaign.");
    } finally {
      setCampaignSaving(false);
    }
  }

  function updateQuestion(id: string, patch: Partial<Question>) {
    setQuestions((current) => current.map((question) => (question.id === id ? { ...question, ...patch } : question)));
    setQuestionMessage(null);
    setQuestionError(null);
  }

  function moveQuestion(index: number, direction: -1 | 1) {
    const target = index + direction;
    if (target < 0 || target >= questions.length) return;
    const next = [...questions];
    [next[index], next[target]] = [next[target], next[index]];
    setQuestions(next.map((question, order) => ({ ...question, sort_order: order })));
    setQuestionMessage(null);
  }

  async function saveQuestions() {
    setQuestionSaving(true);
    setQuestionMessage(null);
    setQuestionError(null);
    try {
      const response = await clientFetch<{ items: Question[] }>("/questions", {
        method: "PUT",
        body: JSON.stringify({
          questions: questions.map((question, index) => ({
            id: question.id,
            enabled: question.enabled,
            label_en: question.label_en,
            label_hi: question.label_hi,
            label_mr: question.label_mr,
            sort_order: index,
          })),
        }),
      });
      setQuestions(response.items);
      setQuestionMessage("Question set saved.");
    } catch (caught) {
      setQuestionError(caught instanceof Error ? caught.message : "Could not save the question set.");
    } finally {
      setQuestionSaving(false);
    }
  }

  async function resetDemo() {
    const confirmed = window.confirm(
      "Reset the demo workspace? This deletes all calls and restores the seeded passengers and journeys.",
    );
    if (!confirmed) return;
    setResetLoading(true);
    setResetError(null);
    try {
      await clientFetch("/demo/reset", { method: "POST" });
      router.refresh();
      setResetLoading(false);
    } catch (caught) {
      setResetError(caught instanceof Error ? caught.message : "Could not reset the demo.");
      setResetLoading(false);
    }
  }

  return (
    <div className="settings-layout">
      <div className="settings-main">
        <section className="card settings-card">
          <div className="card-head compact">
            <div>
              <div className="card-kicker">
                <SlidersHorizontal size={14} /> Campaign
              </div>
              <h2 className="card-title">Calling rules</h2>
              <p className="card-subtitle">These values are enforced by the API before any live call is placed.</p>
            </div>
            <Badge tone={campaign.status === "active" ? "success" : "warning"} dot>
              {campaign.status === "active" ? "Active" : "Paused"}
            </Badge>
          </div>

          <div className="settings-form-grid">
            <label className="field">
              <span>Campaign name</span>
              <input value={campaign.name} readOnly />
            </label>
            <label className="field">
              <span>Status</span>
              <select
                value={campaign.status}
                onChange={(event) => updateCampaign("status", event.target.value as Campaign["status"])}
              >
                <option value="active">Active</option>
                <option value="paused">Paused</option>
              </select>
            </label>
            <label className="field">
              <span>Calling window opens</span>
              <input
                type="time"
                value={campaign.call_window_start}
                onChange={(event) => updateCampaign("call_window_start", event.target.value)}
              />
            </label>
            <label className="field">
              <span>Calling window closes</span>
              <input
                type="time"
                value={campaign.call_window_end}
                onChange={(event) => updateCampaign("call_window_end", event.target.value)}
              />
            </label>
            <label className="field">
              <span>Maximum attempts</span>
              <input
                type="number"
                min={1}
                max={5}
                value={campaign.max_attempts}
                onChange={(event) => updateCampaign("max_attempts", Number(event.target.value))}
              />
            </label>
            <label className="field">
              <span>Retry delay (minutes)</span>
              <input
                type="number"
                min={5}
                value={campaign.retry_delay_minutes}
                onChange={(event) => updateCampaign("retry_delay_minutes", Number(event.target.value))}
              />
            </label>
            <label className="field">
              <span>Daily call cap</span>
              <input
                type="number"
                min={1}
                value={campaign.daily_cap}
                onChange={(event) => updateCampaign("daily_cap", Number(event.target.value))}
              />
            </label>
            <div className="field">
              <span>Languages</span>
              <div className="checkbox-row">
                {LANGUAGE_OPTIONS.map((option) => (
                  <label className="check-pill" key={option.value}>
                    <input
                      type="checkbox"
                      checked={campaign.languages.includes(option.value)}
                      onChange={() => toggleLanguage(option.value)}
                    />
                    <span>{option.label}</span>
                  </label>
                ))}
              </div>
            </div>
          </div>

          <div className="settings-actions">
            <button type="button" className="button button-primary" onClick={saveCampaign} disabled={campaignSaving}>
              {campaignSaving ? <Loader2 size={15} className="spin" /> : <Save size={15} />}
              Save campaign
            </button>
            {campaignMessage && (
              <span className="save-message">
                <CheckCircle2 size={14} /> {campaignMessage}
              </span>
            )}
            {campaignError && <span className="inline-error">{campaignError}</span>}
          </div>
        </section>

        <section className="card settings-card">
          <div className="card-head compact">
            <div>
              <div className="card-kicker">
                <Bot size={14} /> Agent script
              </div>
              <h2 className="card-title">Feedback questions</h2>
              <p className="card-subtitle">
                Enabled questions are used by the mock engine and the Bolna agent prompt. Native-language labels are
                stored for the voice layer.
              </p>
            </div>
            <Badge tone="accent">{questions.filter((question) => question.enabled).length} enabled</Badge>
          </div>

          <div className="question-list">
            {questions.map((question, index) => (
              <div className={`question-row ${question.enabled ? "" : "disabled"}`} key={question.id}>
                <div className="question-order">
                  <span>{String(index + 1).padStart(2, "0")}</span>
                  <div>
                    <button
                      type="button"
                      className="icon-button tiny"
                      onClick={() => moveQuestion(index, -1)}
                      disabled={index === 0}
                      aria-label={`Move ${question.key} up`}
                    >
                      <ChevronUp size={13} />
                    </button>
                    <button
                      type="button"
                      className="icon-button tiny"
                      onClick={() => moveQuestion(index, 1)}
                      disabled={index === questions.length - 1}
                      aria-label={`Move ${question.key} down`}
                    >
                      <ChevronDown size={13} />
                    </button>
                  </div>
                </div>
                <div className="question-fields">
                  <div className="question-label-row">
                    <input
                      value={question.label_en}
                      onChange={(event) => updateQuestion(question.id, { label_en: event.target.value })}
                      aria-label={`English label for ${question.key}`}
                    />
                    <label className="switch-label">
                      <input
                        type="checkbox"
                        checked={question.enabled}
                        onChange={(event) => updateQuestion(question.id, { enabled: event.target.checked })}
                      />
                      <span className="toggle">
                        <span />
                      </span>
                      {question.enabled ? "On" : "Off"}
                    </label>
                  </div>
                  <div className="question-native">
                    <span>{question.label_hi}</span>
                    <span>{question.label_mr}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="settings-actions">
            <button type="button" className="button button-primary" onClick={saveQuestions} disabled={questionSaving}>
              {questionSaving ? <Loader2 size={15} className="spin" /> : <Save size={15} />}
              Save question set
            </button>
            {questionMessage && (
              <span className="save-message">
                <CheckCircle2 size={14} /> {questionMessage}
              </span>
            )}
            {questionError && <span className="inline-error">{questionError}</span>}
          </div>
        </section>

        <section className="card settings-card guardrails-card">
          <div className="card-head compact">
            <div>
              <div className="card-kicker">
                <ShieldCheck size={14} /> Guardrails
              </div>
              <h2 className="card-title">Built for real passengers</h2>
            </div>
          </div>
          <div className="guardrail-grid">
            <div>
              <ShieldCheck size={18} />
              <strong>Consent first</strong>
              <p>Opt-outs and pending consent are suppressed before a call is queued.</p>
            </div>
            <div>
              <Clock3 size={18} />
              <strong>Human hours</strong>
              <p>Calls only inside {campaign.call_window_start}–{campaign.call_window_end} IST, with a daily cap.</p>
            </div>
            <div>
              <RefreshCcw size={18} />
              <strong>No harassment</strong>
              <p>Maximum {campaign.max_attempts} attempts, spaced {campaign.retry_delay_minutes} minutes apart.</p>
            </div>
            <div>
              <Bot size={18} />
              <strong>AI disclosure</strong>
              <p>Priya introduces herself as an AI assistant, not a human agent.</p>
            </div>
          </div>
        </section>
      </div>

      <aside className="settings-side" id="integrations">
        <section className="card integrations-card">
          <div className="card-head compact">
            <div>
              <div className="card-kicker">
                <Link2 size={14} /> Connections
              </div>
              <h2 className="card-title">Integrations</h2>
            </div>
            <Badge tone={integration.live_call_ready ? "success" : "warning"} dot>
              {integration.live_call_ready ? "Live ready" : "Mock mode"}
            </Badge>
          </div>

          <div className="integration-block">
            <div className="integration-head">
              <span className="integration-icon">
                <KeyRound size={16} />
              </span>
              <div>
                <strong>Bolna voice</strong>
                <span>{integration.bolna.configured ? "Credentials present" : "Not configured"}</span>
              </div>
              <Badge tone={integration.bolna.configured ? "success" : "warning"}>
                {integration.bolna.configured ? "Connected" : "Setup needed"}
              </Badge>
            </div>
            <p>{integration.bolna.message}</p>
            <div className="env-list">
              <code className={integration.bolna.api_key_present ? "set" : ""}>BOLNA_API_KEY</code>
              <code className={integration.bolna.agent_id_present ? "set" : ""}>BOLNA_AGENT_ID</code>
              <code className={integration.bolna.webhook_token_present ? "set" : ""}>BOLNA_WEBHOOK_TOKEN</code>
            </div>
            {integration.bolna.webhook_url && (
              <div className="webhook-box">
                <span>Webhook URL</span>
                <code>{integration.bolna.webhook_url}</code>
              </div>
            )}
            {!integration.bolna.configured && (
              <p className="fine-print">
                Add the keys to your local <code>.env</code> and restart the API. No key is needed for the simulator.
              </p>
            )}
          </div>

          <div className="integration-block">
            <div className="integration-head">
              <span className="integration-icon">
                <Database size={16} />
              </span>
              <div>
                <strong>Database</strong>
                <span>{integration.database.label}</span>
              </div>
              <Badge tone="success" dot>
                Ready
              </Badge>
            </div>
            <p>SQLite by default. Point the environment at Turso for a hosted, edge-replicated database.</p>
          </div>

          <div className="integration-block">
            <div className="integration-head">
              <span className="integration-icon">
                <Activity size={16} />
              </span>
              <div>
                <strong>Call worker</strong>
                <span>
                  {integration.worker.ready
                    ? `Heartbeat live · ${integration.worker.status}`
                    : "No recent heartbeat"}
                </span>
              </div>
              <Badge tone={integration.worker.ready ? "success" : "warning"} dot>
                {integration.worker.ready ? "Ready" : "Offline"}
              </Badge>
            </div>
            <p>
              Polls due call jobs, records one call attempt, and retries a no-answer once after
              10 minutes.
            </p>
            <p className="fine-print">
              {integration.worker.last_seen_at
                ? `Last seen ${formatTime(integration.worker.last_seen_at)} IST`
                : "Start the worker to process scheduled jobs."}
            </p>
          </div>

          <div className="integration-block">
            <div className="integration-head">
              <span className="integration-icon">
                <Wrench size={16} />
              </span>
              <div>
                <strong>Agent tools</strong>
                <span>{integration.agent_tools.token_present ? "Token configured" : "Demo access"}</span>
              </div>
              <Badge tone={integration.agent_tools.token_present ? "success" : "neutral"}>
                {integration.agent_tools.token_present ? "Protected" : "Open demo"}
              </Badge>
            </div>
            <p>Journey context, FAQ lookup, feedback capture and complaint escalation are exposed to the voice agent.</p>
          </div>

          <div className="integration-block">
            <div className="integration-head">
              <span className="integration-icon">
                <Server size={16} />
              </span>
              <div>
                <strong>Webhook</strong>
                <span>{integration.bolna.webhook_token_present ? "Token verified" : "Token not set"}</span>
              </div>
              <Badge tone={integration.bolna.webhook_token_present ? "success" : "warning"}>
                {integration.bolna.webhook_token_present ? "Signed" : "Demo"}
              </Badge>
            </div>
            <p>Payloads are schema-validated, idempotent and only finalised on a completed Bolna event.</p>
          </div>

          {integration.warnings.length > 0 && (
            <div className="warning-list">
              {integration.warnings.map((warning) => (
                <div key={warning}>
                  <AlertTriangle size={14} />
                  <span>{warning}</span>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card danger-card">
          <div className="card-head compact">
            <div>
              <div className="card-kicker">
                <Trash2 size={14} /> Demo tools
              </div>
              <h2 className="card-title">Reset workspace</h2>
            </div>
          </div>
          <p>Restore the seeded passengers, journeys, calls and complaints. Live calls are removed from the local record.</p>
          <button type="button" className="button button-danger button-wide" onClick={resetDemo} disabled={resetLoading}>
            {resetLoading ? <Loader2 size={15} className="spin" /> : <RefreshCcw size={15} />}
            Reset demo data
          </button>
          {resetError && <div className="inline-error">{resetError}</div>}
          <span className="fine-print">Only available when DEMO_MODE=true.</span>
        </section>
      </aside>
    </div>
  );
}
