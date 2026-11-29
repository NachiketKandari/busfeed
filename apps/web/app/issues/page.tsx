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
import { CategoryBadge, IssueStatusBadge, SeverityBadge } from "@/components/OpsBadges";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { Panel } from "@/components/Panel";
import {
  TableFilterSearch,
  TableFilterSelect,
} from "@/components/TableFilter";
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

  const [result, allResult] = await Promise.all([
    safeServerFetch<OpsIssueListItem[]>(`/issues${suffix}`),
    safeServerFetch<OpsIssueListItem[]>("/issues?limit=500"),
  ]);
  if (!result.data) {
    return <PageUnavailable message={result.error} />;
  }

  const rows = result.data;
  const allRows = allResult.data ?? rows;
  const current = { status, severity, category, owner, unassigned, q };
  const hasFilters = Boolean(status || severity || category || owner || unassigned || q);
  const open = allRows.filter((row) => row.status === "open").length;
  const review = allRows.filter((row) => row.status === "in_review").length;
  const resolved = allRows.filter((row) => row.status === "resolved").length;

  const owners = [
    ...new Set(
      allRows
        .map((row) => row.owner_name)
        .filter((name): name is string => Boolean(name)),
    ),
  ].sort();
  if (owner && !owners.includes(owner)) owners.push(owner);

  const statusOptions = [
    { value: "", label: "All", href: hrefWith(current, { status: undefined }) },
    ...STATUSES.map((value) => ({
      value,
      label: ISSUE_STATUS_LABELS[value],
      href: hrefWith(current, { status: value }),
    })),
  ];
  const severityOptions = [
    { value: "", label: "All", href: hrefWith(current, { severity: undefined }) },
    ...SEVERITIES.map((value) => ({
      value,
      label: ISSUE_SEVERITY_LABELS[value],
      href: hrefWith(current, { severity: value }),
    })),
  ];
  const categoryOptions = [
    { value: "", label: "All", href: hrefWith(current, { category: undefined }) },
    ...CATEGORIES.map((value) => ({
      value,
      label: ISSUE_CATEGORY_LABELS[value],
      href: hrefWith(current, { category: value }),
    })),
  ];
  const ownerValue = unassigned === "true" ? "unassigned" : owner ?? "";
  const ownerOptions = [
    {
      value: "",
      label: "All",
      href: hrefWith(current, { owner: undefined, unassigned: undefined }),
    },
    {
      value: "unassigned",
      label: "Unassigned",
      href: hrefWith(current, { unassigned: "true", owner: undefined }),
    },
    ...owners.map((name) => ({
      value: name,
      label: name,
      href: hrefWith(current, { owner: name, unassigned: undefined }),
    })),
  ];
  const searchParamsForFilter = { status, severity, category, owner, unassigned };

  return (
    <>
      <PageHeader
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
              <UserRound size={13} /> {allRows.filter((row) => row.owner_name).length} with an owner
            </span>
          </>
        }
        actions={
          <>
            {hasFilters ? (
              <ButtonLink href="/issues" variant="outline">
                Reset filters
              </ButtonLink>
            ) : null}
            <ButtonLink href="/feedback">
              Trace to feedback <ArrowRight size={13} />
            </ButtonLink>
          </>
        }
      />

      <div className={styles.mobileFilterBar}>
        <TableFilterSearch
          label="Issue"
          value={q}
          basePath="/issues"
          params={searchParamsForFilter}
          placeholder="Search issue, stop, rider or route"
        />
        <TableFilterSelect
          label="Status"
          value={status ?? ""}
          options={statusOptions}
        />
        <TableFilterSelect
          label="Severity"
          value={severity ?? ""}
          options={severityOptions}
        />
        <TableFilterSelect
          label="Category"
          value={category ?? ""}
          options={categoryOptions}
        />
        <TableFilterSelect
          label="Owner"
          value={ownerValue}
          options={ownerOptions}
        />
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
              description="Clear the filters, or wait for the next call to raise an issue."
              action={<ButtonLink href="/issues">Clear filters</ButtonLink>}
            />
          </div>
        ) : (
          <div className={`${styles.listScroll} ${styles.issuesCompact}`}>
            <div className={styles.issueRow + " " + styles.issueHead}>
              <TableFilterSearch
                label="Issue"
                value={q}
                basePath="/issues"
                params={searchParamsForFilter}
                placeholder="Search issue, stop, rider or route"
              />
              <TableFilterSelect
                label="Category"
                value={category ?? ""}
                options={categoryOptions}
              />
              <TableFilterSelect
                label="Severity"
                value={severity ?? ""}
                options={severityOptions}
              />
              <TableFilterSelect
                label="Status"
                value={status ?? ""}
                options={statusOptions}
              />
              <TableFilterSelect
                label="Owner"
                value={ownerValue}
                options={ownerOptions}
              />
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
