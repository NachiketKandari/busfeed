import { ArrowLeft } from "lucide-react";

import { ButtonLink } from "@/components/ButtonLink";
import { NewTripForm } from "@/components/NewTripForm";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import type { RouteSummary } from "@/lib/ops";

export const dynamic = "force-dynamic";

export default async function NewTripPage() {
  const result = await safeServerFetch<RouteSummary[]>("/routes");
  if (!result.data) {
    return <PageUnavailable message={result.error} />;
  }

  const today = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
  }).format(new Date());

  return (
    <>
      <PageHeader
        title="Schedule a bus"
        subtitle="Pick a route, date and departure. Stop times come from the route template."
        actions={
          <ButtonLink href="/trips">
            <ArrowLeft size={14} /> Trip board
          </ButtonLink>
        }
      />

      <Panel>
        <div className={styles.panelHead}>
          <div>
            <h2 className={styles.panelTitle}>New trip</h2>
          </div>
        </div>
        <NewTripForm routes={result.data} today={today} />
      </Panel>
    </>
  );
}
