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
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/Badge";
import { ButtonLink } from "@/components/ButtonLink";
import { EmptyState } from "@/components/EmptyState";
import {
  AlertTypeBadge,
  IssueStatusBadge,
  RatingBadge,
  SeverityBadge,
  TripStatusBadge,
} from "@/components/OpsBadges";
import { KpiStrip } from "@/components/KpiStrip";
import { Progress } from "@/components/ui/progress";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { PilotStrip } from "@/components/PilotStrip";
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
        subtitle="Pilot trip, unresolved issues and recent feedback in one view."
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
            <ButtonLink href="/trips">
              <BusFront size={14} /> All trips
            </ButtonLink>
            <ButtonLink href="/feedback" variant="default">
              <MessageSquareText size={14} /> Read feedback
            </ButtonLink>
          </>
        }
      />

      <PilotStrip pilot={{ calls_paused: data.calls_paused, reason: data.pilot_reason, updated_at: null, allowlist_entries: data.allowlist_entries, live_testers: data.live_testers }} worker={data.worker} />

      {urgentCount > 0 ? (
        <section className={styles.urgentPanel}>
          <div className={styles.urgentHead}>
            <div>
              <div className={styles.urgentKicker}>
                <Siren size={14} /> Urgent alerts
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

      <KpiStrip
        items={[
          {
            label: "Open issues",
            value: data.stats.open_issues,
            hint: "Open or in review",
            icon: <CircleAlert size={15} />,
            tone: data.stats.open_issues > 0 ? "accent" : "default",
          },
          {
            label: "Urgent alerts",
            value: data.stats.open_urgent_alerts,
            hint: "Stop mismatch + safety",
            icon: <Siren size={15} />,
            tone: data.stats.open_urgent_alerts > 0 ? "urgent" : "default",
          },
          {
            label: "Feedback today",
            value: data.stats.feedback_today,
            hint: avg === null ? "No ratings yet" : `${avg.toFixed(1)} / 5 average`,
            icon: <MessageSquareText size={15} />,
            tone: "success",
          },
          {
            label: "Calls completed",
            value: data.stats.calls_completed_today,
            hint: `${data.stats.trips_today} trip${data.stats.trips_today === 1 ? "" : "s"} today`,
            icon: <PhoneCall size={15} />,
          },
        ]}
      />

      <div className={styles.homeGrid}>
        <section className={`card ${styles.panel}`}>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <CircleAlert size={13} /> Attention queue
              </div>
              <h2 className={styles.panelTitle}>Issues that still need an owner.</h2>
              <p className={styles.panelSubtitle}>Severity first.</p>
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
                    <span>{issue.owner_name ?? "Unassigned"}</span>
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
              <p className={styles.panelSubtitle}>Call coverage and flags by service.</p>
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
                    <Progress
                      value={percent(trip.stops_completed, trip.stops_total)}
                      aria-label={`${trip.route} trip progress`}
                      className={
                        active
                          ? "h-[5px] gap-0 [&_[data-slot=progress-track]]:h-[5px] [&_[data-slot=progress-track]]:bg-white/15 [&_[data-slot=progress-indicator]]:bg-[var(--orange)]"
                          : "h-[5px] gap-0 [&_[data-slot=progress-track]]:h-[5px] [&_[data-slot=progress-track]]:bg-[var(--surface-3)] [&_[data-slot=progress-indicator]]:bg-[var(--orange)]"
                      }
                    />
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
            <p>Latest completed calls.</p>
          </div>
          <ButtonLink href="/feedback">
            Full feedback list <ArrowUpRight size={13} />
          </ButtonLink>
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
                    <Avatar className="size-7">
                      <AvatarFallback className="bg-[var(--surface-3)] text-[10px] font-extrabold text-[var(--forest-2)]">
                        {initials(row.passenger_name)}
                      </AvatarFallback>
                    </Avatar>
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
