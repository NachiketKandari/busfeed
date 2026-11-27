import Link from "next/link";
import { CheckCircle2, PhoneCall, PhoneMissed, Star } from "lucide-react";

import { CallsExplorer } from "@/components/CallsExplorer";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { StatCard } from "@/components/StatCard";
import { safeServerFetch } from "@/lib/api";
import type { CallListResponse } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function CallsPage({
  searchParams,
}: {
  searchParams: Promise<{ passenger?: string }>;
}) {
  const params = await searchParams;
  const { data, error } = await safeServerFetch<CallListResponse>("/calls");
  if (!data) return <PageUnavailable message={error} />;

  const completed = data.items.filter((call) => call.status === "completed");
  const ratings = completed.map((call) => call.rating).filter((rating): rating is number => rating !== null);
  const avgRating = ratings.length ? ratings.reduce((sum, rating) => sum + rating, 0) / ratings.length : null;
  const noAnswers = data.items.filter((call) => call.status === "no_answer").length;

  return (
    <>
      <PageHeader
        eyebrow="Call log"
        title={
          <>
            Every conversation, <span className="serif-italic">in one place.</span>
          </>
        }
        subtitle="Read the transcript, check the ratings and close the loop on every passenger issue."
        actions={
          <Link href="/simulator" className="button button-primary">
            <PhoneCall size={16} /> Start a test call
          </Link>
        }
      />

      <section className="stat-grid stat-grid-compact">
        <StatCard
          label="Calls attempted"
          value={data.total}
          hint="across the current campaign"
          icon={<PhoneCall size={17} />}
        />
        <StatCard
          label="Completed conversations"
          value={completed.length}
          hint="structured feedback captured"
          icon={<CheckCircle2 size={17} />}
        />
        <StatCard
          label="No answer"
          value={noAnswers}
          hint="retry window still open"
          icon={<PhoneMissed size={17} />}
        />
        <StatCard
          label="Average rating"
          value={avgRating ? avgRating.toFixed(2) : "—"}
          hint={`${ratings.length} rated conversations`}
          icon={<Star size={17} />}
        />
      </section>

      <CallsExplorer calls={data.items} initialPassenger={params.passenger ?? null} />
    </>
  );
}
