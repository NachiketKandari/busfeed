import type { Metadata } from "next";

import { ConductorTrip } from "@/components/ConductorTrip";
import { ConductorUnavailable } from "@/components/ConductorUnavailable";
import { safeServerFetch } from "@/lib/api";
import type { ConductorTripView } from "@/lib/conductor";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "BusFeed — Conductor",
};

export default async function ConductorPage() {
  const { data } = await safeServerFetch<ConductorTripView>("/conductor/trips/current");
  if (!data) return <ConductorUnavailable />;
  return <ConductorTrip initialTrip={data} />;
}
