import Link from "next/link";
import { Globe2, PhoneCall, ShieldCheck, UserRoundX, Users } from "lucide-react";

import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { PassengersTable } from "@/components/PassengersTable";
import { StatCard } from "@/components/StatCard";
import { safeServerFetch } from "@/lib/api";
import type { PassengerListResponse } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PassengersPage() {
  const { data, error } = await safeServerFetch<PassengerListResponse>("/passengers");
  if (!data) return <PageUnavailable message={error} />;

  return (
    <>
      <PageHeader
        eyebrow="Passengers"
        title={
          <>
            The people behind <span className="serif-italic">the feedback.</span>
          </>
        }
        subtitle="Consent, language preference and the full feedback history for every passenger."
        actions={
          <>
            <Link href="/journeys" className="button button-ghost">
              <PhoneCall size={15} /> Choose a journey
            </Link>
            <Link href="/calls" className="button button-primary">
              View all calls
            </Link>
          </>
        }
      />

      <section className="stat-grid stat-grid-compact">
        <StatCard
          label="Passengers"
          value={data.summary.total}
          hint="in the Sahyadri demo workspace"
          icon={<Users size={17} />}
        />
        <StatCard
          label="Consented"
          value={data.summary.consented}
          hint="eligible for feedback calls"
          icon={<ShieldCheck size={17} />}
        />
        <StatCard
          label="Pending consent"
          value={data.summary.pending}
          hint="never dialled until consent is recorded"
          icon={<Globe2 size={17} />}
        />
        <StatCard
          label="Opted out"
          value={data.summary.opted_out}
          hint="suppressed from every campaign"
          icon={<UserRoundX size={17} />}
        />
      </section>

      <PassengersTable passengers={data.items} />
    </>
  );
}
