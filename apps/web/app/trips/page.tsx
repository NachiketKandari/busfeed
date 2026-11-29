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
import { FilterSearch } from "@/components/FilterSearch";
import { Progress } from "@/components/ui/progress";
import { TripStatusBadge } from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { TripsDateFilter } from "@/components/TripsDateFilter";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { TRIP_STATUS_LABELS, percent } from "@/lib/ops";
import type { OpsTripListItem } from "@/lib/ops";

export const dynamic = "force-dynamic";

type SearchParams = Promise<{
  status?: string;
  service_date?: string;
  q?: string;
}>;

const STATUSES = ["in_progress", "completed", "scheduled", "cancelled"];

function isoDate(value: string | undefined) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return undefined;
  const parsed = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return undefined;
  return parsed.toISOString().slice(0, 10) === value ? value : undefined;
}

function tripsHref(status?: string, serviceDate?: string, q?: string) {
  const query = new URLSearchParams();
  if (status) query.set("status", status);
  if (serviceDate) query.set("service_date", serviceDate);
  if (q) query.set("q", q);
  const search = query.toString();
  return search ? `/trips?${search}` : "/trips";
}

export default async function TripsPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const params = await searchParams;
  const status = STATUSES.includes(params.status ?? "") ? params.status : undefined;
  const serviceDate = isoDate(params.service_date);
  const q = params.q?.trim().slice(0, 120) || undefined;
  const query = new URLSearchParams();
  if (status) query.set("status", status);
  if (serviceDate) query.set("service_date", serviceDate);
  if (q) query.set("q", q);
  const search = query.toString();
  const today = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
  }).format(new Date());

  const result = await safeServerFetch<OpsTripListItem[]>(
    `/trips${search ? `?${search}` : ""}`,
  );
  if (!result.data) {
    return <PageUnavailable message={result.error} />;
  }

  const trips = result.data;
  const active = trips.filter((trip) => trip.status === "in_progress").length;
  const hasFilters = Boolean(status || serviceDate || q);

  return (
    <>
      <PageHeader
        eyebrow="Service board"
        title="Trip board"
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
        <FilterSearch
          value={q}
          basePath="/trips"
          params={{ status, service_date: serviceDate }}
          placeholder="Search route, service, bus or conductor"
          label="Search"
        />

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Status</span>
          <div className={styles.filterChips}>
            <FilterLink
              href={tripsHref(undefined, serviceDate, q)}
              className={`${styles.filterChip} ${!status ? styles.filterChipActive : ""}`}
              active={!status}
            >
              All
            </FilterLink>
            {STATUSES.map((value) => (
              <FilterLink
                key={value}
                href={tripsHref(value, serviceDate, q)}
                className={`${styles.filterChip} ${status === value ? styles.filterChipActive : ""}`}
                active={status === value}
              >
                {TRIP_STATUS_LABELS[value]}
              </FilterLink>
            ))}
          </div>
        </div>
        <TripsDateFilter
          status={status}
          value={serviceDate}
          query={q}
          today={today}
        />
        {hasFilters && (
          <FilterLink href="/trips" className={styles.filterReset}>
            Reset filters
          </FilterLink>
        )}
      </div>

      {trips.length >= 50 ? (
        <p className={styles.pageNote}>
          Showing up to 50 trips. Narrow the filters if the trip you need is missing.
        </p>
      ) : null}

      {trips.length === 0 ? (
        <div className={`card ${styles.emptyPanel}`}>
          <EmptyState
            title={
              hasFilters
                ? "No trips match these filters."
                : "No trips on the board."
            }
            description={
              hasFilters
                ? "Clear the search and filters, or pick another service date."
                : "Seed a trip to see conductor, manifest and call coverage."
            }
            action={
              hasFilters ? (
                <ButtonLink href="/trips">Clear filters</ButtonLink>
              ) : undefined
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
