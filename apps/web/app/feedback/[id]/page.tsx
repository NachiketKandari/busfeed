import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft,
  ArrowUpRight,
  BusFront,
  CircleAlert,
  Clock3,
  CornerUpLeft,
  MessageSquareText,
  PhoneCall,
  ShieldAlert,
  Star,
  UserRound,
} from "lucide-react";

import { AlertActions } from "@/components/AlertActions";
import { AlertStatusBadge, AlertTypeBadge, IssueStatusBadge, SeverityBadge } from "@/components/OpsBadges";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { ButtonLink } from "@/components/ButtonLink";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import {
  formatDateTime,
  formatTranscriptTime,
} from "@/lib/format";
import {
  FEEDBACK_SOURCE_LABELS,
  ISSUE_CATEGORY_LABELS,
  LANGUAGE_LABELS,
  initials,
} from "@/lib/ops";
import type { OpsFeedbackDetail } from "@/lib/ops";

export const dynamic = "force-dynamic";

export default async function FeedbackDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const result = await safeServerFetch<OpsFeedbackDetail>(`/feedback/${id}`);
  if (!result.data) {
    if (result.status === 404) notFound();
    return <PageUnavailable message={result.error} />;
  }

  const feedback = result.data;
  const rating = feedback.overall_rating;

  return (
    <>
      <div style={{ marginBottom: 14 }}>
        <Link href="/feedback" className="text-link">
          <ArrowLeft size={13} /> Back to feedback
        </Link>
      </div>

      <PageHeader
        eyebrow={`Call feedback · ${feedback.trip.route}`}
        title={
          <>
            {feedback.passenger_name.split(" ")[0]}’s{" "}
            <span className="serif-italic">call.</span>
          </>
        }
        subtitle={
          <>
            Seat {feedback.seat} to {feedback.stop.name}.{" "}
            {feedback.feedback_note ?? "No free-text note was captured."}
          </>
        }
        meta={
          <>
            <span>
              <Star size={13} /> {rating === null ? "No rating" : `${rating} / 5`}
            </span>
            <span>
              <PhoneCall size={13} /> {feedback.provider} · {feedback.duration_seconds}s
            </span>
            <span>
              <Clock3 size={13} /> {formatDateTime(feedback.created_at)}
            </span>
            <span>
              <MessageSquareText size={13} /> {FEEDBACK_SOURCE_LABELS[feedback.source] ?? feedback.source}
            </span>
          </>
        }
        actions={
          <>
            <ButtonLink href={`/trips/${feedback.trip_id}`}>
              <BusFront size={14} /> View trip
            </ButtonLink>
            {feedback.issue ? (
              <ButtonLink href={`/issues/${feedback.issue.id}`} variant="default">
                <CircleAlert size={14} /> Open issue
              </ButtonLink>
            ) : null}
          </>
        }
      />

      <div className={styles.detailGrid}>
        <Panel>
          <div className={styles.panelHead}>
            <div>
              <div className={styles.panelKicker}>
                <MessageSquareText size={13} /> Call transcript
              </div>
              <h2 className={styles.panelTitle}>The rider’s own words.</h2>
              <p className={styles.panelSubtitle}>
                {LANGUAGE_LABELS[feedback.language] ?? feedback.language} ·{" "}
                {feedback.transcript.length} turn{feedback.transcript.length === 1 ? "" : "s"} ·{" "}
                {feedback.provider}
              </p>
            </div>
            <Avatar className="size-7">
              <AvatarFallback className="bg-[var(--surface-3)] text-[10px] font-extrabold text-[var(--forest-2)]">
                {initials(feedback.passenger_name)}
              </AvatarFallback>
            </Avatar>
          </div>

          {feedback.transcript.length === 0 ? (
            <p className={styles.pageNote}>No transcript turns were stored for this call.</p>
          ) : (
            <div className={styles.transcript}>
              {feedback.transcript.map((turn) => {
                const passenger = turn.speaker === "passenger";
                return (
                  <div
                    key={turn.sequence}
                    className={`${styles.turn} ${passenger ? styles.turnPassenger : ""}`}
                  >
                    <div className={styles.turnMeta}>
                      <span>{passenger ? "Passenger" : "BusFeed"}</span>
                      <time>{formatTranscriptTime(turn.at_ms)}</time>
                    </div>
                    <div className={styles.turnText}>{turn.text}</div>
                  </div>
                );
              })}
            </div>
          )}
        </Panel>

        <div className={styles.detailStack}>
          <Panel>
            <div className={styles.panelHead}>
              <div>
                <div className={styles.panelKicker}>
                  <UserRound size={13} /> Rider and call
                </div>
                <h2 className={styles.panelTitle}>Context for follow-up.</h2>
              </div>
            </div>
            <div className={styles.metaGrid}>
              <Meta label="Rider" value={feedback.passenger_name} />
              <Meta label="Seat" value={feedback.seat} />
              <Meta label="Phone" value={feedback.passenger_phone_masked} />
              <Meta label="Language" value={LANGUAGE_LABELS[feedback.language] ?? feedback.language} />
              <Meta label="Expected stop" value={feedback.stop.name} />
              <Meta
                label="Stop confirmed"
                value={
                  feedback.stop_confirmed === null
                    ? "Not captured"
                    : feedback.stop_confirmed
                      ? "Yes"
                      : `No${feedback.reported_stop_name ? ` · reported ${feedback.reported_stop_name}` : ""}`
                }
              />
              <Meta
                label="Reached safely"
                value={
                  feedback.reached_safely === null
                    ? "Not asked"
                    : feedback.reached_safely
                      ? "Yes"
                      : "No"
                }
              />
              <Meta
                label="Callback"
                value={feedback.callback_requested ? "Requested" : "Not requested"}
              />
              <Meta label="Conductor" value={feedback.conductor} />
              <Meta label="Bus" value={feedback.bus_number} />
              <Meta label="Feedback source" value={FEEDBACK_SOURCE_LABELS[feedback.source] ?? feedback.source} />
              <Meta label="Call status" value={feedback.call_status.replace("_", " ")} />
            </div>
          </Panel>

          {feedback.issue ? (
            <Panel>
              <div className={styles.panelHead}>
                <div>
                  <div className={styles.panelKicker}>
                    <CircleAlert size={13} /> Issue created
                  </div>
                  <h2 className={styles.panelTitle}>
                    {ISSUE_CATEGORY_LABELS[feedback.issue.category]}
                  </h2>
                </div>
                <IssueStatusBadge status={feedback.issue.status} />
              </div>
              <div className={styles.queueBadges} style={{ marginBottom: 9 }}>
                <SeverityBadge severity={feedback.issue.severity} />
                <span className={styles.queueMeta}>
                  {feedback.issue.owner_name ?? "Unassigned"}
                </span>
              </div>
              <p className={styles.queueDescription}>{feedback.issue.description}</p>
              <Link href={`/issues/${feedback.issue.id}`} className="text-link" style={{ marginTop: 10 }}>
                Open issue and resolve <ArrowUpRight size={13} />
              </Link>
            </Panel>
          ) : null}

          {feedback.alerts.length > 0 ? (
            <Panel>
              <div className={styles.panelHead}>
                <div>
                  <div className={styles.panelKicker}>
                    <ShieldAlert size={13} /> Alerts from this call
                  </div>
                  <h2 className={styles.panelTitle}>Ops flags.</h2>
                </div>
              </div>
              <div className={styles.alertList}>
                {feedback.alerts.map((alert) => (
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
                      <span>{alert.stop_name ?? feedback.stop.name}</span>
                      <span>{alert.still_onboard ? "Still on board" : "Not on board"}</span>
                      <span>{formatDateTime(alert.created_at)}</span>
                    </div>
                    <AlertActions alertId={alert.id} status={alert.status} compact />
                  </div>
                ))}
              </div>
            </Panel>
          ) : null}

          {feedback.tool_events.length > 0 ? (
            <Panel>
              <div className={styles.panelHead}>
                <div>
                  <div className={styles.panelKicker}>
                    <CornerUpLeft size={13} /> Agent evidence
                  </div>
                  <h2 className={styles.panelTitle}>Tools called.</h2>
                </div>
              </div>
              <div className={styles.callMeta} style={{ flexDirection: "column", gap: 6 }}>
                {feedback.tool_events.map((event) => (
                  <span key={event.id}>
                    {event.tool} · {event.source}
                    {event.latency_ms !== null ? ` · ${event.latency_ms}ms` : ""}
                    {event.error ? ` · ${event.error}` : ""}
                  </span>
                ))}
              </div>
            </Panel>
          ) : null}
        </div>
      </div>
    </>
  );
}

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div className={styles.metaItem}>
      <span className={styles.metaLabel}>{label}</span>
      <span className={styles.metaValue}>{value}</span>
    </div>
  );
}
