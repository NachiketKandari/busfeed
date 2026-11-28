"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Check, CheckCheck } from "lucide-react";

import { Badge } from "@/components/Badge";
import { clientFetch } from "@/lib/api";
import type { AlertStatus, OpsAlert } from "@/lib/ops";
import styles from "./ops.module.css";

export function AlertActions({
  alertId,
  status,
  compact = false,
}: {
  alertId: string;
  status: AlertStatus;
  compact?: boolean;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (status === "resolved") {
    return (
      <Badge tone="success" dot>
        Resolved
      </Badge>
    );
  }

  async function act(action: "acknowledge" | "resolve") {
    setBusy(action);
    setError(null);
    try {
      await clientFetch<OpsAlert>(`/alerts/${alertId}/${action}`, {
        method: "POST",
        body: JSON.stringify({ actor: "Ops Lead" }),
      });
      router.refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update the alert.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className={styles.alertActions}>
      {status === "open" && (
        <button
          type="button"
          className={`button ${compact ? "button-small" : ""} button-ghost`}
          onClick={() => act("acknowledge")}
          disabled={busy !== null}
        >
          <Check size={13} />
          {busy === "acknowledge" ? "Saving…" : "Acknowledge"}
        </button>
      )}
      <button
        type="button"
        className={`button ${compact ? "button-small" : ""} button-primary`}
        onClick={() => act("resolve")}
        disabled={busy !== null}
      >
        <CheckCheck size={13} />
        {busy === "resolve" ? "Saving…" : "Resolve"}
      </button>
      {error && <span className={styles.inlineError}>{error}</span>}
    </div>
  );
}
