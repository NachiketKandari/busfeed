import Link from "next/link";
import { ArrowRight, MessageSquareText, Star } from "lucide-react";

import { Badge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import {
  IssueStatusBadge,
  LanguageBadge,
  RatingBadge,
  SeverityBadge,
} from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { initials } from "@/lib/ops";
import type { OpsFeedbackSummary } from "@/lib/ops";
import type { Language } from "@/lib/types";

export const dynamic = "force-dynamic";

type SearchParams = Promise<{
  rating?: string;
  language?: string;
  issue?: string;
}>;

function hrefWith(
  current: { rating?: string; language?: string; issue?: string },
  patch: Record<string, string | undefined>,
): string {
  const params = new URLSearchParams();
  const merged = { ...current, ...patch };
  for (const [key, value] of Object.entries(merged)) {
    if (value) params.set(key, value);
  }
  const query = params.toString();
  return query ? `/feedback?${query}` : "/feedback";
}

export default async function FeedbackPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const params = await searchParams;
  const rating = ["1", "2", "3", "4", "5"].includes(params.rating ?? "")
    ? params.rating
    : undefined;
  const language = ["en", "hi", "mr"].includes(params.language ?? "")
    ? (params.language as Language)
    : undefined;
  const issue = ["true", "false"].includes(params.issue ?? "")
    ? params.issue
    : undefined;

  const query = new URLSearchParams();
  if (rating) query.set("rating", rating);
  if (language) query.set("language", language);
  if (issue) query.set("has_issue", issue);
  const suffix = query.toString() ? `?${query.toString()}` : "";

  const result = await safeServerFetch<OpsFeedbackSummary[]>(`/feedback${suffix}`);
  if (!result.data) {
    return <PageUnavailable message={result.error} />;
  }

  const rows = result.data;
  const rated = rows.filter((row) => row.overall_rating !== null);
  const average =
    rated.length > 0
      ? rated.reduce((sum, row) => sum + (row.overall_rating ?? 0), 0) / rated.length
      : null;
  const current = { rating, language, issue };

  return (
    <>
      <PageHeader
        eyebrow="Voice feedback"
        title={
          <>
            What riders <span className="serif-italic">actually said.</span>
          </>
        }
        subtitle="Every completed call, the rider’s own words, the stop it belongs to and the issue it created. No rating grid, no transcript guesswork."
        meta={
          <>
            <span>
              <MessageSquareText size={13} /> {rows.length} feedback record{rows.length === 1 ? "" : "s"}
            </span>
            <span>
              <Star size={13} />{" "}
              {average === null ? "No ratings yet" : `${average.toFixed(1)} / 5 average`}
            </span>
          </>
        }
        actions={
          <Link href="/issues" className="button button-small button-ghost">
            Open issue queue <ArrowRight size={13} />
          </Link>
        }
      />

      <div className={styles.filterBar}>
        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Rating</span>
          <div className={styles.filterChips}>
            <Link
              href={hrefWith(current, { rating: undefined })}
              className={`${styles.filterChip} ${!rating ? styles.filterChipActive : ""}`}
            >
              All
            </Link>
            {["5", "4", "3", "2", "1"].map((value) => (
              <Link
                key={value}
                href={hrefWith(current, { rating: value })}
                className={`${styles.filterChip} ${rating === value ? styles.filterChipActive : ""}`}
              >
                {value} ★
              </Link>
            ))}
          </div>
        </div>

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Language</span>
          <div className={styles.filterChips}>
            <Link
              href={hrefWith(current, { language: undefined })}
              className={`${styles.filterChip} ${!language ? styles.filterChipActive : ""}`}
            >
              All
            </Link>
            {[
              ["en", "English"],
              ["hi", "Hinglish"],
              ["mr", "Marathi"],
            ].map(([value, label]) => (
              <Link
                key={value}
                href={hrefWith(current, { language: value })}
                className={`${styles.filterChip} ${language === value ? styles.filterChipActive : ""}`}
              >
                {label}
              </Link>
            ))}
          </div>
        </div>

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Issue</span>
          <div className={styles.filterChips}>
            <Link
              href={hrefWith(current, { issue: undefined })}
              className={`${styles.filterChip} ${!issue ? styles.filterChipActive : ""}`}
            >
              All
            </Link>
            <Link
              href={hrefWith(current, { issue: "true" })}
              className={`${styles.filterChip} ${issue === "true" ? styles.filterChipActive : ""}`}
            >
              With issue
            </Link>
            <Link
              href={hrefWith(current, { issue: "false" })}
              className={`${styles.filterChip} ${issue === "false" ? styles.filterChipActive : ""}`}
            >
              No issue
            </Link>
          </div>
        </div>

        {(rating || language || issue) && (
          <Link href="/feedback" className={styles.filterReset}>
            Reset filters
          </Link>
        )}
      </div>

      <section className={`card ${styles.feedbackCard}`}>
        {rows.length === 0 ? (
          <div className={styles.emptyPanel}>
            <EmptyState
              title="No feedback matches those filters."
              description="Try a different rating, language or issue filter."
              action={
                <Link href="/feedback" className="button button-small button-ghost">
                  Clear filters
                </Link>
              }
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
                <span className={styles.hideTablet}>Call</span>
                <span />
              </div>
              {rows.map((row) => (
                <Link
                  key={row.call_id}
                  href={`/feedback/${row.call_id}`}
                  className={styles.feedbackRow}
                >
                  <span className={styles.personLine}>
                    <span className={styles.avatar}>{initials(row.passenger_name)}</span>
                    <span className={styles.personCopy}>
                      <strong>{row.passenger_name}</strong>
                      <span>
                        Seat {row.seat} · {row.passenger_phone_masked}
                      </span>
                    </span>
                  </span>
                  <span className={styles.personCopy}>
                    <strong>{row.stop_name}</strong>
                    <span>{row.trip_route}</span>
                  </span>
                  <span>
                    <RatingBadge rating={row.overall_rating} />
                  </span>
                  <span className={styles.feedbackNote}>
                    {row.feedback_note ?? "No free-text note."}
                  </span>
                  <span className={styles.queueBadges}>
                    {row.issue_id ? (
                      <>
                        <SeverityBadge severity={row.issue_severity ?? "medium"} />
                        <IssueStatusBadge status={row.issue_status ?? "open"} />
                      </>
                    ) : (
                      <Badge tone="success">No issue</Badge>
                    )}
                  </span>
                  <span className={`${styles.queueMeta} ${styles.hideTablet}`}>
                    <LanguageBadge language={row.language} />
                    <span>{formatDateTime(row.created_at)}</span>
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
