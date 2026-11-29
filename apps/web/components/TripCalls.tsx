"use client";

import Link from "next/link";
import { useState } from "react";

import { StatusBadge } from "@/components/Badge";
import { JobStatusBadge } from "@/components/OpsBadges";
import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";
import { formatClock, formatDateTime } from "@/lib/format";
import type { OpsCallJob } from "@/lib/ops";

const STATUS_FILTERS = [
  { value: "all", label: "All statuses" },
  { value: "attention", label: "Needs attention" },
  { value: "active", label: "In flight" },
  { value: "completed", label: "Completed" },
] as const;

function matchesStatus(call: OpsCallJob, status: string) {
  if (status === "all") return true;
  if (status === "attention") {
    return call.status === "failed" || call.status === "no_answer";
  }
  if (status === "active") {
    return (
      call.status === "scheduled" ||
      call.status === "queued" ||
      call.status === "dialing"
    );
  }
  return call.status === status;
}

export function TripCalls({ calls }: { calls: OpsCallJob[] }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [stop, setStop] = useState("all");

  const stops = [...new Set(calls.map((call) => call.stop_name))].sort();
  const needle = query.trim().toLowerCase();

  const filtered = calls.filter((call) => {
    const matchesQuery =
      !needle ||
      call.passenger_name.toLowerCase().includes(needle) ||
      call.stop_name.toLowerCase().includes(needle) ||
      call.phone_masked.toLowerCase().includes(needle);
    const matchesStop = stop === "all" || call.stop_name === stop;
    return matchesQuery && matchesStop && matchesStatus(call, status);
  });

  const hasFilters = query.length > 0 || status !== "all" || stop !== "all";

  function clearFilters() {
    setQuery("");
    setStatus("all");
    setStop("all");
  }

  return (
    <>
      <div className={styles.tableFilters}>
        <Input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search rider, stop or phone"
          aria-label="Search call coverage"
          className="h-8 w-[220px] max-w-full text-xs"
        />
        <select
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className={styles.tableSelect}
          aria-label="Filter calls by status"
        >
          {STATUS_FILTERS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <select
          value={stop}
          onChange={(event) => setStop(event.target.value)}
          className={styles.tableSelect}
          aria-label="Filter calls by stop"
        >
          <option value="all">All stops</option>
          {stops.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
        {hasFilters ? (
          <button type="button" className={styles.tableClear} onClick={clearFilters}>
            Clear
          </button>
        ) : null}
        <span className={styles.tableCount} aria-live="polite">
          {filtered.length} of {calls.length} calls
        </span>
      </div>

      {filtered.length === 0 ? (
        <p className={styles.tableEmpty}>No calls match these filters.</p>
      ) : (
        <div className={styles.callList}>
          {filtered.map((call) => (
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
    </>
  );
}
