"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { IndianRupee, PauseCircle, PlayCircle, Radio, Server, Wallet } from "lucide-react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/ui/button";
import { clientFetch } from "@/lib/api";
import type { CallControlStatus, OpsCallBudget, WorkerHealth } from "@/lib/ops";
import styles from "./ops.module.css";

export function CallControlPanel({
  control,
  worker,
  budget,
}: {
  control: CallControlStatus;
  worker: WorkerHealth;
  budget?: OpsCallBudget;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();
  const paused = control.calls_paused;
  const capMinutes = budget
    ? Math.max(1, Math.round(budget.per_call_cap_seconds / 60))
    : null;
  const budgetLabel =
    budget && budget.remaining_inr !== null
      ? budget.remaining_minutes !== null
        ? `₹${Math.round(budget.remaining_inr)} left · ≈${budget.remaining_minutes} min`
        : `₹${Math.round(budget.remaining_inr)} left`
      : null;
  const budgetTone =
    !budget || budget.remaining_inr === null
      ? "neutral"
      : budget.remaining_inr <= 0 ||
          (budget.calls_left !== null && budget.calls_left < 1)
        ? "danger"
        : budget.calls_left !== null && budget.calls_left < 3
          ? "warning"
          : "success";
  const budgetTitle =
    !budget
      ? ""
      : budget.wallet_usd !== null
        ? `$${budget.wallet_usd.toFixed(2)} wallet (₹${budget.wallet_inr?.toFixed(0)}) · ₹${budget.spent_inr.toFixed(2)} spent across ${budget.calls_completed} call${budget.calls_completed === 1 ? "" : "s"} · ${budget.talked_minutes} min talked · ${capMinutes} min cap per call`
        : budget.configured_inr === null
          ? "No wallet or budget available yet."
          : `₹${budget.spent_inr.toFixed(2)} of ₹${budget.configured_inr.toFixed(2)} used across ${budget.calls_completed} call${budget.calls_completed === 1 ? "" : "s"} · ${budget.talked_minutes} min talked · ${capMinutes} min cap per call`;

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
            : `The worker dials scheduled calls and Call now requests${
                capMinutes ? ` · ${capMinutes} min cap per call` : ""
              }.`}
        </span>
      </div>
      <div className={styles.pilotStripActions}>
        {budgetLabel ? (
          <span title={budgetTitle}>
            <Badge tone={budgetTone}>
              <IndianRupee size={11} /> {budgetLabel}
            </Badge>
          </span>
        ) : null}
        {budget && budget.spent_inr > 0 ? (
          <span
            title={`₹${budget.spent_inr.toFixed(2)} across ${budget.calls_completed} completed call${budget.calls_completed === 1 ? "" : "s"} · ${budget.talked_minutes} min talked`}
          >
            <Badge tone="neutral">
              <Wallet size={11} /> ₹{budget.spent_inr.toFixed(2)} spent
            </Badge>
          </span>
        ) : null}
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
