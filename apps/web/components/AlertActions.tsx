"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Check, CheckCheck } from "lucide-react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/ui/button";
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
  const [isPending, startTransition] = useTransition();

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
      startTransition(() => router.refresh());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update the alert.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className={styles.alertActions}>
      {status === "open" && (
        <Button
          type="button"
          size={compact ? "sm" : "default"}
          variant="ghost"
          onClick={() => act("acknowledge")}
          disabled={busy !== null || isPending}
          aria-busy={busy === "acknowledge" || isPending}
        >
          <Check size={13} />
          {busy === "acknowledge" ? "Saving…" : isPending ? "Refreshing…" : "Acknowledge"}
        </Button>
      )}
      <Button
        type="button"
        size={compact ? "sm" : "default"}
        onClick={() => act("resolve")}
        disabled={busy !== null || isPending}
        aria-busy={busy === "resolve" || isPending}
      >
        <CheckCheck size={13} />
        {busy === "resolve" ? "Saving…" : isPending ? "Refreshing…" : "Resolve"}
      </Button>
      {error && (
        <span className={styles.inlineError} role="alert">
          {error}
        </span>
      )}
    </div>
  );
}
