"use client";

import Link from "next/link";
import { useDeferredValue, useMemo, useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  ChevronRight,
  MapPin,
  PhoneCall,
  Search,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";

import { Badge, StatusBadge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { RatingStars } from "@/components/RatingStars";
import { formatDateTime } from "@/lib/format";
import type { JourneyItem } from "@/lib/types";

const FILTERS = [
  { value: "all", label: "All completed" },
  { value: "ready", label: "Ready to call" },
  { value: "called", label: "Called" },
  { value: "attention", label: "Needs attention" },
];

export function JourneysExplorer({ journeys }: { journeys: JourneyItem[] }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const deferredQuery = useDeferredValue(query);

  const filtered = useMemo(() => {
    const needle = deferredQuery.trim().toLowerCase();
    return journeys.filter((journey) => {
      if (filter === "ready" && !(journey.eligible && !journey.last_call)) return false;
      if (filter === "called" && !journey.last_call) return false;
      if (
        filter === "attention" &&
        !(journey.eligible && (!journey.last_call || ["no_answer", "failed", "declined"].includes(journey.last_call.status)))
      ) {
        return false;
      }
      if (!needle) return true;
      return [journey.route, journey.passenger.name, journey.service_name, journey.bus_number]
        .join(" ")
        .toLowerCase()
        .includes(needle);
    });
  }, [deferredQuery, filter, journeys]);

  return (
    <section className="card explorer-card">
      <div className="explorer-toolbar">
        <label className="search-box">
          <Search size={16} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search journey, passenger or bus…"
            aria-label="Search journeys"
          />
          {query && (
            <button type="button" onClick={() => setQuery("")} aria-label="Clear search" className="search-clear">
              <X size={14} />
            </button>
          )}
        </label>
        <div className="segmented-control" role="group" aria-label="Filter journeys">
          {FILTERS.map((option) => (
            <button
              key={option.value}
              type="button"
              className={filter === option.value ? "active" : ""}
              aria-pressed={filter === option.value}
              onClick={() => setFilter(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <div className="data-table journey-table">
        <div className="data-row data-head">
          <span>Journey</span>
          <span>Passenger</span>
          <span>Completed</span>
          <span>Delay</span>
          <span>Consent</span>
          <span>Call status</span>
          <span />
        </div>

        {filtered.map((journey) => {
          const call = journey.last_call;
          const canCall = journey.eligible;
          return (
            <div className="data-row journey-data-row" key={journey.id}>
              <span className="journey-main">
                <span className="journey-route">
                  <MapPin size={14} /> {journey.route}
                </span>
                <small>
                  {journey.service_name} · {journey.bus_number} · Seat {journey.seat}
                </small>
              </span>
              <span className="person-cell">
                <span className="avatar avatar-soft">{journey.passenger.initials}</span>
                <span>
                  <strong>{journey.passenger.name}</strong>
                  <small>{journey.passenger.preferred_language_label}</small>
                </span>
              </span>
              <span className="time-cell">
                <CalendarDays size={12} /> {formatDateTime(journey.completed_at)}
              </span>
              <span>
                {journey.delay_minutes > 0 ? (
                  <Badge tone={journey.delay_minutes >= 25 ? "danger" : "warning"}>+{journey.delay_minutes}m</Badge>
                ) : (
                  <span className="muted-copy">On time</span>
                )}
              </span>
              <span>
                <StatusBadge status={journey.passenger.consent_status} label={journey.passenger.consent_label} dot />
              </span>
              <span className="call-cell">
                {call ? (
                  <span className="call-status-line">
                    <StatusBadge status={call.status} label={call.status_label} dot />
                    {call.rating && <RatingStars rating={call.rating} size={12} />}
                  </span>
                ) : canCall ? (
                  <span className="soft-chip">
                    <Sparkles size={12} /> Ready
                  </span>
                ) : (
                  <span className="muted-copy">Not eligible</span>
                )}
              </span>
              <span className="row-action">
                {call ? (
                  <Link href={`/calls/${call.id}`} className="row-link">
                    View <ChevronRight size={14} />
                  </Link>
                ) : canCall ? (
                  <Link href={`/simulator?journey=${journey.id}`} className="row-link row-link-primary">
                    Test call <PhoneCall size={13} />
                  </Link>
                ) : (
                  <span className="row-link disabled">No consent</span>
                )}
              </span>
            </div>
          );
        })}
      </div>

      {filtered.length === 0 && (
        <EmptyState
          icon={<PhoneCall size={24} />}
          title="No journeys in this view"
          description="Try a different filter or search term."
        />
      )}

      <div className="table-footer">
        <span>Showing {filtered.length} completed journeys</span>
        <span>
          <ShieldCheck size={13} /> Consent and opt-outs are enforced before dialling
        </span>
      </div>
    </section>
  );
}
