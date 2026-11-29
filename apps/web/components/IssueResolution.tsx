"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { CheckCircle2, RotateCcw, UserRound } from "lucide-react";

import { IssueStatusBadge } from "@/components/OpsBadges";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { clientFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { IssueStatus, OpsIssueDetail } from "@/lib/ops";
import styles from "./ops.module.css";

type UpdateResponse = {
  issue: OpsIssueDetail;
  message: string;
};

export function IssueResolution({ issue }: { issue: OpsIssueDetail }) {
  const router = useRouter();
  const [owner, setOwner] = useState(issue.owner_name ?? "");
  const [note, setNote] = useState(
    issue.status === "resolved" ? (issue.resolution_note ?? "") : "",
  );
  const [status, setStatus] = useState<IssueStatus>(issue.status);
  const [resolvedAt, setResolvedAt] = useState(issue.resolved_at);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function patch(nextStatus: IssueStatus, withNote: boolean) {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const body: Record<string, unknown> = { status: nextStatus };
      if (owner.trim()) body.owner_name = owner.trim();
      if (withNote && note.trim()) body.resolution_note = note.trim();
      const result = await clientFetch<UpdateResponse>(`/issues/${issue.id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      setMessage(result.message);
      setStatus(result.issue.status);
      setOwner(result.issue.owner_name ?? "");
      setResolvedAt(result.issue.resolved_at);
      if (result.issue.status === "resolved") {
        setNote(result.issue.resolution_note ?? "");
      }
      router.refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save the issue.");
    } finally {
      setBusy(false);
    }
  }

  function resolve() {
    if (!owner.trim() || !note.trim()) {
      setError("Add an owner and an action note before resolving this issue.");
      return;
    }
    void patch("resolved", true);
  }

  if (status === "resolved") {
    return (
      <div className={styles.resolutionCard}>
        <div className={styles.resolvedSummary}>
          <strong>
            <CheckCircle2 size={13} /> Closed with an action note
          </strong>
          <p>{note || "No resolution note recorded."}</p>
          <span>
            {owner ? `Owner: ${owner}` : "Unassigned"}
            {resolvedAt ? ` · ${formatDateTime(resolvedAt)}` : ""}
          </span>
        </div>
        <div className={styles.formActions}>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => void patch("open", false)}
            disabled={busy}
          >
            <RotateCcw size={13} />
            {busy ? "Reopening…" : "Reopen issue"}
          </Button>
        </div>
        {message && (
          <div className={styles.inlineMessage} role="status" aria-live="polite">
            {message}
          </div>
        )}
        {error && (
          <div className={styles.inlineError} role="alert">
            {error}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className={styles.resolutionCard}>
      <div className={styles.formActions}>
        <IssueStatusBadge status={status} />
        <span className={styles.metaLabel}>
          Owner + action note required to close
        </span>
      </div>

      <div className={styles.field}>
        <Label htmlFor="issue-owner" className={styles.label}>
          Owner
        </Label>
        <div className={styles.ownerRow}>
          <Input
            id="issue-owner"
            className="h-8 flex-1 text-xs"
            value={owner}
            onChange={(event) => setOwner(event.target.value)}
            placeholder="Ops Lead"
            maxLength={160}
          />
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => setOwner("Ops Lead")}
          >
            <UserRound size={13} /> Assign to me
          </Button>
        </div>
      </div>

      <div className={styles.field}>
        <Label htmlFor="issue-note" className={styles.label}>
          Action note
        </Label>
        <Textarea
          id="issue-note"
          className="min-h-24 text-xs"
          value={note}
          onChange={(event) => setNote(event.target.value)}
          placeholder="What did you do, and what happens next?"
          maxLength={4000}
        />
      </div>

      <div className={styles.formActions}>
        <Button type="button" size="sm" onClick={resolve} disabled={busy}>
          <CheckCircle2 size={13} />
          {busy ? "Saving…" : "Resolve issue"}
        </Button>
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => void patch("in_review", true)}
          disabled={busy}
        >
          {status === "in_review" ? "Save owner / note" : "Move to in review"}
        </Button>
      </div>

      {message && (
        <div className={styles.inlineMessage} role="status" aria-live="polite">
          {message}
        </div>
      )}
      {error && (
        <div className={styles.inlineError} role="alert">
          {error}
        </div>
      )}
    </div>
  );
}
