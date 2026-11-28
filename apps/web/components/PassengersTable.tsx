"use client";

import Link from "next/link";
import { useDeferredValue, useMemo, useState } from "react";
import { ArrowRight, Globe2, Search, ShieldCheck, Users, X } from "lucide-react";

import { Badge, StatusBadge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { RatingStars } from "@/components/RatingStars";
import { formatDateTime } from "@/lib/format";
import type { PassengerListItem } from "@/lib/types";

const CONSENT_FILTERS = [
  { value: "all", label: "Everyone" },
  { value: "granted", label: "Consented" },
  { value: "pending", label: "Pending" },
  { value: "opted_out", label: "Opted out" },
];

export function PassengersTable({ passengers }: { passengers: PassengerListItem[] }) {
  const [query, setQuery] = useState("");
  const [consent, setConsent] = useState("all");
  const deferredQuery = useDeferredValue(query);

  const filtered = useMemo(() => {
    const needle = deferredQuery.trim().toLowerCase();
    return passengers.filter((passenger) => {
      if (consent !== "all" && passenger.consent_status !== consent) return false;
      if (!needle) return true;
      return [passenger.name, passenger.phone_masked, passenger.preferred_language_label]
        .join(" ")
        .toLowerCase()
        .includes(needle);
    });
  }, [consent, deferredQuery, passengers]);

  return (
    <section className="card explorer-card">
      <div className="explorer-toolbar">
        <label className="search-box">
          <Search size={16} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search a passenger…"
            aria-label="Search passengers"
          />
          {query && (
            <button type="button" onClick={() => setQuery("")} aria-label="Clear search" className="search-clear">
              <X size={14} />
            </button>
          )}
        </label>
        <div className="segmented-control" role="group" aria-label="Filter by consent">
          {CONSENT_FILTERS.map((option) => (
            <button
              key={option.value}
              type="button"
              className={consent === option.value ? "active" : ""}
              aria-pressed={consent === option.value}
              onClick={() => setConsent(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <div className="data-table passenger-table">
        <div className="data-row data-head">
          <span>Passenger</span>
          <span>Language</span>
          <span>Consent</span>
          <span>Journeys</span>
          <span>Calls</span>
          <span>Avg rating</span>
          <span>Last journey</span>
          <span />
        </div>

        {filtered.map((passenger) => (
          <div className="data-row passenger-data-row" key={passenger.id}>
            <span className="person-cell">
              <span className="avatar avatar-warm">{passenger.initials}</span>
              <span>
                <strong>{passenger.name}</strong>
                <small>{passenger.phone_masked}</small>
              </span>
            </span>
            <span>
              <Badge tone="neutral">
                <Globe2 size={11} /> {passenger.preferred_language_label}
              </Badge>
            </span>
            <span>
              <StatusBadge status={passenger.consent_status} label={passenger.consent_label} dot />
            </span>
            <span className="mono-cell">{passenger.total_journeys}</span>
            <span className="mono-cell">
              {passenger.calls_completed}<small className="inline-muted"> / {passenger.calls_attempted}</small>
            </span>
            <span className="rating-cell">
              {passenger.avg_rating ? (
                <>
                  <strong>{passenger.avg_rating.toFixed(1)}</strong>
                  <RatingStars rating={passenger.avg_rating} size={12} />
                </>
              ) : (
                <span className="muted-copy">—</span>
              )}
            </span>
            <span className="time-cell">{formatDateTime(passenger.last_journey_at)}</span>
            <span className="row-action">
              <Link href={`/calls?passenger=${passenger.id}`} className="row-link">
                View calls <ArrowRight size={13} />
              </Link>
            </span>
          </div>
        ))}
      </div>

      {filtered.length === 0 && (
        <EmptyState
          icon={<Users size={24} />}
          title="No passengers match"
          description="Try a different consent status or search term."
          action={
            <button
              type="button"
              className="button button-ghost button-small"
              onClick={() => {
                setQuery("");
                setConsent("all");
              }}
            >
              Clear filters
            </button>
          }
        />
      )}

      <div className="table-footer">
        <span>Showing {filtered.length} of {passengers.length} passengers</span>
        <span>
          <ShieldCheck size={13} /> Opt-outs are suppressed before dialling
        </span>
      </div>
    </section>
  );
}
