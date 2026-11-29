"use client";

import { useState } from "react";

import { Badge } from "@/components/Badge";
import { LanguageBadge, LiveTesterBadge } from "@/components/OpsBadges";
import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";
import { LANGUAGE_LABELS, initials } from "@/lib/ops";
import type { OpsManifestRow } from "@/lib/ops";

function seatNumber(seat: string) {
  const value = Number.parseInt(seat, 10);
  return Number.isNaN(value) ? Number.MAX_SAFE_INTEGER : value;
}

export function ManifestTable({ rows }: { rows: OpsManifestRow[] }) {
  const [query, setQuery] = useState("");
  const [destination, setDestination] = useState("all");
  const [language, setLanguage] = useState("all");
  const [liveOnly, setLiveOnly] = useState(false);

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
      const matchesTester = !liveOnly || row.is_live_tester;
      return matchesQuery && matchesDestination && matchesLanguage && matchesTester;
    })
    .sort((a, b) => seatNumber(a.seat) - seatNumber(b.seat));

  const hasFilters =
    query.length > 0 || destination !== "all" || language !== "all" || liveOnly;

  function clearFilters() {
    setQuery("");
    setDestination("all");
    setLanguage("all");
    setLiveOnly(false);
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
        <label className={styles.tableCheck}>
          <input
            type="checkbox"
            checked={liveOnly}
            onChange={(event) => setLiveOnly(event.target.checked)}
          />
          Live testers only
        </label>
        {hasFilters ? (
          <button type="button" className={styles.tableClear} onClick={clearFilters}>
            Clear
          </button>
        ) : null}
        <span className={styles.tableCount} aria-live="polite">
          {filtered.length} of {rows.length}
        </span>
      </div>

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
              <span>Tester</span>
            </div>
            {filtered.map((row) => (
              <div key={row.manifest_passenger_id} className={styles.manifestRow}>
                <span className={styles.seatChip}>{row.seat}</span>
                <span className={styles.personLine}>
                  <span className={styles.avatar}>{initials(row.name)}</span>
                  <span className={styles.personCopy}>
                    <strong>{row.name}</strong>
                    <span>{row.is_live_tester ? "Live tester" : "Synthetic rider"}</span>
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
                  <LiveTesterBadge live={row.is_live_tester} />
                  {row.is_live_tester && !row.on_allowlist ? (
                    <Badge tone="warning">Not allowlisted</Badge>
                  ) : null}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </>
  );
}
