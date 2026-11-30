import type { Metadata } from "next";

import { ConductorTrip } from "@/components/ConductorTrip";
import { ConductorUnavailable } from "@/components/ConductorUnavailable";
import { safeServerFetch } from "@/lib/api";
import type { ConductorTripListItem, ConductorTripView } from "@/lib/conductor";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "BusFeed — Conductor trip",
};

export default async function ConductorTripPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const [{ data }, { data: trips }] = await Promise.all([
    safeServerFetch<ConductorTripView>(`/conductor/trips/${id}`),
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
