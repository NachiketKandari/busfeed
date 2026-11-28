import type { Metadata } from "next";

import { ConductorTrip } from "@/components/ConductorTrip";
import { ConductorUnavailable } from "@/components/ConductorUnavailable";
import { safeServerFetch } from "@/lib/api";
import type { ConductorTripView } from "@/lib/conductor";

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
  const { data } = await safeServerFetch<ConductorTripView>(`/conductor/trips/${id}`);
  if (!data) return <ConductorUnavailable />;
  return <ConductorTrip initialTrip={data} />;
}
