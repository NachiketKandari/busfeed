import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  BusFront,
  CircleAlert,
  Clock3,
  MessageSquareText,
  PhoneCall,
  Radio,
  ShieldAlert,
  Siren,
  Users,
} from "lucide-react";

import { AlertActions } from "@/components/AlertActions";
import { Badge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import {
  AlertTypeBadge,
  IssueStatusBadge,
  RatingBadge,
  SeverityBadge,
  TripStatusBadge,
} from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { PilotStrip } from "@/components/PilotStrip";
import { StatCard } from "@/components/StatCard";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatTime, todayLabel } from "@/lib/format";
import {
  ISSUE_CATEGORY_LABELS,
  LANGUAGE_LABELS,
  initials,
  issueAge,
  percent,
} from "@/lib/ops";
import type { OpsHome } from "@/lib/ops";

export const dynamic = "force-dynamic";

export default async function OpsHomePage() {
  const home = await safeServerFetch<OpsHome>("/ops/home");
  if (!home.data) {
    return <PageUnavailable message={home.error} />;
  }

  const data = home.data;
  const urgentCount = data.urgent_alerts.length;
  const avg = data.stats.avg_rating_today;

  return (
    <>
      <PageHeader
        eyebrow={`Operations · ${todayLabel()}`}
        title={
          <>
            What needs attention <span className="serif-italic">today.</span>
          </>
        }
        subtitle="The pilot trip, rider feedback and every unresolved issue in one place. Close the loop with an owner and an action note."
        meta={
          <>
            <span>
              <Radio size={13} /> {data.calls_paused ? "Calls paused" : "Calls live"}
            </span>
            <span>
              <Users size={13} /> {data.allowlist_entries} allowlisted ·{" "}
              {data.live_testers} live testers
            </span>
            <span>
              <Clock3 size={13} /> Updated {formatTime(data.server_time)} IST
            </span>
          </>
        }
        actions={
          <>
            <Link href="/trips" className="button button-small button-ghost">
              <BusFront size={14} /> All trips
            </Link>
            <Link href="/feedback" className="button button-small button-primary">
              <MessageSquareText size={14} /> Read feedback
            </Link>
          </>
        }
      />

      <PilotStrip pilot={{ calls_paused: data.calls_paused, reason: data.pilot_reason, updated_at: null, allowlist_entries: data.allowlist_entries, live_testers: data.live_testers }} worker={data.worker} />

      {urgentCount > 0 ? (
        <section className={styles.urgentPanel}>
          <div className={styles.urgentHead}>
            <div>
              <div className={styles.urgentKicker}>
                <Siren size={14} /> Urgent strip
              </div>
              <h2>
                {urgentCount} alert{urgentCount === 1 ? "" : "s"} need a human decision.
              </h2>
              <p>Stop mismatch and safety alerts stay here until an operator resolves them.</p>
            </div>
            <Link href="/issues?status=open" className="text-link" style={{ color: "#f0c08f" }}>
              Open issue queue <ArrowUpRight size={14} />
            </Link>
          </div>
          <div className={styles.urgentGrid}>
            {data.urgent_alerts.map((alert) => (
              <article key={alert.id} className={styles.urgentAlert}>
                <div className={styles.urgentAlertTop}>
                  <AlertTypeBadge type={alert.type} severity={alert.severity} />
                  <span className={styles.urgentAlertType}>{formatTime(alert.created_at)} IST</span>
                </div>
                <p className={styles.urgentAlertMessage}>{alert.message}</p>
                <div className={styles.urgentMeta}>
                  <span>{alert.passenger_name ?? "Passenger"}</span>
                  {alert.seat ? <span>Seat {alert.seat}</span> : null}
                  <span>{alert.trip_route}</span>
                  {alert.stop_name ? <span>{alert.stop_name}</span> : null}
                  {alert.still_onboard ? <strong>Still on board</strong> : null}
                </div>
                <div className={styles.urgentActions}>
                  <AlertActions alertId={alert.id} status={alert.status} compact />
                </div>
              </article>
            ))}
          </div>
        </section>
      ) : (
        <div className="insight-strip">
          <span className="insight-icon">
            <ShieldAlert size={16} />
          </span>
          <div className="insight-copy">
            <strong>No urgent alerts open.</strong>
            <span>The urgent strip will light up when a call reports a mismatch or a safety concern.</span>
          </div>
        </div>
      )}

      <div className="stat-grid">
        <StatCard
          label="Open issues"
          value={data.stats.open_issues}
          hint="Every closure needs an owner and an action note."
          icon={<CircleAlert size={16} />}
          tone={data.stats.open_issues > 0 ? "accent" : "default"}
        />
        <StatCard
          label="Urgent alerts"
          value={data.stats.open_urgent_alerts}
          hint="Stop mismatch and safety flags waiting for ops."
          icon={<Siren size={16} />}
          tone={data.stats.open_urgent_alerts > 0 ? "dark" : "default"}
        />
        <StatCard
          label="Feedback today"
          value={data.stats.feedback_today}
          hint={
            avg === null
              ? "No ratings captured on today’s trips yet."
              : `Average rating ${avg.toFixed(1)} / 5 across today’s calls.`
          }
          icon={<MessageSquareText size={16} />}
        />
        <StatCard
          label="Calls completed"
          value={data.stats.calls_completed_today}
          hint={`${data.stats.trips_today} trip${data.stats.trips_today === 1 ? "" : "s"} on today’s service board.`}
          icon={<PhoneCall size={16} />}
        />
      </div>

      <div className={styles.homeGrid}>
        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <CircleAlert size={13} /> Attention queue
              </div>
              <h2 className={styles.panelTitle}>Issues that still need an owner.</h2>
              <p className={styles.panelSubtitle}>
                Sorted by severity. Resolve from the issue page; the action note is mandatory.
              </p>
            </div>
            <Link href="/issues" className="text-link">
              All issues <ArrowRight size={13} />
            </Link>
          </div>

          {data.attention_issues.length === 0 ? (
            <EmptyState
              title="The queue is clear."
              description="No open or in-review issues right now."
            />
          ) : (
            <div className={styles.queue}>
              {data.attention_issues.map((issue) => (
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
                    <span>{issue.trip_route}</span>
                    <span>{issueAge(issue.created_at)}</span>
                    <span>{issue.owner_name ?? "No owner"}</span>
                    <Link href={`/issues/${issue.id}`} className={styles.queueLink}>
                      Review issue
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <BusFront size={13} /> Today’s trips
              </div>
              <h2 className={styles.panelTitle}>The road, right now.</h2>
              <p className={styles.panelSubtitle}>
                Conductor, bus, call coverage and open flags per service.
              </p>
            </div>
            <Link href="/trips" className="text-link">
              Trip board <ArrowRight size={13} />
            </Link>
          </div>

          {data.today_trips.length === 0 ? (
            <EmptyState
              title="No trips on the board."
              description="Seed or start a trip to see it here."
            />
          ) : (
            <div className={styles.tripList}>
              {data.today_trips.map((trip) => {
                const active = trip.status === "in_progress";
                return (
                  <Link
                    key={trip.id}
                    href={`/trips/${trip.id}`}
                    className={`${styles.tripCard} ${active ? styles.tripCardActive : ""}`}
                  >
                    <div className={styles.tripCardTop}>
                      <div>
                        <h3 className={styles.tripCardRoute}>{trip.route}</h3>
                        <p className={styles.tripCardService}>
                          {trip.service} · {trip.bus_number}
                        </p>
                      </div>
                      <TripStatusBadge status={trip.status} />
                    </div>
                    <div className={styles.tripCardMeta}>
                      <span>Conductor {trip.conductor}</span>
                      <span>
                        {trip.stops_completed}/{trip.stops_total} stops
                      </span>
                      <span>{trip.manifest_total} riders</span>
                    </div>
                    <div className={styles.progressTrack}>
                      <span
                        className={styles.progressFill}
                        style={{ width: `${percent(trip.stops_completed, trip.stops_total)}%` }}
                      />
                    </div>
                    <div className={styles.tripStats}>
                      <span>
                        <strong>{trip.calls_completed}</strong> completed
                      </span>
                      <span>
                        <strong>{trip.calls_queued}</strong> queued
                      </span>
                      <span>
                        <strong>{trip.open_issues}</strong> issues
                      </span>
                      <span>
                        <strong>{trip.urgent_alerts}</strong> urgent
                      </span>
                      <span>
                        Next: <strong>{trip.next_stop_name ?? "Complete"}</strong>
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </section>
      </div>

      <section className={`card ${styles.feedbackCard}`}>
        <div className={styles.feedbackIntro}>
          <div className={styles.feedbackIntroCopy}>
            <div className={styles.panelKicker}>
              <MessageSquareText size={13} /> Recent rider feedback
            </div>
            <h2>What riders actually said.</h2>
            <p>
              Every completed call with its own words, rating, stop and issue status.
            </p>
          </div>
          <Link href="/feedback" className="button button-small button-ghost">
            Full feedback list <ArrowUpRight size={13} />
          </Link>
        </div>

        {data.recent_feedback.length === 0 ? (
          <div className={styles.emptyPanel}>
            <EmptyState
              title="No completed feedback yet."
              description="Calls will appear here after the worker completes an attempt."
            />
          </div>
        ) : (
          <div className={styles.listScroll}>
            <div className={`${styles.feedbackRows} ${styles.feedbackCompact}`}>
              <div className={`${styles.feedbackRow} ${styles.feedbackHead}`}>
                <span>Rider</span>
                <span>Stop</span>
                <span>Rating</span>
                <span>Feedback</span>
                <span>Issue</span>
                <span className={styles.hideTablet}>Time</span>
                <span />
              </div>
              {data.recent_feedback.map((row) => (
                <Link key={row.call_id} href={`/feedback/${row.call_id}`} className={styles.feedbackRow}>
                  <span className={styles.personLine}>
                    <span className={styles.avatar}>{initials(row.passenger_name)}</span>
                    <span className={styles.personCopy}>
                      <strong>{row.passenger_name}</strong>
                      <span>
                        Seat {row.seat} · {LANGUAGE_LABELS[row.language]} · {row.passenger_phone_masked}
                      </span>
                    </span>
                  </span>
                  <span className={styles.personCopy}>
                    <strong>{row.stop_name}</strong>
                    <span>{row.trip_route}</span>
                  </span>
                  <span className={styles.rating}>
                    <RatingBadge rating={row.overall_rating} />
                  </span>
                  <span className={styles.feedbackNote}>
                    {row.feedback_note ?? "No free-text note."}
                  </span>
                  <span>
                    {row.issue_id ? (
                      <span className={styles.queueBadges}>
                        <SeverityBadge severity={row.issue_severity ?? "medium"} />
                        <IssueStatusBadge status={row.issue_status ?? "open"} />
                      </span>
                    ) : (
                      <Badge tone="success">No issue</Badge>
                    )}
                  </span>
                  <span className={`${styles.queueMeta} ${styles.hideTablet}`}>
                    {formatTime(row.created_at)}
                  </span>
                  <span className={styles.rowEnd}>
                    <ArrowRight size={14} />
                  </span>
                </Link>
              ))}
            </div>
          </div>
        )}
      </section>
    </>
  );
}
