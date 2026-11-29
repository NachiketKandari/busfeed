"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { AlarmClock } from "lucide-react";

import { StatusBadge } from "@/components/Badge";
import { JobStatusBadge } from "@/components/OpsBadges";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";
import { clientFetch } from "@/lib/api";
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

export function TripCalls({
  calls,
  callsPaused,
}: {
  calls: OpsCallJob[];
  callsPaused: boolean;
}) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [stop, setStop] = useState("all");
  const [now, setNow] = useState<number | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [requestedId, setRequestedId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();

  useEffect(() => {
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  async function rescheduleNow(jobId: string) {
    setBusyId(jobId);
    setActionError(null);
    try {
      await clientFetch<OpsCallJob>(`/call-jobs/${jobId}/reschedule-now`, {
        method: "POST",
      });
      setRequestedId(jobId);
      startTransition(() => router.refresh());
    } catch (cause) {
      setActionError(
        cause instanceof Error ? cause.message : "Could not reschedule the call.",
      );
    } finally {
      setBusyId(null);
    }
  }

  function dueLabel(call: OpsCallJob): string {
    if (call.status === "queued") {
      return "Queued — dialling on the next worker pass";
    }
    if (call.status === "dialing") {
      return "Dialling now";
    }
    if (call.status === "completed") {
      return "Completed";
    }
    if (call.status === "no_answer") {
      return "No answer";
    }
    if (call.status === "failed") {
      return "Call failed";
    }
    if (call.status === "cancelled") {
      return "Timer cancelled";
    }
    if (now === null) {
      return `Due ${formatDateTime(call.due_at)}`;
    }
    const remaining = Date.parse(call.due_at) - now;
    if (remaining <= 0) {
      return "Due now — waiting for the worker";
    }
    const total = Math.ceil(remaining / 1000);
    const minutes = Math.floor(total / 60);
    const seconds = total % 60;
    return minutes > 0
      ? `Calls in ${minutes}m ${String(seconds).padStart(2, "0")}s`
      : `Calls in ${seconds}s`;
  }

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

      {actionError ? (
        <p className={styles.inlineError} role="alert">
          {actionError}
        </p>
      ) : null}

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
                <span>
                  Attempts {call.attempt_count}/{call.max_attempts}
                </span>
                {call.last_error ? <span>{call.last_error}</span> : null}
              </div>
              <div className={styles.callFooter}>
                <span className={styles.callCountdown}>{dueLabel(call)}</span>
                {call.status === "scheduled" ? (
                  callsPaused ? (
                    <span className={styles.callPaused}>Calls paused</span>
                  ) : (
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => rescheduleNow(call.id)}
                      disabled={busyId !== null || isPending}
                      aria-busy={busyId === call.id || isPending}
                    >
                      <AlarmClock size={13} />
                      {busyId === call.id
                        ? "Requesting…"
                        : isPending && requestedId === call.id
                          ? "Refreshing…"
                          : "Reschedule now"}
                    </Button>
                  )
                ) : null}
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
