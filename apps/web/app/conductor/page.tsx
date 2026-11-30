import type { Metadata } from "next";

import { ConductorTrip } from "@/components/ConductorTrip";
import { ConductorUnavailable } from "@/components/ConductorUnavailable";
import { safeServerFetch } from "@/lib/api";
import type { ConductorTripListItem, ConductorTripView } from "@/lib/conductor";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "BusFeed — Conductor",
};

export default async function ConductorPage() {
  const [{ data }, { data: trips }] = await Promise.all([
    safeServerFetch<ConductorTripView>("/conductor/trips/current"),
    safeServerFetch<ConductorTripListItem[]>("/conductor/trips"),
  ]);
  if (!data) return <ConductorUnavailable />;
  return (
    <ConductorTrip
      key={data.id}
      initialTrip={data}
      trips={trips ?? []}
    />
  );
}
