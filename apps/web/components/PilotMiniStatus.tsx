"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ChevronRight } from "lucide-react";

import { clientFetch } from "@/lib/api";
import type { HealthResponse, PilotStatus } from "@/lib/ops";

export function PilotMiniStatus() {
  const [pilot, setPilot] = useState<PilotStatus | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [nextPilot, nextHealth] = await Promise.all([
          clientFetch<PilotStatus>("/pilot/status"),
          clientFetch<HealthResponse>("/health"),
        ]);
        if (cancelled) return;
        setPilot(nextPilot);
        setHealth(nextHealth);
        setUnavailable(false);
      } catch {
        if (!cancelled) setUnavailable(true);
      }
    }

    function refresh() {
      void load();
    }

    window.addEventListener("busfeed:pilot-changed", refresh);
    void load();
    const timer = window.setInterval(load, 30_000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
      window.removeEventListener("busfeed:pilot-changed", refresh);
    };
  }, []);

  const paused = pilot?.calls_paused ?? false;
  const workerReady = health?.worker.ready ?? false;
  const status = unavailable
    ? "OFFLINE"
    : pilot === null
      ? "CHECKING"
      : paused
        ? "PAUSED"
        : "LIVE";

  return (
    <div className="sidebar-node">
      <div className="sidebar-node-head">
        <span className={`live-dot ${unavailable || pilot === null ? "muted" : paused ? "amber" : ""}`} />
        <span>Pilot status</span>
        <span className="node-status">{status}</span>
      </div>
      <p>
        {unavailable
          ? "The API is not responding. Check the local stack."
          : pilot
            ? `${paused ? "Calls paused" : "Calls live"} · Worker ${
                workerReady ? "ready" : (health?.worker.status ?? "unknown")
              } · ${pilot.allowlist_entries} allowlisted`
            : "Checking pilot status…"}
      </p>
      <Link href="/" className="sidebar-node-link">
        Open ops home <ChevronRight size={13} />
      </Link>
    </div>
  );
}
