import Link from "next/link";
import {
  ArrowRight,
  CircleAlert,
  CircleCheck,
  Clock3,
  UserRound,
} from "lucide-react";

import { ButtonLink } from "@/components/ButtonLink";
import { EmptyState } from "@/components/EmptyState";
import { FilterLink } from "@/components/FilterLink";
import { FilterSearch } from "@/components/FilterSearch";
import { CategoryBadge, IssueStatusBadge, SeverityBadge } from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import styles from "@/components/ops.module.css";
import { safeServerFetch } from "@/lib/api";
import {
  ISSUE_CATEGORY_LABELS,
  ISSUE_SEVERITY_LABELS,
  ISSUE_STATUS_LABELS,
  issueAge,
} from "@/lib/ops";
import type { OpsIssueListItem } from "@/lib/ops";

export const dynamic = "force-dynamic";

type SearchParams = Promise<{
  status?: string;
  severity?: string;
  category?: string;
  owner?: string;
  unassigned?: string;
  q?: string;
}>;

const STATUSES = ["open", "in_review", "resolved"];
const SEVERITIES = ["critical", "high", "medium", "low"];
const CATEGORIES = [
  "safety",
  "punctuality",
  "cleanliness",
  "staff",
  "stop_boarding",
  "bus_condition",
  "other",
];

function hrefWith(
  current: Record<string, string | undefined>,
  patch: Record<string, string | undefined>,
): string {
  const params = new URLSearchParams();
  const merged = { ...current, ...patch };
  for (const [key, value] of Object.entries(merged)) {
    if (value) params.set(key, value);
  }
  const query = params.toString();
  return query ? `/issues?${query}` : "/issues";
}

