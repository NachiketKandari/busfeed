import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft,
  ArrowUpRight,
  BusFront,
  CircleAlert,
  Clock3,
  MessageSquareText,
  ShieldAlert,
  Star,
  UserRound,
} from "lucide-react";

import { AlertActions } from "@/components/AlertActions";
import { IssueResolution } from "@/components/IssueResolution";
import {
  AlertStatusBadge,
  AlertTypeBadge,
  CategoryBadge,
  IssueStatusBadge,
  LanguageBadge,
  RatingBadge,
  SeverityBadge,
} from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDateTime, formatTranscriptTime } from "@/lib/format";
import {
  ISSUE_CATEGORY_LABELS,
  ISSUE_STATUS_LABELS,
  issueAge,
} from "@/lib/ops";
import type { OpsIssueDetail } from "@/lib/ops";

export const dynamic = "force-dynamic";

export default async function IssueDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const result = await safeServerFetch<OpsIssueDetail>(`/issues/${id}`);
  if (!result.data) {
    if (result.status === 404) notFound();
    return <PageUnavailable message={result.error} />;
  }

  const issue = result.data;
  const feedback = issue.feedback;

  return (
    <>
      <div style={{ marginBottom: 14 }}>
        <Link href="/issues" className="text-link">
          <ArrowLeft size={13} /> Back to issues
        </Link>
      </div>

      <PageHeader
        eyebrow={`Issue · ${ISSUE_CATEGORY_LABELS[issue.category]}`}
        title={
          <>
            {ISSUE_CATEGORY_LABELS[issue.category]} at{" "}
            <span className="serif-italic">{issue.stop.name}.</span>
          </>
        }
        subtitle={issue.description}
        meta={
          <>
            <span>
              <CircleAlert size={13} /> {ISSUE_STATUS_LABELS[issue.status]}
            </span>
            <span>
              <Clock3 size={13} /> {issueAge(issue.created_at)}
            </span>
            <span>
              <UserRound size={13} /> {issue.owner_name ?? "Unassigned"}
            </span>
            <span>
              <BusFront size={13} /> {issue.trip.route}
            </span>
          </>
        }
        actions={
          <>
            <Link href={`/trips/${issue.trip_id}`} className="button button-small button-ghost">
              <BusFront size={14} /> View trip
            </Link>
            {issue.call_id ? (
              <Link href={`/feedback/${issue.call_id}`} className="button button-small button-primary">
                <MessageSquareText size={14} /> View call feedback
              </Link>
            ) : null}
          </>
        }
      />

      <div className={styles.detailGrid}>
        <div className={styles.detailStack}>
          <section className={`card ${styles.panel}`}>
            <div className={styles.panelHead}>
              <div>
                <div className={styles.panelKicker}>
                  <CircleAlert size={13} /> Issue context
                </div>
                <h2 className={styles.panelTitle}>What happened.</h2>
              </div>
              <div className={styles.queueBadges}>
                <CategoryBadge category={issue.category} />
                <SeverityBadge severity={issue.severity} />
                <IssueStatusBadge status={issue.status} />
              </div>
            </div>
            <p className={styles.queueDescription} style={{ WebkitLineClamp: "unset", display: "block" }}>
              {issue.description}
            </p>
            <div className={styles.metaGrid} style={{ marginTop: 16 }}>
              <Meta label="Rider" value={issue.passenger.name} />
              <Meta label="Seat" value={issue.passenger.seat ?? "—"} />
              <Meta label="Phone" value={issue.passenger.phone_masked} />
              <Meta
                label="Language"
                value={<LanguageBadge language={issue.passenger.language} />}
              />
              <Meta label="Stop" value={issue.stop.name} />
              <Meta label="Trip" value={issue.trip.route} />
              <Meta label="Created" value={formatDateTime(issue.created_at)} />
              <Meta
                label="Resolved"
                value={issue.resolved_at ? formatDateTime(issue.resolved_at) : "Not yet"}
              />
              <Meta label="Call status" value={issue.call_status?.replace("_", " ") ?? "No call linked"} />
              <Meta label="Provider" value={issue.provider ?? "—"} />
            </div>
          </section>

          <section className={`card ${styles.panel}`}>
            <div className={styles.panelHead}>
              <div>
                <div className={styles.panelKicker}>
                  <MessageSquareText size={13} /> Rider evidence
                </div>
                <h2 className={styles.panelTitle}>The call behind the issue.</h2>
                <p className={styles.panelSubtitle}>
                  The rating and words the rider gave, not an ops interpretation.
                </p>
              </div>
              {feedback ? <RatingBadge rating={feedback.overall_rating} /> : null}
            </div>

            {feedback ? (
              <>
                <p className={styles.queueDescription} style={{ WebkitLineClamp: "unset", display: "block" }}>
                  {feedback.feedback_note ?? "No free-text note captured."}
                </p>
                <div className={styles.metaGrid} style={{ marginTop: 14 }}>
                  <Meta
                    label="Stop confirmed"
                    value={
                      feedback.stop_confirmed === null
                        ? "Not captured"
                        : feedback.stop_confirmed
                          ? "Yes"
                          : `No${feedback.reported_stop_name ? ` · ${feedback.reported_stop_name}` : ""}`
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
                  <Meta label="Source" value={feedback.source} />
                </div>
                {issue.transcript.length > 0 ? (
                  <div className={styles.transcript} style={{ marginTop: 16 }}>
                    {issue.transcript.slice(0, 6).map((turn) => (
                      <div
                        key={turn.sequence}
                        className={`${styles.turn} ${
                          turn.speaker === "passenger" ? styles.turnPassenger : ""
                        }`}
                      >
                        <div className={styles.turnMeta}>
                          <span>{turn.speaker === "passenger" ? "Passenger" : "BusFeed"}</span>
                          <time>{formatTranscriptTime(turn.at_ms)}</time>
                        </div>
                        <div className={styles.turnText}>{turn.text}</div>
                      </div>
                    ))}
                  </div>
                ) : null}
                {issue.call_id ? (
                  <Link href={`/feedback/${issue.call_id}`} className="text-link" style={{ marginTop: 14 }}>
                    Read the full transcript <ArrowUpRight size={13} />
                  </Link>
                ) : null}
              </>
            ) : (
              <p className={styles.pageNote}>
                This issue was not raised from a call. Add the context manually in the note history.
              </p>
            )}
          </section>

          {issue.alerts.length > 0 ? (
            <section className={`card ${styles.panel}`}>
              <div className={styles.panelHead}>
                <div>
                  <div className={styles.panelKicker}>
                    <ShieldAlert size={13} /> Linked alerts
                  </div>
                  <h2 className={styles.panelTitle}>Ops flags.</h2>
                </div>
              </div>
              <div className={styles.alertList}>
                {issue.alerts.map((alert) => (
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
                      <span>{alert.stop_name ?? issue.stop.name}</span>
                      <span>{alert.still_onboard ? "Still on board" : "Not on board"}</span>
                      <span>{formatDateTime(alert.created_at)}</span>
                    </div>
                    <AlertActions alertId={alert.id} status={alert.status} compact />
                  </div>
                ))}
              </div>
            </section>
          ) : null}
        </div>

        <div className={styles.detailStack}>
          <section className={`card ${styles.panel}`}>
            <div className={styles.panelHead}>
              <div>
                <div className={styles.panelKicker}>
                  <Star size={13} /> Resolution
                </div>
                <h2 className={styles.panelTitle}>Close it with evidence.</h2>
                <p className={styles.panelSubtitle}>
                  An owner and an action note are required. Reopening keeps the note history.
                </p>
              </div>
              <IssueStatusBadge status={issue.status} />
            </div>
            <IssueResolution key={issue.id} issue={issue} />
          </section>

          <section className={`card ${styles.panel}`}>
            <div className={styles.panelHead}>
              <div>
                <div className={styles.panelKicker}>
                  <Clock3 size={13} /> Note history
                </div>
                <h2 className={styles.panelTitle}>Every action leaves a trace.</h2>
              </div>
            </div>
            {issue.notes.length === 0 ? (
              <p className={styles.pageNote}>No notes yet.</p>
            ) : (
              <div className={styles.noteList}>
                {issue.notes.map((note) => (
                  <div
                    key={note.id}
                    className={`${styles.note} ${
                      note.kind === "resolution" ? styles.noteResolution : ""
                    }`}
                  >
                    <div className={styles.noteHead}>
                      <strong>{note.author}</strong>
                      <span className={styles.noteKind}>{note.kind.replace("_", " ")}</span>
                      <span>{formatDateTime(note.created_at)}</span>
                    </div>
                    <p>{note.note}</p>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className={`card ${styles.panel}`}>
            <div className={styles.panelHead}>
              <div>
                <div className={styles.panelKicker}>
                  <UserRound size={13} /> Rider
                </div>
                <h2 className={styles.panelTitle}>Who to follow up with.</h2>
              </div>
            </div>
            <div className={styles.metaGrid}>
              <Meta label="Name" value={issue.passenger.name} />
              <Meta label="Seat" value={issue.passenger.seat ?? "—"} />
              <Meta label="Phone" value={issue.passenger.phone_masked} />
              <Meta
                label="Tester"
                value={issue.passenger.is_live_tester ? "Live tester" : "Synthetic demo"}
              />
            </div>
          </section>
        </div>
      </div>
    </>
  );
}

function Meta({
  label,
  value,
}: {
  label: string;
  value: React.ReactNode;
}) {
  return (
    <div className={styles.metaItem}>
      <span className={styles.metaLabel}>{label}</span>
      <span className={styles.metaValue}>{value}</span>
    </div>
  );
}
