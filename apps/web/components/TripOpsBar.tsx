"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { History, RotateCcw } from "lucide-react";

import { Panel } from "@/components/Panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import styles from "@/components/ops.module.css";
import { clientFetch } from "@/lib/api";
import type {
  OpsStopUndoResult,
  OpsTripStatusUpdateResult,
  TripStatus,
} from "@/lib/ops";

const STATUS_OPTIONS: { value: TripStatus; label: string }[] = [
  { value: "scheduled", label: "Scheduled" },
  { value: "in_progress", label: "In progress" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
];

export function TripOpsBar({
  tripId,
  status,
  lastMarked,
}: {
  tripId: string;
  status: TripStatus;
  lastMarked: { id: string; name: string } | null;
}) {
  const router = useRouter();
  const [nextStatus, setNextStatus] = useState<TripStatus>(status);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<"status" | "undo" | null>(null);
  const [confirmUndo, setConfirmUndo] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setNextStatus(status);
  }, [status]);

  async function saveStatus(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy("status");
    setMessage(null);
    setError(null);
    try {
      const result = await clientFetch<OpsTripStatusUpdateResult>(
        `/trips/${tripId}/status`,
        {
          method: "PATCH",
          body: JSON.stringify({
            status: nextStatus,
            note: note.trim() || null,
          }),
        },
      );
      setMessage(result.message);
      setNote("");
      router.refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update the trip.");
    } finally {
      setBusy(null);
    }
  }

  async function undoArrival() {
    if (!lastMarked || busy) return;
    setBusy("undo");
    setMessage(null);
    setError(null);
    try {
      const result = await clientFetch<OpsStopUndoResult>(
        `/trips/${tripId}/stops/${lastMarked.id}/undo-arrival`,
        { method: "POST" },
      );
      setMessage(result.message);
      setConfirmUndo(false);
      router.refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not undo the arrival.");
      setConfirmUndo(false);
    } finally {
      setBusy(null);
    }
  }

  return (
    <Panel>
      <div className={styles.panelHead}>
        <div>
          <h2 className={styles.panelTitle}>Trip controls</h2>
          <p className={styles.panelSubtitle}>
            Change the trip state or undo the last stop marked by the conductor.
            Every change is written to the activity log.
          </p>
        </div>
        <Link href={`/trips/${tripId}/log`} className="text-link">
          <History size={13} /> Activity log
        </Link>
      </div>

      <form className={styles.tripOpsBar} onSubmit={saveStatus}>
        <div className={`${styles.field} ${styles.tripOpsStatus}`}>
          <Label htmlFor="trip-status">Trip status</Label>
          <select
            id="trip-status"
            className={styles.tableSelect}
            value={nextStatus}
            onChange={(event) => setNextStatus(event.target.value as TripStatus)}
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div className={`${styles.field} ${styles.tripOpsNote}`}>
          <Label htmlFor="trip-status-note">Note (optional)</Label>
          <Input
            id="trip-status-note"
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder="Why is the status changing?"
            maxLength={200}
          />
        </div>
        <div className={styles.tripOpsActions}>
          <Button type="submit" size="sm" disabled={Boolean(busy)}>
            {busy === "status" ? "Saving…" : "Save status"}
          </Button>
          {lastMarked ? (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                setConfirmUndo(true);
                setMessage(null);
                setError(null);
              }}
              disabled={Boolean(busy)}
            >
              <RotateCcw size={13} />
              {busy === "undo" ? "Undoing…" : `Undo ${lastMarked.name}`}
            </Button>
          ) : null}
        </div>
      </form>

      {confirmUndo && lastMarked ? (
        <div className={styles.tripOpsConfirm} role="group" aria-label="Confirm undo arrival">
          <span>
            Undo the arrival at <strong>{lastMarked.name}</strong>? Any queued calls
            for this stop will be cancelled. A call that already connected blocks
            the undo.
          </span>
          <div className={styles.tripOpsConfirmActions}>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => setConfirmUndo(false)}
              disabled={Boolean(busy)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              size="sm"
              onClick={() => void undoArrival()}
              disabled={Boolean(busy)}
            >
              {busy === "undo" ? "Undoing…" : "Yes, undo"}
            </Button>
          </div>
        </div>
      ) : null}

      {message ? (
        <p className={styles.tripOpsMessage} role="status">
          {message}
        </p>
      ) : null}
      {error ? (
        <div className={styles.inlineError} role="alert">
          {error}
        </div>
      ) : null}
    </Panel>
  );
}
