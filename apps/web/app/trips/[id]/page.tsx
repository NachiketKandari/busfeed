import Link from "next/link";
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

import { AlertActions } from "@/components/AlertActions";
import { Badge, StatusBadge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import {
  AlertStatusBadge,
  AlertTypeBadge,
  IssueStatusBadge,
  JobStatusBadge,
  LanguageBadge,
  LiveTesterBadge,
  SeverityBadge,
  TripStatusBadge,
} from "@/components/OpsBadges";
import { PageUnavailable } from "@/components/PageUnavailable";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import {
  formatClock,
  formatDate,
  formatDateTime,
  formatTime,
} from "@/lib/format";
import {
  ISSUE_CATEGORY_LABELS,
  initials,
  issueAge,
  percent,
} from "@/lib/ops";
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
    return <PageUnavailable message={result.error} />;
  }

  const trip = result.data;
  const active = trip.status === "in_progress";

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
            <Users size={12} /> <strong>{trip.manifest_total}</strong> riders ·{" "}
            <strong>{trip.live_testers}</strong> live testers
          </span>
          <span>
            <PhoneCall size={12} /> <strong>{trip.calls_completed}</strong> calls completed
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
          <Link href={`/conductor/trips/${trip.id}`} className="button button-small button-ghost">
            <Smartphone size={14} /> Conductor view
          </Link>
          {active ? (
            <Link href="/" className="button button-small button-ghost">
              <ArrowRight size={14} /> Back to ops home
            </Link>
          ) : null}
        </div>
      </section>

      <div className={styles.detailGrid}>
        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <MapPin size={13} /> Stop timeline
              </div>
              <h2 className={styles.panelTitle}>Where the bus has been.</h2>
              <p className={styles.panelSubtitle}>
                Scheduled and actual times, riders destined for each stop, and the calls raised there.
              </p>
            </div>
          </div>

          <div className={styles.timeline}>
            {trip.stops.map((stop) => {
              const done = stop.status !== "pending";
              const next = trip.next_stop_name === stop.name;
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
                            ? "Arrived"
                            : "Pending"}
                      </Badge>
                    </div>
                    <div className={styles.stopMeta}>
                      <span>
                        Scheduled {formatTime(stop.scheduled_arrival_at)}
                      </span>
                      {stop.actual_arrival_at ? (
                        <span>Actual {formatTime(stop.actual_arrival_at)}</span>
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
        </section>

        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <Users size={13} /> Manifest
              </div>
              <h2 className={styles.panelTitle}>Who is on the bus.</h2>
              <p className={styles.panelSubtitle}>
                Masked phone numbers only. Live testers are explicitly labelled and allowlisted.
              </p>
            </div>
          </div>

          <div className={styles.scrollX}>
            <div className={styles.manifestTable}>
              <div className={`${styles.manifestRow} ${styles.manifestHead}`}>
                <span>Seat</span>
                <span>Rider</span>
                <span>Phone</span>
                <span>Destination</span>
                <span>Language</span>
                <span>Tester</span>
              </div>
              {trip.manifest.map((row) => (
                <div key={row.manifest_passenger_id} className={styles.manifestRow}>
                  <span className={styles.seatChip}>{row.seat}</span>
                  <span className={styles.personLine}>
                    <span className={styles.avatar}>{initials(row.name)}</span>
                    <span className={styles.personCopy}>
                      <strong>{row.name}</strong>
                      <span>{row.is_live_tester ? "Live tester" : "Synthetic rider"}</span>
                    </span>
                  </span>
                  <span className={styles.personCopy}>
                    <span>{row.phone_masked}</span>
                  </span>
                  <span className={styles.personCopy}>
                    <strong>{row.destination_stop_name}</strong>
                    <span>Destination</span>
                  </span>
                  <span>
                    <LanguageBadge language={row.language} />
                  </span>
                  <span className={styles.queueBadges}>
                    <LiveTesterBadge live={row.is_live_tester} />
                    {row.is_live_tester && !row.on_allowlist ? (
                      <Badge tone="warning">Not allowlisted</Badge>
                    ) : null}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>

      <div className={styles.sectionGrid}>
        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <PhoneCall size={13} /> Call coverage
              </div>
              <h2 className={styles.panelTitle}>Every attempt, every retry.</h2>
              <p className={styles.panelSubtitle}>
                One attempt per row. A no-answer gets one retry after ten minutes.
              </p>
            </div>
          </div>

          {trip.calls.length === 0 ? (
            <EmptyState
              title="No calls have been queued."
              description="Mark a stop arrival on the conductor view to create call jobs."
            />
          ) : (
            <div className={styles.callList}>
              {trip.calls.map((call) => (
                <div key={call.id} className={styles.callItem}>
                  <div className={styles.callTop}>
                    <div className={styles.callPerson}>
                      <strong>{call.passenger_name}</strong>
                      <span>
                        {call.stop_name} · {call.phone_masked}
                      </span>
                    </div>
                    <JobStatusBadge status={call.status} />
                  </div>
                  <div className={styles.callMeta}>
                    <span>Due {formatDateTime(call.due_at)}</span>
                    <span>
                      Attempts {call.attempt_count}/{call.max_attempts}
                    </span>
                    {call.last_error ? <span>{call.last_error}</span> : null}
                  </div>
                  {call.attempts.length > 0 ? (
                    <div className={styles.attemptList}>
                      {call.attempts.map((attempt) => (
                        <span key={attempt.id} className={styles.attempt}>
                          #{attempt.attempt_number} · {attempt.provider} ·{" "}
                          {formatClock(attempt.duration_seconds)} ·{" "}
                          <StatusBadge
                            status={attempt.status}
                            label={attempt.status.replace("_", " ")}
                          />
                          {attempt.has_feedback ? (
                            <Link href={`/feedback/${attempt.id}`} className={styles.queueLink}>
                              read feedback
                            </Link>
                          ) : null}
                        </span>
                      ))}
                    </div>
                  ) : null}
                  {call.attempts.some((attempt) => attempt.error_message) ? (
                    <div className={styles.callMeta}>
                      {call.attempts
                        .filter((attempt) => attempt.error_message)
                        .map((attempt) => (
                          <span key={attempt.id}>{attempt.error_message}</span>
                        ))}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <CircleAlert size={13} /> Issues
              </div>
              <h2 className={styles.panelTitle}>What needs follow-up.</h2>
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
                    <span>{issue.owner_name ?? "No owner"}</span>
                    <span>{issueAge(issue.created_at)}</span>
                    <Link href={`/issues/${issue.id}`} className={styles.queueLink}>
                      Review issue
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>

      <div className={styles.sectionGrid} style={{ marginTop: 14 }}>
        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <ShieldAlert size={13} /> Alerts
              </div>
              <h2 className={styles.panelTitle}>Ops flags from this trip.</h2>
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
        </section>

        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <UserRound size={13} /> Conductor exceptions
              </div>
              <h2 className={styles.panelTitle}>What the conductor flagged.</h2>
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
        </section>
      </div>
    </>
  );
}
