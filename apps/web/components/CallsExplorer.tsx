"use client";

import Link from "next/link";
import { useDeferredValue, useMemo, useState } from "react";
import {
  ArrowDownToLine,
  ChevronRight,
  MapPin,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";

import { Badge, StatusBadge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { RatingStars } from "@/components/RatingStars";
import { formatDateTime } from "@/lib/format";
import type { CallSummary } from "@/lib/types";

const STATUS_OPTIONS = [
  { value: "all", label: "All statuses" },
  { value: "completed", label: "Completed" },
  { value: "in_progress", label: "In progress" },
  { value: "no_answer", label: "No answer" },
  { value: "declined", label: "Declined" },
  { value: "failed", label: "Failed" },
];

const LANGUAGE_OPTIONS = [
  { value: "all", label: "All languages" },
  { value: "en", label: "English" },
  { value: "hi", label: "Hinglish" },
  { value: "mr", label: "Marathi" },
];

function csvEscape(value: string | number | null | undefined): string {
  const text = value === null || value === undefined ? "" : String(value);
  return `"${text.replaceAll('"', '""')}"`;
}

export function CallsExplorer({
  calls,
  initialPassenger,
}: {
  calls: CallSummary[];
  initialPassenger?: string | null;
}) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [language, setLanguage] = useState("all");
  const [passenger, setPassenger] = useState(initialPassenger ?? "");
  const deferredQuery = useDeferredValue(query);

  const filtered = useMemo(() => {
    const needle = deferredQuery.trim().toLowerCase();
    return calls.filter((call) => {
      if (status !== "all" && call.status !== status) return false;
      if (language !== "all" && call.language !== language) return false;
      if (passenger && call.passenger?.id !== passenger) return false;
      if (!needle) return true;
      return [
        call.passenger?.name,
        call.passenger?.phone_masked,
        call.journey?.route,
        call.journey?.service_name,
        call.summary,
        call.status_label,
      ]
        .filter(Boolean)
        .some((value) => String(value).toLowerCase().includes(needle));
    });
  }, [calls, deferredQuery, language, passenger, status]);

  const passengerName = calls.find((call) => call.passenger?.id === passenger)?.passenger?.name;
  const activeFilters = [status !== "all", language !== "all", Boolean(passenger)].filter(Boolean).length;

  function clearFilters() {
    setQuery("");
    setStatus("all");
    setLanguage("all");
    setPassenger("");
  }

  function downloadCsv() {
    const header = ["Passenger", "Phone", "Route", "Language", "Status", "Rating", "Duration", "Started", "Summary"];
    const rows = filtered.map((call) => [
      call.passenger?.name,
      call.passenger?.phone_masked,
      call.journey?.route,
      call.language_label,
      call.status_label,
      call.rating,
      call.duration_label,
      call.started_at,
      call.summary,
    ]);
    const csv = [header, ...rows].map((row) => row.map(csvEscape).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "busfeed-calls.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section className="card explorer-card">
      <div className="explorer-toolbar">
        <label className="search-box">
          <Search size={16} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search passenger, route or summary…"
            aria-label="Search calls"
          />
          {query && (
            <button type="button" onClick={() => setQuery("")} aria-label="Clear search" className="search-clear">
              <X size={14} />
            </button>
          )}
        </label>

        <div className="filter-row">
          <label className="select-wrap">
            <SlidersHorizontal size={14} />
            <select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter by status">
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <label className="select-wrap">
            <select
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              aria-label="Filter by language"
            >
              {LANGUAGE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <button type="button" className="button button-ghost button-small" onClick={downloadCsv}>
            <ArrowDownToLine size={14} /> Export
          </button>
        </div>
      </div>

      {activeFilters > 0 && (
        <div className="active-filters">
          <span>{activeFilters} filter{activeFilters > 1 ? "s" : ""} on</span>
          {passenger && passengerName && (
            <button type="button" onClick={() => setPassenger("")} className="filter-chip">
              {passengerName} <X size={12} />
            </button>
          )}
          {status !== "all" && (
            <button type="button" onClick={() => setStatus("all")} className="filter-chip">
              {STATUS_OPTIONS.find((option) => option.value === status)?.label} <X size={12} />
            </button>
          )}
          {language !== "all" && (
            <button type="button" onClick={() => setLanguage("all")} className="filter-chip">
              {LANGUAGE_OPTIONS.find((option) => option.value === language)?.label} <X size={12} />
            </button>
          )}
          <button type="button" onClick={clearFilters} className="text-button">
            Clear all
          </button>
        </div>
      )}

      <div className="data-table call-table">
        <div className="data-row data-head">
          <span>Passenger</span>
          <span>Journey</span>
          <span>Language</span>
          <span>Status</span>
          <span>Rating</span>
          <span>Duration</span>
          <span>Started</span>
          <span />
        </div>

        {filtered.map((call) => (
          <Link href={`/calls/${call.id}`} className="data-row call-data-row" key={call.id}>
            <span className="person-cell">
              <span className="avatar">{call.passenger?.initials ?? "?"}</span>
              <span>
                <strong>{call.passenger?.name ?? "Passenger"}</strong>
                <small>{call.passenger?.phone_masked}</small>
              </span>
            </span>
            <span className="journey-cell">
              <strong>{call.journey?.route ?? "Journey"}</strong>
              <small>
                <MapPin size={11} /> {call.journey?.service_name}
              </small>
            </span>
            <span>
              <Badge tone="neutral">{call.language_label}</Badge>
            </span>
            <span>
              <StatusBadge status={call.status} label={call.status_label} dot />
            </span>
            <span className="rating-cell">
              {call.rating ? (
                <>
                  <strong>{call.rating}.0</strong>
                  <RatingStars rating={call.rating} size={12} />
                </>
              ) : (
                <span className="muted-copy">—</span>
              )}
            </span>
            <span className="mono-cell">{call.duration_label}</span>
            <span className="time-cell">{formatDateTime(call.started_at)}</span>
            <span className="row-arrow">
              <ChevronRight size={16} />
            </span>
          </Link>
        ))}
      </div>

      {filtered.length === 0 && (
        <EmptyState
          icon={<Search size={24} />}
          title="No calls match those filters"
          description="Try another status, language or search term."
          action={
            <button type="button" className="button button-ghost button-small" onClick={clearFilters}>
              Clear filters
            </button>
          }
        />
      )}

      <div className="table-footer">
        <span>
          Showing {filtered.length} of {calls.length} calls
        </span>
        <span>Times displayed in IST</span>
      </div>
    </section>
  );
}
