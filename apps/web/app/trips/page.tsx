import Link from "next/link";
import {
  ArrowRight,
  BusFront,
  CircleAlert,
  Clock3,
  MapPin,
  PhoneCall,
  Users,
} from "lucide-react";

import { ButtonLink } from "@/components/ButtonLink";
import { EmptyState } from "@/components/EmptyState";
import { FilterLink } from "@/components/FilterLink";
import { Progress } from "@/components/ui/progress";
import { TripStatusBadge } from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { TRIP_STATUS_LABELS, percent } from "@/lib/ops";
import type { OpsTripListItem } from "@/lib/ops";

export const dynamic = "force-dynamic";

type SearchParams = Promise<{ status?: string }>;

const STATUSES = ["in_progress", "completed", "scheduled", "cancelled"];

export default async function TripsPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const params = await searchParams;
  const status = STATUSES.includes(params.status ?? "") ? params.status : undefined;
  const suffix = status ? `?status=${status}` : "";

  const result = await safeServerFetch<OpsTripListItem[]>(`/trips${suffix}`);
  if (!result.data) {
    return <PageUnavailable message={result.error} />;
  }

  const trips = result.data;
  const active = trips.filter((trip) => trip.status === "in_progress").length;

  return (
    <>
      <PageHeader
        eyebrow="Trip board"
        title={
          <>
            The road, <span className="serif-italic">end to end.</span>
          </>
        }
        subtitle="Conductor, manifest, call coverage and issues by trip."
        meta={
          <>
            <span>
              <BusFront size={13} /> {trips.length} trip{trips.length === 1 ? "" : "s"}
            </span>
            <span>
              <PhoneCall size={13} /> {active} active
            </span>
            <span>
              <Users size={13} /> {trips.reduce((sum, trip) => sum + trip.manifest_total, 0)} riders on the board
            </span>
            <span>
              <CircleAlert size={13} /> {trips.reduce((sum, trip) => sum + trip.open_issues, 0)} open issues
            </span>
          </>
        }
      />

      <div className={styles.filterBar}>
        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Status</span>
          <div className={styles.filterChips}>
            <FilterLink
              href="/trips"
              className={`${styles.filterChip} ${!status ? styles.filterChipActive : ""}`}
              active={!status}
            >
              All
            </FilterLink>
            {STATUSES.map((value) => (
              <FilterLink
                key={value}
                href={`/trips?status=${value}`}
                className={`${styles.filterChip} ${status === value ? styles.filterChipActive : ""}`}
                active={status === value}
              >
                {TRIP_STATUS_LABELS[value]}
              </FilterLink>
            ))}
          </div>
        </div>
        {status && (
          <FilterLink href="/trips" className={styles.filterReset}>
            Reset filter
          </FilterLink>
        )}
      </div>

      {trips.length === 0 ? (
        <div className={`card ${styles.emptyPanel}`}>
          <EmptyState
            title="No trips match that status."
            description="Clear the filter or seed a trip to see the board."
            action={
              <ButtonLink href="/trips">Clear filter</ButtonLink>
            }
          />
        </div>
      ) : (
        <div className={styles.tripCards}>
          {trips.map((trip) => {
            const activeTrip = trip.status === "in_progress";
            return (
              <Link
                key={trip.id}
                href={`/trips/${trip.id}`}
                className={`${styles.tripHero} ${
                  activeTrip ? styles.tripHeroActive : ""
                }`}
              >
                <div className={styles.tripHeroTop}>
                  <div>
                    <h2 className={styles.tripHeroRoute}>{trip.route}</h2>
                    <p className={styles.tripHeroService}>
                      {trip.service} · {trip.bus_number} · {formatDate(trip.service_date)}
                    </p>
                  </div>
                  <TripStatusBadge status={trip.status} />
                </div>

                <div className={styles.tripHeroFacts}>
                  <span>
                    <MapPin size={12} /> Conductor {trip.conductor}
                  </span>
                  <span>
                    <Clock3 size={12} /> Next: {trip.next_stop_name ?? "Complete"}
                  </span>
                  <span>
                    <Users size={12} /> {trip.manifest_total} riders · {trip.live_testers} live
                  </span>
                </div>

                <div>
                  <div className={styles.tripCardMeta} style={{ marginBottom: 5 }}>
                    <span>
                      {trip.stops_completed}/{trip.stops_total} stops served
                    </span>
                    <span>{percent(trip.stops_completed, trip.stops_total)}%</span>
                  </div>
                  <Progress
                    value={percent(trip.stops_completed, trip.stops_total)}
                    aria-label={`${trip.route} trip progress`}
                    className="h-[5px] gap-0 [&_[data-slot=progress-track]]:h-[5px] [&_[data-slot=progress-track]]:bg-[var(--surface-3)] [&_[data-slot=progress-indicator]]:bg-[var(--orange)]"
                  />
                </div>

                <div className={styles.tripHeroStats}>
                  <div className={styles.tripHeroStat}>
                    <strong>{trip.calls_completed}</strong>
                    <span>Calls done</span>
                  </div>
                  <div className={styles.tripHeroStat}>
                    <strong>{trip.calls_queued}</strong>
                    <span>Queued</span>
                  </div>
                  <div className={styles.tripHeroStat}>
                    <strong>{trip.open_issues}</strong>
                    <span>Open issues</span>
                  </div>
                  <div className={styles.tripHeroStat}>
                    <strong>{trip.urgent_alerts}</strong>
                    <span>Urgent</span>
                  </div>
                </div>

                <div className={styles.tripCardMeta}>
                  <span>{trip.calls_failed} failed calls</span>
                  <span>{trip.open_alerts} open alerts</span>
                  <span className={`${styles.rowEnd} ${styles.tripOpen}`} style={{ marginLeft: "auto" }}>
                    Open trip <ArrowRight size={13} />
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </>
  );
}
