import Link from "next/link";
import { CalendarCheck2, PhoneCall, Route, ShieldCheck, Sparkles } from "lucide-react";

import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { JourneysExplorer } from "@/components/JourneysExplorer";
import { StatCard } from "@/components/StatCard";
import { safeServerFetch } from "@/lib/api";
import type { JourneyListResponse } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function JourneysPage() {
  const { data, error } = await safeServerFetch<JourneyListResponse>("/journeys");
  if (!data) return <PageUnavailable message={error} />;

  return (
    <>
      <PageHeader
        eyebrow="Journeys"
        title={
          <>
            A completed trip is a <span className="serif-italic">conversation waiting.</span>
          </>
        }
        subtitle="Pick a completed journey, check consent and let Priya make the call."
        actions={
          <>
            <Link href="/settings" className="button button-ghost">
              Campaign settings
            </Link>
            <Link href="/simulator" className="button button-primary">
              <PhoneCall size={16} /> Start a test call
            </Link>
          </>
        }
      />

      <section className="stat-grid stat-grid-compact">
        <StatCard
          label="Journeys completed"
          value={data.summary.total}
          hint="the eligible feedback window"
          icon={<Route size={17} />}
        />
        <StatCard
          label="Consented passengers"
          value={data.summary.eligible}
          hint="can be called in this campaign"
          icon={<ShieldCheck size={17} />}
        />
        <StatCard
          label="Already called"
          value={data.summary.called}
          hint="with a recorded attempt"
          icon={<CalendarCheck2 size={17} />}
        />
        <StatCard
          label="Ready right now"
          value={data.summary.ready_to_call}
          hint="no call attempt yet"
          icon={<Sparkles size={17} />}
        />
      </section>

      <JourneysExplorer journeys={data.items} />
    </>
  );
}
