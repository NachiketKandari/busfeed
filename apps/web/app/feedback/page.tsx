import Link from "next/link";
import { ArrowRight, MessageSquareText, Star } from "lucide-react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/Badge";
import { ButtonLink } from "@/components/ButtonLink";
import { EmptyState } from "@/components/EmptyState";
import {
  IssueStatusBadge,
  LanguageBadge,
  RatingBadge,
  SeverityBadge,
} from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import {
  TableFilterSearch,
  TableFilterSelect,
} from "@/components/TableFilter";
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
  stop_id?: string;
  has_note?: string;
  q?: string;
}>;

type Filters = {
  rating?: string;
  max_rating?: string;
  language?: string;
  issue?: string;
  stop_id?: string;
  has_note?: string;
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
  const stopId = params.stop_id?.trim().slice(0, 64) || undefined;
  const hasNote = ["true", "false"].includes(params.has_note ?? "")
    ? params.has_note
    : undefined;
  const q = params.q?.trim().slice(0, 120) || undefined;

  const query = new URLSearchParams();
  if (rating) query.set("rating", rating);
  if (maxRating) query.set("max_rating", maxRating);
  if (language) query.set("language", language);
  if (issue) query.set("has_issue", issue);
  if (stopId) query.set("stop_id", stopId);
  if (hasNote) query.set("has_note", hasNote);
  if (q) query.set("q", q);
  const suffix = query.toString() ? `?${query.toString()}` : "";

  const [result, allResult] = await Promise.all([
    safeServerFetch<OpsFeedbackSummary[]>(`/feedback${suffix}`),
    safeServerFetch<OpsFeedbackSummary[]>("/feedback?limit=200"),
  ]);
  if (!result.data) {
    return <PageUnavailable message={result.error} />;
  }

  const rows = result.data;
  const allRows = allResult.data ?? rows;
  const rated = rows.filter((row) => row.overall_rating !== null);
  const average =
    rated.length > 0
      ? rated.reduce((sum, row) => sum + (row.overall_rating ?? 0), 0) / rated.length
      : null;
  const current: Filters = {
    rating,
    max_rating: maxRating,
    language,
    issue,
    stop_id: stopId,
    has_note: hasNote,
    q,
  };
  const hasFilters = Boolean(
    rating || maxRating || language || issue || stopId || hasNote || q,
  );

  const stops = [
    ...new Map(
      allRows.map((row) => [row.stop_id, row.stop_name] as const),
    ).entries(),
  ]
    .map(([value, label]) => ({ value, label }))
    .sort((left, right) => left.label.localeCompare(right.label));

  const searchParamsForFilter = {
    rating,
    max_rating: maxRating,
    language,
    issue,
    stop_id: stopId,
    has_note: hasNote,
  };

  const ratingOptions = [
    { value: "", label: "All", href: hrefWith(current, { rating: undefined, max_rating: undefined }) },
    { value: "max:3", label: "≤3", href: hrefWith(current, { max_rating: "3", rating: undefined }) },
    ...["5", "4", "3", "2", "1"].map((value) => ({
      value: `rating:${value}`,
      label: value === "1" ? "1 star" : `${value} stars`,
      href: hrefWith(current, { rating: value, max_rating: undefined }),
    })),
  ];
  const ratingValue = maxRating === "3" ? "max:3" : rating ? `rating:${rating}` : "";

  const stopOptions = [
    { value: "", label: "All", href: hrefWith(current, { stop_id: undefined }) },
    ...stops.map((stop) => ({
      value: stop.value,
      label: stop.label,
      href: hrefWith(current, { stop_id: stop.value }),
    })),
  ];

  const noteOptions = [
    { value: "", label: "All", href: hrefWith(current, { has_note: undefined }) },
    { value: "true", label: "With a note", href: hrefWith(current, { has_note: "true" }) },
    { value: "false", label: "Without a note", href: hrefWith(current, { has_note: "false" }) },
  ];

  const issueOptions = [
    { value: "", label: "All", href: hrefWith(current, { issue: undefined }) },
    { value: "true", label: "With issue", href: hrefWith(current, { issue: "true" }) },
    { value: "false", label: "No issue", href: hrefWith(current, { issue: "false" }) },
  ];

  const languageOptions = [
    { value: "", label: "All", href: hrefWith(current, { language: undefined }) },
    { value: "en", label: "English", href: hrefWith(current, { language: "en" }) },
    { value: "hi", label: "Hinglish", href: hrefWith(current, { language: "hi" }) },
    { value: "mr", label: "Marathi", href: hrefWith(current, { language: "mr" }) },
  ];

  return (
    <>
      <PageHeader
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
          <>
            {hasFilters ? (
              <ButtonLink href="/feedback" variant="outline">
                Reset filters
              </ButtonLink>
            ) : null}
            <ButtonLink href="/issues">
              Open issue queue <ArrowRight size={13} />
            </ButtonLink>
          </>
        }
      />

      <div className={styles.mobileFilterBar}>
        <TableFilterSearch
          label="Rider"
          value={q}
          basePath="/feedback"
          params={searchParamsForFilter}
          placeholder="Search rider or note"
        />
        <TableFilterSelect label="Stop" value={stopId ?? ""} options={stopOptions} />
        <TableFilterSelect label="Rating" value={ratingValue} options={ratingOptions} />
        <TableFilterSelect label="Feedback" value={hasNote ?? ""} options={noteOptions} />
        <TableFilterSelect label="Issue" value={issue ?? ""} options={issueOptions} />
        <TableFilterSelect
          label="Call"
          value={language ?? ""}
          options={languageOptions}
        />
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
              description="Clear the filters or try a different rating, language, stop or issue."
              action={<ButtonLink href="/feedback">Clear filters</ButtonLink>}
            />
          </div>
        ) : (
          <div className={styles.listScroll}>
            <div className={`${styles.feedbackRows} ${styles.feedbackCompact}`}>
              <div className={`${styles.feedbackRow} ${styles.feedbackHead}`}>
                <TableFilterSearch
                  label="Rider"
                  value={q}
                  basePath="/feedback"
                  params={searchParamsForFilter}
                  placeholder="Search rider or note"
                />
                <TableFilterSelect label="Stop" value={stopId ?? ""} options={stopOptions} />
                <TableFilterSelect label="Rating" value={ratingValue} options={ratingOptions} />
                <TableFilterSelect label="Feedback" value={hasNote ?? ""} options={noteOptions} />
                <TableFilterSelect label="Issue" value={issue ?? ""} options={issueOptions} />
                <TableFilterSelect
                  label="Call"
                  value={language ?? ""}
                  options={languageOptions}
                />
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
                  <span className={styles.queueMeta}>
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
