import Link from "next/link";
import { ArrowRight, MessageSquareText, Star } from "lucide-react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/Badge";
import { ButtonLink } from "@/components/ButtonLink";
import { EmptyState } from "@/components/EmptyState";
import { FilterLink } from "@/components/FilterLink";
import { FilterSearch } from "@/components/FilterSearch";
import {
  IssueStatusBadge,
  LanguageBadge,
  RatingBadge,
  SeverityBadge,
} from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { initials } from "@/lib/ops";
import type { OpsFeedbackSummary } from "@/lib/ops";
import type { Language } from "@/lib/types";

export const dynamic = "force-dynamic";

type SearchParams = Promise<{
  rating?: string;
  max_rating?: string;
  language?: string;
  issue?: string;
  q?: string;
}>;

type Filters = {
  rating?: string;
  max_rating?: string;
  language?: string;
  issue?: string;
  q?: string;
};

function hrefWith(
  current: Filters,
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
  const maxRating = ["1", "2", "3", "4", "5"].includes(params.max_rating ?? "")
    ? params.max_rating
    : undefined;
  const language = ["en", "hi", "mr"].includes(params.language ?? "")
    ? (params.language as Language)
    : undefined;
  const issue = ["true", "false"].includes(params.issue ?? "")
    ? params.issue
    : undefined;
  const q = params.q?.trim().slice(0, 120) || undefined;

  const query = new URLSearchParams();
  if (rating) query.set("rating", rating);
  if (maxRating) query.set("max_rating", maxRating);
  if (language) query.set("language", language);
  if (issue) query.set("has_issue", issue);
  if (q) query.set("q", q);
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
  const current = { rating, max_rating: maxRating, language, issue, q };
  const hasFilters = Boolean(rating || maxRating || language || issue || q);

  return (
    <>
      <PageHeader
        eyebrow="Voice feedback"
        title="Rider feedback"
        subtitle="Completed calls with rider words, stop, rating and issue."
        meta={
          <>
            <span>
              <MessageSquareText size={13} /> {rows.length} feedback record{rows.length === 1 ? "" : "s"}
            </span>
            <span>
              <Star size={13} />{" "}
              {average === null
                ? "No ratings yet"
                : `${average.toFixed(1)} / 5 average${hasFilters ? " in view" : ""}`}
            </span>
          </>
        }
        actions={
          <ButtonLink href="/issues">
            Open issue queue <ArrowRight size={13} />
          </ButtonLink>
        }
      />

      <div className={styles.filterBar}>
        <FilterSearch
          value={q}
          basePath="/feedback"
          params={{ rating, max_rating: maxRating, language, issue }}
          placeholder="Search rider, stop, route or note"
          label="Search"
        />

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Rating</span>
          <div className={styles.filterChips}>
            <FilterLink
              href={hrefWith(current, { rating: undefined, max_rating: undefined })}
              className={`${styles.filterChip} ${!rating && !maxRating ? styles.filterChipActive : ""}`}
              active={!rating && !maxRating}
            >
              All
            </FilterLink>
            <FilterLink
              href={hrefWith(current, { max_rating: "3", rating: undefined })}
              className={`${styles.filterChip} ${maxRating === "3" ? styles.filterChipActive : ""}`}
              active={maxRating === "3"}
            >
              ≤3 ★
            </FilterLink>
            {["5", "4", "3", "2", "1"].map((value) => (
              <FilterLink
                key={value}
                href={hrefWith(current, { rating: value, max_rating: undefined })}
                className={`${styles.filterChip} ${rating === value ? styles.filterChipActive : ""}`}
                active={rating === value}
              >
                {value} ★
              </FilterLink>
            ))}
          </div>
        </div>

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Language</span>
          <div className={styles.filterChips}>
            <FilterLink
              href={hrefWith(current, { language: undefined })}
              className={`${styles.filterChip} ${!language ? styles.filterChipActive : ""}`}
              active={!language}
            >
              All
            </FilterLink>
            {[
              ["en", "English"],
              ["hi", "Hinglish"],
              ["mr", "Marathi"],
            ].map(([value, label]) => (
              <FilterLink
                key={value}
                href={hrefWith(current, { language: value })}
                className={`${styles.filterChip} ${language === value ? styles.filterChipActive : ""}`}
                active={language === value}
              >
                {label}
              </FilterLink>
            ))}
          </div>
        </div>

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Issue</span>
          <div className={styles.filterChips}>
            <FilterLink
              href={hrefWith(current, { issue: undefined })}
              className={`${styles.filterChip} ${!issue ? styles.filterChipActive : ""}`}
              active={!issue}
            >
              All
            </FilterLink>
            <FilterLink
              href={hrefWith(current, { issue: "true" })}
              className={`${styles.filterChip} ${issue === "true" ? styles.filterChipActive : ""}`}
              active={issue === "true"}
            >
              With issue
            </FilterLink>
            <FilterLink
              href={hrefWith(current, { issue: "false" })}
              className={`${styles.filterChip} ${issue === "false" ? styles.filterChipActive : ""}`}
              active={issue === "false"}
            >
              No issue
            </FilterLink>
          </div>
        </div>

        {hasFilters && (
          <FilterLink href="/feedback" className={styles.filterReset}>
            Reset filters
          </FilterLink>
        )}
      </div>

      {rows.length >= 50 ? (
        <p className={styles.pageNote}>
          Showing up to 50 feedback records. Narrow the filters if the record you need
          is missing.
        </p>
      ) : null}

      <Panel padded={false} className={styles.feedbackCard}>
        {rows.length === 0 ? (
          <div className={styles.emptyPanel}>
            <EmptyState
              title="No feedback matches those filters."
              description="Clear the search or try a different rating, language or issue filter."
              action={
                <ButtonLink href="/feedback">Clear filters</ButtonLink>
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
                    <Avatar className="size-7">
                      <AvatarFallback className="bg-[var(--surface-3)] text-[10px] font-extrabold text-[var(--forest-2)]">
                        {initials(row.passenger_name)}
                      </AvatarFallback>
                    </Avatar>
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
      </Panel>
    </>
  );
}
