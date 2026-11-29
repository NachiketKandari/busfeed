"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { PauseCircle, PlayCircle, Radio, Server } from "lucide-react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/ui/button";
import { clientFetch } from "@/lib/api";
import type { PilotStatus, WorkerHealth } from "@/lib/ops";
import styles from "./ops.module.css";

export function PilotStrip({
  pilot,
  worker,
}: {
  pilot: PilotStatus;
  worker: WorkerHealth;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();
  const paused = pilot.calls_paused;

  async function toggle() {
    setBusy(true);
    setError(null);
    try {
      if (paused) {
        await clientFetch<PilotStatus>("/pilot/resume", { method: "POST" });
      } else {
        await clientFetch<PilotStatus>("/pilot/pause", {
          method: "POST",
          body: JSON.stringify({ reason: "Paused from the ops workspace" }),
        });
      }
      window.dispatchEvent(new Event("busfeed:pilot-changed"));
      startTransition(() => router.refresh());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update the pilot.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className={`${styles.pilotStrip} ${
        paused ? styles.pilotStripPaused : styles.pilotStripLive
      }`}
    >
      <span className={`live-dot ${paused ? "amber" : ""}`} />
      <div className={styles.pilotStripCopy}>
        <strong>{paused ? "Calls are paused" : "Calls are live"}</strong>
        <span>
          {paused
            ? pilot.reason || "No calls will be dialled until the pilot resumes."
            : `${pilot.allowlist_entries} allowlisted tester${
                pilot.allowlist_entries === 1 ? "" : "s"
              } · ${pilot.live_testers} live tester${
                pilot.live_testers === 1 ? "" : "s"
              } in the manifest`}
        </span>
      </div>
      <div className={styles.pilotStripActions}>
        <Badge tone={worker.ready ? "success" : "warning"} dot>
          <Server size={11} /> Worker {worker.ready ? "ready" : worker.status}
        </Badge>
        <Badge tone={paused ? "warning" : "success"} dot>
          <Radio size={11} /> {paused ? "Paused" : "Live"}
        </Badge>
        <Button
          type="button"
          size="sm"
          variant={paused ? "default" : "ghost"}
          onClick={toggle}
          disabled={busy || isPending}
          aria-busy={busy || isPending}
        >
          {paused ? <PlayCircle size={14} /> : <PauseCircle size={14} />}
          {busy ? "Updating…" : isPending ? "Refreshing…" : paused ? "Resume calls" : "Pause calls"}
        </Button>
      </div>
      {error && (
        <div className={styles.pilotError} role="alert">
          {error}
        </div>
      )}
    </div>
  );
}
