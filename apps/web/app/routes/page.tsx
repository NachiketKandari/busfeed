import Link from "next/link";
import { ArrowRight, BusFront, Clock3, MapPin, Route as RouteIcon } from "lucide-react";

import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import { RouteForm } from "@/components/RouteForm";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import type { RouteSummary } from "@/lib/ops";

export const dynamic = "force-dynamic";

export default async function RoutesPage() {
  const result = await safeServerFetch<RouteSummary[]>("/routes");
  if (!result.data) {
    return <PageUnavailable message={result.error} />;
  }
  const routes = result.data;
  const totalBuses = routes.reduce((sum, route) => sum + route.trips_count, 0);

  return (
    <>
      <PageHeader
        title="Routes"
        subtitle="A route defines the stop sequence. Every bus scheduled on it inherits those stops."
        meta={
          <>
            <span>
              <RouteIcon size={13} /> {routes.length} route
              {routes.length === 1 ? "" : "s"}
            </span>
            <span>
              <BusFront size={13} /> {totalBuses} bus{totalBuses === 1 ? "" : "es"}
            </span>
          </>
        }
      />

      <div className={styles.tripCards}>
        {routes.map((route) => (
          <Panel key={route.id}>
            <div className={styles.panelHead}>
              <div>
                <h2 className={styles.panelTitle}>{route.name}</h2>
                <p className={styles.tripCardService}>
                  {route.code} · {route.service_name || "Service"}
                </p>
              </div>
              <Link
                href={`/trips?q=${encodeURIComponent(route.name)}`}
                className={styles.tripOpen}
              >
                {route.trips_count} bus{route.trips_count === 1 ? "" : "es"}
                <ArrowRight size={13} />
              </Link>
            </div>
            <div className={styles.tripHeroFacts}>
              <span>
                <MapPin size={12} /> {route.origin} → {route.destination}
              </span>
              <span>
                <Clock3 size={12} /> {route.stops.length} stop
              {route.stops.length === 1 ? "" : "s"}
              </span>
            </div>
            <ol className={styles.routeStops}>
              {route.stops.map((stop) => (
                <li key={stop.id}>
                  <span>{stop.name}</span>
                  <span>+{stop.offset_minutes} min</span>
                </li>
              ))}
            </ol>
          </Panel>
        ))}
        {routes.length === 0 ? (
          <p className={styles.tableEmpty}>
            No routes yet. Add one below, then schedule a bus on it.
          </p>
        ) : null}
      </div>

      <Panel>
        <div className={styles.panelHead}>
          <div>
            <h2 className={styles.panelTitle}>Create a route</h2>
            <p className={styles.tripCardService}>
              Offsets are minutes after departure. Stops must be unique and in order.
            </p>
          </div>
        </div>
        <RouteForm />
      </Panel>
    </>
  );
}
