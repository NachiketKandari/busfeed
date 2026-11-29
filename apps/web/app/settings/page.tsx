import { Activity, ArrowLeft, Database, PhoneCall, Server } from "lucide-react";

import { Badge } from "@/components/Badge";
import { ButtonLink } from "@/components/ButtonLink";
import { CallControlPanel } from "@/components/CallControlPanel";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import { StatCard } from "@/components/StatCard";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { CallControlStatus, HealthResponse } from "@/lib/ops";
import type { IntegrationStatus } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function SettingsPage() {
  const [controlResult, healthResult, integrationResult] = await Promise.all([
    safeServerFetch<CallControlStatus>("/call-controls"),
    safeServerFetch<HealthResponse>("/health"),
    safeServerFetch<IntegrationStatus>("/integrations/status"),
  ]);

  if (!controlResult.data || !healthResult.data) {
    return (
      <PageUnavailable
        title="Call controls could not load."
        description="The web app is running, but the call controls or worker health did not respond."
        message={controlResult.error ?? healthResult.error}
      />
    );
  }

  const control = controlResult.data;
  const health = healthResult.data;
  const worker = health.worker;
  const apiLabel = health.status === "ok" ? "OK" : health.status;
  const integration = integrationResult.data;

  return (
    <>
      <PageHeader
        title="Call controls"
        subtitle="Pause outbound calls, check the dialler and verify the connections."
        meta={
          <>
            <span>
              <Activity size={13} /> {control.calls_paused ? "Calls paused" : "Calls live"}
            </span>
            <span>
              <Server size={13} /> Worker {worker.ready ? "ready" : worker.status}
            </span>
          </>
        }
        actions={
          <ButtonLink href="/">
            <ArrowLeft size={14} /> Ops home
          </ButtonLink>
        }
      />

      <CallControlPanel control={control} worker={worker} />

      <div className="mb-[18px] grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard
          label="Calls"
          value={control.calls_paused ? "Paused" : "Live"}
          hint={control.reason ?? "Worker dials scheduled calls"}
          icon={<PhoneCall size={16} />}
          tone={control.calls_paused ? "accent" : "default"}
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
        <StatCard
          label="Database"
          value={integration?.database.label ?? "Unknown"}
          hint={integration?.database.ready ? "Connected" : "Not connected"}
          icon={<Database size={16} />}
        />
      </div>

      <Panel>
        <div className={styles.panelHead}>
          <div>
            <h2 className={styles.panelTitle}>Dialler</h2>
          </div>
          <Badge tone={worker.ready ? "success" : "warning"} dot>
            {worker.ready ? "Worker ready" : worker.status}
          </Badge>
        </div>
        <dl className="settings-fact-grid">
          <div>
            <dt>Worker heartbeat</dt>
            <dd>
              {worker.last_seen_at ? formatDateTime(worker.last_seen_at) : "No heartbeat"}
            </dd>
          </div>
          <div>
            <dt>Worker version</dt>
            <dd>{worker.version ?? "Not reported"}</dd>
          </div>
          <div>
            <dt>Controls updated</dt>
            <dd>
              {control.updated_at ? formatDateTime(control.updated_at) : "Not recorded"}
            </dd>
          </div>
          <div>
            <dt>Pause reason</dt>
            <dd>{control.reason ?? "None"}</dd>
          </div>
        </dl>
      </Panel>

      <Panel id="integrations" className="settings-connections">
        <div className={styles.panelHead}>
          <div>
            <h2 className={styles.panelTitle}>Connections</h2>
          </div>
          <Badge tone={integration?.live_call_ready ? "success" : "warning"} dot>
            {integration
              ? integration.live_call_ready
                ? "Live calling ready"
                : "Live calling not ready"
              : "Unavailable"}
          </Badge>
        </div>
        {integration ? (
          <>
            <dl className="settings-fact-grid">
            <div>
              <dt>Call mode</dt>
              <dd>{integration.call_mode}</dd>
            </div>
            <div>
              <dt>Database</dt>
              <dd>
                {integration.database.label} ·{" "}
                {integration.database.ready ? "ready" : "not ready"}
              </dd>
            </div>
            <div>
              <dt>Bolna agent</dt>
              <dd>
                {integration.bolna.configured
                  ? `Configured${integration.bolna.agent_id_tail ? ` · …${integration.bolna.agent_id_tail}` : ""}`
                  : "Not configured"}
              </dd>
            </div>
            <div>
              <dt>Webhook</dt>
              <dd>
                {integration.bolna.webhook_url
                  ? integration.bolna.webhook_url
                  : "Not configured"}
              </dd>
            </div>
          </dl>
          {integration.warnings.length > 0 ? (
            <ul className="settings-connections-note">
              {integration.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          ) : null}
          </>
        ) : (
          <p className="settings-connections-note">
            {integrationResult.error ?? "Connection status is unavailable."}
          </p>
        )}
      </Panel>
    </>
  );
}
