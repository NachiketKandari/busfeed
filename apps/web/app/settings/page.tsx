import Link from "next/link";
import { Activity, ArrowLeft, Server, ShieldCheck, Users } from "lucide-react";

import { Badge } from "@/components/Badge";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { PilotStrip } from "@/components/PilotStrip";
import { StatCard } from "@/components/StatCard";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { HealthResponse, PilotStatus } from "@/lib/ops";
import type { IntegrationStatus } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function SettingsPage() {
  const [pilotResult, healthResult, integrationResult] = await Promise.all([
    safeServerFetch<PilotStatus>("/pilot/status"),
    safeServerFetch<HealthResponse>("/health"),
    safeServerFetch<IntegrationStatus>("/integrations/status"),
  ]);

  if (!pilotResult.data || !healthResult.data) {
    return (
      <PageUnavailable
        title="Pilot controls could not load."
        description="The web app is running, but the pilot status or worker health did not respond."
        message={pilotResult.error ?? healthResult.error}
      />
    );
  }

  const pilot = pilotResult.data;
  const health = healthResult.data;
  const worker = health.worker;
  const apiLabel = health.status === "ok" ? "OK" : health.status;
  const integration = integrationResult.data;

  return (
    <>
      <PageHeader
        eyebrow="Pilot controls"
        title={
          <>
            One switch, <span className="serif-italic">live state.</span>
          </>
        }
        subtitle="Pause outbound calls and verify the worker before a pilot run."
        meta={
          <>
            <span>
              <Activity size={13} /> {pilot.calls_paused ? "Calls paused" : "Calls live"}
            </span>
            <span>
              <Users size={13} /> {pilot.allowlist_entries} allowlisted
            </span>
            <span>
              <Server size={13} /> Worker {worker.ready ? "ready" : worker.status}
            </span>
          </>
        }
        actions={
          <Link href="/" className="button button-small button-ghost">
            <ArrowLeft size={14} /> Ops home
          </Link>
        }
      />

      <PilotStrip pilot={pilot} worker={worker} />

      <div className="stat-grid">
        <StatCard
          label="Allowlist"
          value={pilot.allowlist_entries}
          hint="Live testers cleared for calls"
          icon={<ShieldCheck size={16} />}
        />
        <StatCard
          label="Live testers"
          value={pilot.live_testers}
          hint="In the active manifest"
          icon={<Users size={16} />}
        />
        <StatCard
          label="Worker"
          value={worker.ready ? "Ready" : worker.status}
          hint={
            worker.last_seen_at
              ? `Last seen ${formatDateTime(worker.last_seen_at)}`
              : "No heartbeat yet"
          }
          icon={<Server size={16} />}
          tone={worker.ready ? "default" : "accent"}
        />
        <StatCard
          label="API"
          value={apiLabel}
          hint={worker.version ? `Worker v${worker.version}` : "BusFeed API"}
          icon={<Activity size={16} />}
        />
      </div>

      <section className={`card ${styles.panel}`}>
        <div className={styles.panelHead}>
          <div>
            <div className={styles.panelKicker}>
              <Server size={14} /> Runtime
            </div>
            <h2 className={styles.panelTitle}>What the pilot is using.</h2>
          </div>
          <Badge tone={worker.ready ? "success" : "warning"} dot>
            {worker.ready ? "Worker ready" : worker.status}
          </Badge>
        </div>
        <div className="settings-fact-grid">
          <div>
            <span>Worker heartbeat</span>
            <strong>
              {worker.last_seen_at ? formatDateTime(worker.last_seen_at) : "No heartbeat"}
            </strong>
          </div>
          <div>
            <span>Worker version</span>
            <strong>{worker.version ?? "Not reported"}</strong>
          </div>
          <div>
            <span>Pilot updated</span>
            <strong>{pilot.updated_at ? formatDateTime(pilot.updated_at) : "Not recorded"}</strong>
          </div>
          <div>
            <span>Pause reason</span>
            <strong>{pilot.reason ?? "None"}</strong>
          </div>
        </div>
      </section>

      <section
        id="integrations"
        className={`card ${styles.panel} settings-connections`}
      >
        <div className={styles.panelHead}>
          <div>
            <div className={styles.panelKicker}>
              <Activity size={14} /> Connections
            </div>
            <h2 className={styles.panelTitle}>What is wired in.</h2>
          </div>
          <Badge tone={integration?.live_call_ready ? "success" : "warning"} dot>
            {integration ? (integration.live_call_ready ? "Live path ready" : "Demo path") : "Unavailable"}
          </Badge>
        </div>
        {integration ? (
          <div className="settings-fact-grid">
            <div>
              <span>Call mode</span>
              <strong>{integration.call_mode}</strong>
            </div>
            <div>
              <span>Database</span>
              <strong>
                {integration.database.label} · {integration.database.ready ? "ready" : "not ready"}
              </strong>
            </div>
            <div>
              <span>Bolna agent</span>
              <strong>
                {integration.bolna.configured
                  ? `Configured${integration.bolna.agent_id_tail ? ` · …${integration.bolna.agent_id_tail}` : ""}`
                  : "Not configured"}
              </strong>
            </div>
            <div>
              <span>Webhook</span>
              <strong>
                {integration.bolna.webhook_url ? integration.bolna.webhook_url : "Not configured"}
              </strong>
            </div>
          </div>
        ) : (
          <p className="settings-connections-note">
            {integrationResult.error ?? "Connection status is unavailable."}
          </p>
        )}
      </section>
    </>
  );
}
