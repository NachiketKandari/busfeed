import { ArrowLeft } from "lucide-react";
import { notFound } from "next/navigation";

import { AuditLogTable } from "@/components/AuditLogTable";
import { ButtonLink } from "@/components/ButtonLink";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { OpsAuditEvent, OpsTripDetail } from "@/lib/ops";

export const dynamic = "force-dynamic";

export default async function TripActivityPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const [tripResult, auditResult] = await Promise.all([
    safeServerFetch<OpsTripDetail>(`/trips/${id}`),
    safeServerFetch<OpsAuditEvent[]>(`/trips/${id}/audit?limit=500`),
  ]);

  if (!tripResult.data) {
    if (tripResult.status === 404) notFound();
    return <PageUnavailable message={tripResult.error} />;
  }

  const trip = tripResult.data;

  return (
    <>
      <PageHeader
        title="Activity log"
        subtitle={`${trip.route} · ${formatDate(trip.service_date)} · ${trip.bus_number}. Every status change, stop mark and rider edit is stored against this trip.`}
        meta={
          <>
            <span>Conductor {trip.conductor}</span>
            <span>{auditResult.data?.length ?? 0} entries</span>
          </>
        }
        actions={
          <ButtonLink href={`/trips/${trip.id}`}>
            <ArrowLeft size={14} /> Back to trip
          </ButtonLink>
        }
      />

      <Panel>
        <div className={styles.panelHead}>
          <div>
            <h2 className={styles.panelTitle}>Trip activity</h2>
            <p className={styles.panelSubtitle}>
              Append-only records from the operations database, newest first.
            </p>
          </div>
        </div>
        {auditResult.data ? (
          <AuditLogTable events={auditResult.data} />
        ) : (
          <p className={styles.tableEmpty}>
            {auditResult.error ?? "The activity log could not be loaded."}
          </p>
        )}
      </Panel>
    </>
  );
}
