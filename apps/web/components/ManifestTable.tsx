"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { PhoneCall } from "lucide-react";

import { Badge } from "@/components/Badge";
import { LanguageBadge } from "@/components/OpsBadges";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";
import { clientFetch } from "@/lib/api";
import { JOB_STATUS_LABELS, LANGUAGE_LABELS, initials } from "@/lib/ops";
import type { OpsCallNowResult, OpsManifestRow } from "@/lib/ops";

function seatNumber(seat: string) {
  const value = Number.parseInt(seat, 10);
  return Number.isNaN(value) ? Number.MAX_SAFE_INTEGER : value;
}

export function ManifestTable({
  rows,
  tripId,
  callsPaused,
  tripClosed = false,
}: {
  rows: OpsManifestRow[];
  tripId: string;
  callsPaused: boolean;
  tripClosed?: boolean;
}) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [destination, setDestination] = useState("all");
  const [language, setLanguage] = useState("all");
  const [busyCallId, setBusyCallId] = useState<string | null>(null);
  const [callMessage, setCallMessage] = useState<string | null>(null);
  const [callError, setCallError] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();

  async function callNow(row: OpsManifestRow) {
    setBusyCallId(row.manifest_passenger_id);
    setCallMessage(null);
    setCallError(null);
    try {
      const result = await clientFetch<OpsCallNowResult>(
        `/trips/${tripId}/manifest/${row.manifest_passenger_id}/call-now`,
        { method: "POST" },
      );
      setCallMessage(result.message);
      startTransition(() => router.refresh());
    } catch (cause) {
      setCallError(
        cause instanceof Error ? cause.message : "Could not queue the call.",
      );
    } finally {
      setBusyCallId(null);
    }
  }

  const destinations = [...new Set(rows.map((row) => row.destination_stop_name))].sort();
  const languages = [...new Set(rows.map((row) => row.language))].sort();
  const needle = query.trim().toLowerCase();

  const filtered = rows
    .filter((row) => {
      const matchesQuery =
        !needle ||
        row.name.toLowerCase().includes(needle) ||
        row.seat.toLowerCase().includes(needle) ||
        row.phone_masked.toLowerCase().includes(needle);
      const matchesDestination =
        destination === "all" || row.destination_stop_name === destination;
      const matchesLanguage = language === "all" || row.language === language;
      return matchesQuery && matchesDestination && matchesLanguage;
    })
    .sort((a, b) => seatNumber(a.seat) - seatNumber(b.seat));

  const hasFilters =
    query.length > 0 || destination !== "all" || language !== "all";

  function clearFilters() {
    setQuery("");
    setDestination("all");
    setLanguage("all");
  }

  return (
    <>
      <div className={styles.tableFilters}>
        <Input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search rider, seat or phone"
          aria-label="Search passenger manifest"
          className="h-8 w-[220px] text-xs"
        />
        <select
          value={destination}
          onChange={(event) => setDestination(event.target.value)}
          className={styles.tableSelect}
          aria-label="Filter manifest by destination"
        >
          <option value="all">All destinations</option>
          {destinations.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
        <select
          value={language}
          onChange={(event) => setLanguage(event.target.value)}
          className={styles.tableSelect}
          aria-label="Filter manifest by language"
        >
          <option value="all">All languages</option>
          {languages.map((value) => (
            <option key={value} value={value}>
              {LANGUAGE_LABELS[value] ?? value}
            </option>
          ))}
        </select>
        {hasFilters ? (
          <button type="button" className={styles.tableClear} onClick={clearFilters}>
            Clear
          </button>
        ) : null}
        <span className={styles.tableCount} aria-live="polite">
          {filtered.length} of {rows.length}
        </span>
      </div>

      {callMessage ? (
        <div className={styles.inlineMessage} role="status" aria-live="polite">
          {callMessage}
        </div>
      ) : null}
      {callError ? (
        <div className={styles.inlineError} role="alert">
          {callError}
        </div>
      ) : null}

      {filtered.length === 0 ? (
        <p className={styles.tableEmpty}>No riders match these filters.</p>
      ) : (
        <div
          className={styles.scrollX}
          role="region"
          aria-label="Passenger manifest"
          tabIndex={0}
        >
          <div className={styles.manifestTable}>
            <div className={`${styles.manifestRow} ${styles.manifestHead}`}>
              <span>Seat</span>
              <span>Rider</span>
              <span>Phone</span>
              <span>Destination</span>
              <span>Language</span>
              <span>Consent</span>
              <span>Call</span>
            </div>
            {filtered.map((row) => {
              const busy = busyCallId === row.manifest_passenger_id;
              const statusLabel = row.call_status
                ? JOB_STATUS_LABELS[row.call_status]
                : null;
              const label =
                busy
                  ? "Queuing…"
                  : statusLabel && row.call_status !== "scheduled"
                    ? statusLabel
                    : "Call now";
              const disabled =
                !row.can_call ||
                callsPaused ||
                tripClosed ||
                busyCallId !== null ||
                isPending;
              return (
                <div key={row.manifest_passenger_id} className={styles.manifestRow}>
                  <span className={styles.seatChip}>{row.seat}</span>
                  <span className={styles.personLine}>
                    <span className={styles.avatar}>{initials(row.name)}</span>
                    <span className={styles.personCopy}>
                      <strong>{row.name}</strong>
                      <span>
                        {row.consent_status === "granted"
                          ? "Consent on file"
                          : row.consent_status === "opted_out"
                            ? "Opted out"
                            : "Consent pending"}
                      </span>
                    </span>
                  </span>
                  <span className={styles.personCopy}>
                    <span>{row.phone_masked}</span>
                  </span>
                  <span className={styles.personCopy}>
                    <strong>{row.destination_stop_name}</strong>
                    <span>Destination</span>
                  </span>
                  <span>
                    <LanguageBadge language={row.language} />
                  </span>
                  <span className={styles.queueBadges}>
                    {row.consent_status === "granted" ? (
                      <Badge tone="success">On file</Badge>
                    ) : (
                      <Badge tone="warning">
                        {row.consent_status === "opted_out"
                          ? "Opted out"
                          : "No consent"}
                      </Badge>
                    )}
                  </span>
                  <span className={styles.manifestCall}>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => callNow(row)}
                      disabled={disabled}
                      aria-busy={busy || isPending}
                      aria-label={
                        row.call_block_reason ??
                        `Queue a call to ${row.name} on the next worker pass.`
                      }
                      title={
                        row.call_block_reason ??
                        `Queue a call to ${row.name} on the next worker pass.`
                      }
                    >
                      <PhoneCall size={12} />
                      {label}
                    </Button>
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </>
  );
}