export default async function IssuesPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const params = await searchParams;
  const status = STATUSES.includes(params.status ?? "") ? params.status : undefined;
  const severity = SEVERITIES.includes(params.severity ?? "")
    ? params.severity
    : undefined;
  const category = CATEGORIES.includes(params.category ?? "")
    ? params.category
    : undefined;
  const owner = params.owner?.trim().slice(0, 160) || undefined;
  const unassigned = params.unassigned === "true" ? "true" : undefined;
  const q = params.q?.trim().slice(0, 120) || undefined;

  const query = new URLSearchParams();
  if (status) query.set("status", status);
  if (severity) query.set("severity", severity);
  if (category) query.set("category", category);
  if (owner) query.set("owner", owner);
  if (unassigned) query.set("unassigned", unassigned);
  if (q) query.set("q", q);
  const suffix = query.toString() ? `?${query.toString()}` : "";

  const result = await safeServerFetch<OpsIssueListItem[]>(`/issues${suffix}`);
  if (!result.data) {
    return <PageUnavailable message={result.error} />;
  }

  const rows = result.data;
  const current = { status, severity, category, owner, unassigned, q };
  const hasFilters = Boolean(status || severity || category || owner || unassigned || q);
  const open = rows.filter((row) => row.status === "open").length;
  const review = rows.filter((row) => row.status === "in_review").length;
  const resolved = rows.filter((row) => row.status === "resolved").length;

  return (
    <>
      <PageHeader
        eyebrow="Follow-up"
        title="Issue queue"
        subtitle="Owner and action note required to close. Newest and most severe first."
        meta={
          <>
            <span>
              <CircleAlert size={13} /> {open} open
            </span>
            <span>
              <Clock3 size={13} /> {review} in review
            </span>
            <span>
              <CircleCheck size={13} /> {resolved} resolved
            </span>
            <span>
              <UserRound size={13} /> {rows.filter((row) => row.owner_name).length} with an owner
            </span>
          </>
        }
        actions={
          <ButtonLink href="/feedback">
            Trace to feedback <ArrowRight size={13} />
          </ButtonLink>
        }
      />

      <div className={styles.filterBar}>
        <FilterSearch
          value={q}
          basePath="/issues"
          params={{ status, severity, category, owner, unassigned }}
          placeholder="Search issue, stop, rider or route"
          label="Search"
        />

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Status</span>
          <div className={styles.filterChips}>
            <FilterLink
              href={hrefWith(current, { status: undefined })}
              className={`${styles.filterChip} ${!status ? styles.filterChipActive : ""}`}
              active={!status}
            >
              All
            </FilterLink>
            {STATUSES.map((value) => (
              <FilterLink
                key={value}
                href={hrefWith(current, { status: value })}
                className={`${styles.filterChip} ${status === value ? styles.filterChipActive : ""}`}
                active={status === value}
              >
                {ISSUE_STATUS_LABELS[value]}
              </FilterLink>
            ))}
          </div>
        </div>

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Severity</span>
          <div className={styles.filterChips}>
            <FilterLink
              href={hrefWith(current, { severity: undefined })}
              className={`${styles.filterChip} ${!severity ? styles.filterChipActive : ""}`}
              active={!severity}
            >
              All
            </FilterLink>
            {SEVERITIES.map((value) => (
              <FilterLink
                key={value}
                href={hrefWith(current, { severity: value })}
                className={`${styles.filterChip} ${severity === value ? styles.filterChipActive : ""}`}
                active={severity === value}
              >
                {ISSUE_SEVERITY_LABELS[value]}
              </FilterLink>
            ))}
          </div>
        </div>

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Category</span>
          <div className={styles.filterChips}>
            <FilterLink
              href={hrefWith(current, { category: undefined })}
              className={`${styles.filterChip} ${!category ? styles.filterChipActive : ""}`}
              active={!category}
            >
              All
            </FilterLink>
            {CATEGORIES.map((value) => (
              <FilterLink
                key={value}
                href={hrefWith(current, { category: value })}
                className={`${styles.filterChip} ${category === value ? styles.filterChipActive : ""}`}
                active={category === value}
              >
                {ISSUE_CATEGORY_LABELS[value]}
              </FilterLink>
            ))}
          </div>
        </div>

        <div className={styles.filterGroup}>
          <span className={styles.filterLabel}>Owner</span>
          <div className={styles.filterChips}>
            <FilterLink
              href={hrefWith(current, { owner: undefined, unassigned: undefined })}
              className={`${styles.filterChip} ${!owner && !unassigned ? styles.filterChipActive : ""}`}
              active={!owner && !unassigned}
            >
              All
            </FilterLink>
            <FilterLink
              href={hrefWith(current, { unassigned: "true", owner: undefined })}
              className={`${styles.filterChip} ${unassigned === "true" ? styles.filterChipActive : ""}`}
              active={unassigned === "true"}
            >
              Unassigned
            </FilterLink>
            <FilterLink
              href={hrefWith(current, { owner: "Ops Lead", unassigned: undefined })}
              className={`${styles.filterChip} ${owner === "Ops Lead" ? styles.filterChipActive : ""}`}
              active={owner === "Ops Lead"}
            >
              Mine
            </FilterLink>
          </div>
        </div>

        {hasFilters && (
          <FilterLink href="/issues" className={styles.filterReset}>
            Reset filters
          </FilterLink>
        )}
      </div>

      {rows.length >= 100 ? (
        <p className={styles.pageNote}>
          Showing up to 100 issues. Narrow the filters if the issue you need is missing.
        </p>
      ) : null}

      <Panel padded={false} className={styles.listCard}>
        {rows.length === 0 ? (
          <div className={styles.emptyPanel}>
            <EmptyState
              title="No issues match those filters."
              description="Clear the search and filters, or wait for the next call to raise an issue."
              action={
                <ButtonLink href="/issues">Clear filters</ButtonLink>
              }
            />
          </div>
        ) : (
          <div className={`${styles.listScroll} ${styles.issuesCompact}`}>
            <div className={styles.issueRow + " " + styles.issueHead}>
              <span>Issue</span>
              <span>Category</span>
              <span>Severity</span>
              <span>Status</span>
              <span>Owner</span>
              <span className={styles.hideTablet}>Age</span>
              <span />
            </div>
            {rows.map((issue) => (
              <Link key={issue.id} href={`/issues/${issue.id}`} className={styles.issueRow}>
                <span className={styles.issueMain}>
                  <strong>
                    {ISSUE_CATEGORY_LABELS[issue.category]} at {issue.stop_name}
                  </strong>
                  <small>{issue.description}</small>
                  {issue.status === "resolved" && issue.resolution_note ? (
                    <small>Resolution: {issue.resolution_note}</small>
                  ) : null}
                </span>
                <span>
                  <CategoryBadge category={issue.category} />
                </span>
                <span>
                  <SeverityBadge severity={issue.severity} />
                </span>
                <span>
                  <IssueStatusBadge status={issue.status} />
                </span>
                <span className={styles.personCopy}>
                  <strong>{issue.owner_name ?? "Unassigned"}</strong>
                  <span>{issue.passenger_name}</span>
                </span>
                <span className={`${styles.queueMeta} ${styles.hideTablet}`}>
                  {issueAge(issue.created_at)}
                  <span>{issue.trip_route}</span>
                </span>
                <span className={styles.rowEnd}>
                  <ArrowRight size={14} />
                </span>
              </Link>
            ))}
          </div>
        )}
      </Panel>
    </>
  );
}
