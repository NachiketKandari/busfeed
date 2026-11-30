import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  BusFront,
  CircleAlert,
  Clock3,
  MapPin,
  PhoneCall,
  ShieldAlert,
  Smartphone,
  UserRound,
  Users,
} from "lucide-react";

import { AddRiderForm } from "@/components/AddRiderForm";
import { AlertActions } from "@/components/AlertActions";
import { Badge } from "@/components/Badge";
import { ButtonLink } from "@/components/ButtonLink";
import { EmptyState } from "@/components/EmptyState";
import { ManifestTable } from "@/components/ManifestTable";
import {
  AlertStatusBadge,
  AlertTypeBadge,
  IssueStatusBadge,
  SeverityBadge,
  TripStatusBadge,
} from "@/components/OpsBadges";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import { TripCalls } from "@/components/TripCalls";
import { TripOpsBar } from "@/components/TripOpsBar";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDate, formatDateTime, formatTime } from "@/lib/format";
import { ISSUE_CATEGORY_LABELS, issueAge, percent } from "@/lib/ops";
import type { OpsTripDetail } from "@/lib/ops";

export const dynamic = "force-dynamic";

export default async function TripDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const result = await safeServerFetch<OpsTripDetail>(`/trips/${id}`);
  if (!result.data) {
    if (result.status === 404) notFound();
    return <PageUnavailable message={result.error} />;
  }

  const trip = result.data;
  const active = trip.status === "in_progress";
  const closed = trip.status === "completed" || trip.status === "cancelled";
  const defaultStopId =
    trip.stops.find((stop) => stop.status === "pending")?.id ??
    trip.stops[trip.stops.length - 1]?.id ??
    "";
  const markedStops = trip.stops
    .filter((stop) => stop.status !== "pending")
    .sort((left, right) => left.sequence - right.sequence);
  const lastMarked = markedStops[markedStops.length - 1] ?? null;

  return (
    <>
      <div style={{ marginBottom: 14 }}>
        <Link href="/trips" className="text-link">
          <ArrowLeft size={13} /> Back to trips
        </Link>
      </div>

      <section className={styles.detailHero}>
        <div className={styles.detailHeroTop}>
          <div>
            <div className={styles.urgentKicker}>
              <BusFront size={14} /> Trip · {formatDate(trip.service_date)}
            </div>
            <h1 className={styles.detailHeroRoute}>{trip.route}</h1>
            <p className={styles.detailHeroService}>
              {trip.service} · {trip.bus_number} · Conductor {trip.conductor}
            </p>
          </div>
          <TripStatusBadge status={trip.status} />
        </div>

        <div className={styles.detailHeroFacts}>
          <span>
            <MapPin size={12} /> Next stop <strong>{trip.next_stop_name ?? "Complete"}</strong>
          </span>
          <span>
            <Clock3 size={12} /> Started{" "}
            <strong>{trip.actual_start_at ? formatTime(trip.actual_start_at) : "Not started"}</strong>
          </span>
          <span>
            <Users size={12} /> <strong>{trip.manifest_total}</strong> rider
            {trip.manifest_total === 1 ? "" : "s"}
          </span>
          <span>
            <PhoneCall size={12} /> <strong>{trip.calls_completed}</strong> call
            {trip.calls_completed === 1 ? "" : "s"} completed
          </span>
        </div>

        <div className={styles.detailHeroStats}>
          <div className={styles.detailHeroStat}>
            <strong>{trip.stops_completed}/{trip.stops_total}</strong>
            <span>Stops served</span>
          </div>
          <div className={styles.detailHeroStat}>
            <strong>{trip.calls_completed}</strong>
            <span>Calls done</span>
          </div>
          <div className={styles.detailHeroStat}>
            <strong>{trip.calls_queued}</strong>
            <span>Queued</span>
          </div>
          <div className={styles.detailHeroStat}>
            <strong>{trip.open_issues}</strong>
            <span>Open issues</span>
          </div>
          <div className={styles.detailHeroStat}>
            <strong>{trip.urgent_alerts}</strong>
            <span>Urgent alerts</span>
          </div>
          <div className={styles.detailHeroStat}>
            <strong>{percent(trip.stops_completed, trip.stops_total)}%</strong>
            <span>Progress</span>
          </div>
        </div>

        <div className={styles.urgentActions} style={{ marginTop: 14 }}>
          <ButtonLink
            href={`/conductor/trips/${trip.id}`}
            variant="outline"
            className="border-white/25 bg-white/10 text-white hover:bg-white/20 hover:text-white"
          >
            <Smartphone size={14} /> Conductor view
          </ButtonLink>
          {active ? (
            <ButtonLink
              href="/"
              variant="outline"
              className="border-white/25 bg-white/10 text-white hover:bg-white/20 hover:text-white"
            >
              <ArrowRight size={14} /> Back to ops home
            </ButtonLink>
          ) : null}
        </div>
      </section>

      <TripOpsBar
        tripId={trip.id}
        status={trip.status}
        lastMarked={
          lastMarked
            ? {
                id: lastMarked.id,
                name: lastMarked.name,
                callsCompleted: lastMarked.calls_completed,
              }
            : null
        }
      />

      <div className={styles.detailGrid}>
        <Panel>
          <div className={styles.panelHead}>
            <div>
              <h2 className={styles.panelTitle}>Stop timeline</h2>
              <p className={styles.panelSubtitle}>
                Scheduled and actual times, riders destined for each stop, and the calls raised there.
              </p>
            </div>
          </div>

          <div className={styles.timeline}>
            {trip.stops.map((stop, index) => {
              const done = stop.status !== "pending";
              const next = trip.next_stop_name === stop.name;
              const isLast = index === trip.stops.length - 1;
              return (
                <div key={stop.id} className={styles.timelineItem}>
                  <div className={styles.timelineRail}>
                    <span
                      className={`${styles.timelineDot} ${
                        done ? styles.timelineDotDone : next ? styles.timelineDotNext : ""
                      }`}
                    />
                  </div>
                  <div className={styles.timelineContent}>
                    <div className={styles.stopTop}>
                      <div className={styles.stopName}>
                        <span className={styles.stopSequence}>{stop.sequence}</span>
                        {stop.name}
                        {next ? <Badge tone="accent">Next</Badge> : null}
                      </div>
                      <Badge tone={done ? "success" : "neutral"}>
                        {stop.status === "departed"
                          ? "Departed"
                          : stop.status === "arrived"
                            ? isLast
                              ? "Arrived"
                              : "Reached"
                            : "Pending"}
                      </Badge>
                    </div>
                    <div className={styles.stopMeta}>
                      <span>
                        Scheduled {formatTime(stop.scheduled_arrival_at)}
                      </span>
                      {stop.actual_arrival_at ? (
                        <span>
                          {stop.status === "departed"
                            ? "Departed"
                            : isLast
                              ? "Arrived"
                              : "Reached"}{" "}
                          {formatTime(stop.actual_arrival_at)}
                        </span>
                      ) : null}
                      <span>{stop.passengers_destined} destined</span>
                    </div>
                    <div className={styles.stopStats}>
                      <span>
                        <strong>{stop.calls_completed}</strong> completed
                      </span>
                      <span>
                        <strong>{stop.calls_queued}</strong> queued
                      </span>
                      <span>
                        <strong>{stop.calls_failed}</strong> failed
                      </span>
                      <span>
                        <strong>{stop.issues_open}</strong> issues
                      </span>
                      <span>
                        <strong>{stop.alerts_open}</strong> alerts
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </Panel>

        <Panel>
          <div className={styles.panelHead}>
            <div>
              <h2 className={styles.panelTitle}>Passenger manifest</h2>
              <p className={styles.panelSubtitle}>
                Add a rider, then place the post-journey call now or let the worker wait for the stop timer.
              </p>
            </div>
          </div>

          <AddRiderForm
            tripId={trip.id}
            stops={trip.stops.map((stop) => ({ id: stop.id, name: stop.name }))}
            defaultStopId={defaultStopId}
            disabled={closed}
          />
          <ManifestTable
            rows={trip.manifest}
            tripId={trip.id}
            callsPaused={trip.calls_paused}
            tripClosed={closed}
          />
        </Panel>
      </div>

      <div className={styles.sectionGrid}>
        <Panel>
          <div className={styles.panelHead}>
            <div>
              <h2 className={styles.panelTitle}>Call coverage</h2>
            </div>
          </div>

          {trip.calls.length === 0 ? (
            <EmptyState
              title="No calls have been queued."
              description="Mark a stop arrival on the conductor view to create call jobs."
            />
          ) : (
            <TripCalls calls={trip.calls} callsPaused={trip.calls_paused} />
          )}
        </Panel>

        <Panel>
          <div className={styles.panelHead}>
            <div>
              <h2 className={styles.panelTitle}>Open issues</h2>
            </div>
            <Link href={`/issues`} className="text-link">
              All issues <ArrowUpRight size={13} />
            </Link>
          </div>

          {trip.issues.length === 0 ? (
            <EmptyState
              title="No issues on this trip."
              description="A low rating or a conductor exception will create one."
            />
          ) : (
            <div className={styles.queue}>
              {trip.issues.map((issue) => (
                <article key={issue.id} className={styles.queueItem}>
                  <div className={styles.queueTop}>
                    <h3 className={styles.queueTitle}>
                      {ISSUE_CATEGORY_LABELS[issue.category]} at {issue.stop_name}
                    </h3>
                    <div className={styles.queueBadges}>
                      <SeverityBadge severity={issue.severity} />
                      <IssueStatusBadge status={issue.status} />
                    </div>
                  </div>
                  <p className={styles.queueDescription}>{issue.description}</p>
                  <div className={styles.queueMeta}>
                    <span>{issue.passenger_name}</span>
                    <span>{issue.owner_name ?? "Unassigned"}</span>
                    <span>{issueAge(issue.created_at)}</span>
                    <Link href={`/issues/${issue.id}`} className={styles.queueLink}>
                      Review issue
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          )}
        </Panel>
      </div>

      <div className={styles.sectionGrid} style={{ marginTop: 14 }}>
        <Panel>
          <div className={styles.panelHead}>
            <div>
              <h2 className={styles.panelTitle}>Alerts</h2>
            </div>
          </div>

          {trip.alerts.length === 0 ? (
            <EmptyState
              title="No alerts raised."
              description="Stop mismatch and safety flags will appear here."
            />
          ) : (
            <div className={styles.alertList}>
              {trip.alerts.map((alert) => (
                <div
                  key={alert.id}
                  className={`${styles.alertItem} ${
                    alert.severity === "urgent" ? styles.alertItemUrgent : ""
                  }`}
                >
                  <div className={styles.alertTop}>
                    <AlertTypeBadge type={alert.type} severity={alert.severity} />
                    <AlertStatusBadge status={alert.status} />
                  </div>
                  <p className={styles.alertMessage}>{alert.message}</p>
                  <div className={styles.alertMeta}>
                    <span>{alert.passenger_name ?? "Passenger"}</span>
                    <span>{alert.stop_name ?? "No stop"}</span>
                    <span>{alert.still_onboard ? "Still on board" : "Not on board"}</span>
                    <span>{formatDateTime(alert.created_at)}</span>
                  </div>
                  <AlertActions alertId={alert.id} status={alert.status} compact />
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel>
          <div className={styles.panelHead}>
            <div>
              <h2 className={styles.panelTitle}>Conductor exceptions</h2>
            </div>
          </div>

          {trip.exceptions.length === 0 ? (
            <EmptyState
              title="No conductor exceptions."
              description="The conductor can flag a passenger who did not get off, a skipped stop, or a safety issue."
            />
          ) : (
            <div className={styles.queue}>
              {trip.exceptions.map((exception) => (
                <article key={exception.id} className={styles.queueItem}>
                  <div className={styles.queueTop}>
                    <h3 className={styles.queueTitle}>
                      {exception.exception_type.replaceAll("_", " ")} at {exception.stop_name}
                    </h3>
                    <Badge tone="warning">Exception</Badge>
                  </div>
                  <p className={styles.queueDescription}>
                    {exception.note ?? "No note added by the conductor."}
                  </p>
                  <div className={styles.queueMeta}>
                    <span>{exception.created_by}</span>
                    <span>{formatDateTime(exception.created_at)}</span>
                  </div>
                </article>
              ))}
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}
