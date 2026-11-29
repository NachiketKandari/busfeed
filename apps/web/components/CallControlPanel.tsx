"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { PauseCircle, PlayCircle, Radio, Server } from "lucide-react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/ui/button";
import { clientFetch } from "@/lib/api";
import type { CallControlStatus, WorkerHealth } from "@/lib/ops";
import styles from "./ops.module.css";

export function CallControlPanel({
  control,
  worker,
}: {
  control: CallControlStatus;
  worker: WorkerHealth;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();
  const paused = control.calls_paused;

  async function toggle() {
    setBusy(true);
    setError(null);
    try {
      if (paused) {
        await clientFetch<CallControlStatus>("/call-controls/resume", {
          method: "POST",
        });
      } else {
        await clientFetch<CallControlStatus>("/call-controls/pause", {
          method: "POST",
          body: JSON.stringify({ reason: "Paused from the ops workspace" }),
        });
      }
      window.dispatchEvent(new Event("busfeed:controls-changed"));
      startTransition(() => router.refresh());
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Could not update call controls.",
      );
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
            ? control.reason || "No calls will be dialled until calls resume."
            : "The worker dials scheduled calls and Call now requests."}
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
          {busy
            ? "Updating…"
            : isPending
              ? "Refreshing…"
              : paused
                ? "Resume calls"
                : "Pause calls"}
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
