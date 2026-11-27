import Link from "next/link";
import { ArrowUpRight, Headphones, SlidersHorizontal } from "lucide-react";

import { Badge } from "@/components/Badge";
import { CallSimulator } from "@/components/CallSimulator";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { safeServerFetch } from "@/lib/api";
import type { IntegrationStatus, JourneyListResponse } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function SimulatorPage({
  searchParams,
}: {
  searchParams: Promise<{ journey?: string }>;
}) {
  const params = await searchParams;
  const [journeyResult, integrationResult] = await Promise.all([
    safeServerFetch<JourneyListResponse>("/journeys"),
    safeServerFetch<IntegrationStatus>("/integrations/status"),
  ]);

  if (!journeyResult.data || !integrationResult.data) {
    return <PageUnavailable message={journeyResult.error ?? integrationResult.error} />;
  }

  const eligible = journeyResult.data.items.filter((journey) => journey.eligible);
  const requested = params.journey ? eligible.find((journey) => journey.id === params.journey) : undefined;
  const demo = eligible.find((journey) => journey.id === "jny_2060");
  const initialJourneyId = requested?.id ?? demo?.id ?? eligible[0]?.id ?? "";

  return (
    <>
      <PageHeader
        eyebrow="Voice simulator"
        title={
          <>
            Test the conversation<span className="serif-dot">.</span>
          </>
        }
        subtitle="Run a two-minute mock call, switch languages and watch structured feedback land in the dashboard."
        actions={
          <>
            <Badge tone="accent" dot>
              Mock mode · no dialling
            </Badge>
            <Link href="/settings#integrations" className="button button-ghost">
              <SlidersHorizontal size={15} /> Connections
            </Link>
          </>
        }
        meta={
          <>
            <span>
              <Headphones size={14} /> Browser voice is optional
            </span>
            <span>English · हिंदी · मराठी</span>
          </>
        }
      />

      <CallSimulator
        journeys={eligible}
        initialJourneyId={initialJourneyId}
        integration={integrationResult.data}
      />

      <div className="simulator-footnote">
        <span>
          The simulator writes a real call record using the same database path as webhook-driven calls.
        </span>
        <Link href="/calls" className="text-link">
          Browse the call log <ArrowUpRight size={13} />
        </Link>
      </div>
    </>
  );
}
