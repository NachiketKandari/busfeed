"use client";

import { useMemo, useState } from "react";

import { SelectField } from "@/components/SelectField";
import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";
import { formatDateTime } from "@/lib/format";
import type { OpsAuditEvent } from "@/lib/ops";

const ACTION_LABELS: Record<string, string> = {
  "trip.created": "Trip scheduled",
  "trip.status_changed": "Status changed",
  "stop.arrival": "Stop reached",
  "stop.arrival_undone": "Arrival undone",
  "stop.departure": "Stop departed",
  "stop.exception": "Exception recorded",
  "manifest.rider_added": "Rider added",
  "call.queued": "Call queued",
  "alert.created": "Alert raised",
  "alert.acknowledged": "Alert acknowledged",
};

function actionLabel(action: string): string {
  return ACTION_LABELS[action] ?? action;
}

function detailValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return JSON.stringify(value);
}

export function AuditLogTable({ events }: { events: OpsAuditEvent[] }) {
  const [action, setAction] = useState("all");
  const [query, setQuery] = useState("");

  const actions = useMemo(
    () => [...new Set(events.map((event) => event.action))].sort(),
    [events],
  );
  const actionOptions = [
    { value: "all", label: "All actions" },
    ...actions.map((value) => ({ value, label: actionLabel(value) })),
  ];

  const filtered = events.filter((event) => {
    if (action !== "all" && event.action !== action) return false;
    const needle = query.trim().toLowerCase();
    if (!needle) return true;
    return (
      event.summary.toLowerCase().includes(needle) ||
      event.actor.toLowerCase().includes(needle) ||
      event.action.toLowerCase().includes(needle)
    );
  });

  return (
    <>
      <div className={styles.auditToolbar}>
        <div className={styles.field}>
          <label htmlFor="audit-action">Action</label>
          <SelectField
            id="audit-action"
            value={action}
            options={actionOptions}
            onValueChange={setAction}
            className="w-[190px]"
          />
        </div>
        <div className={`${styles.field} ${styles.auditSearch}`}>
          <label htmlFor="audit-search">Search</label>
          <Input
            id="audit-search"
            className="h-8 !text-[11px]"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Summary, actor or action"
          />
        </div>
        <span className={styles.auditCount}>
          {filtered.length} of {events.length} entries
        </span>
      </div>

      {filtered.length === 0 ? (
        <p className={styles.tableEmpty}>No activity matches these filters.</p>
      ) : (
        <div className={styles.scrollX}>
          <table className={styles.auditTable}>
            <thead>
              <tr>
                <th scope="col">When</th>
                <th scope="col">Action</th>
                <th scope="col">Detail</th>
                <th scope="col">By</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((event) => (
                <tr key={event.id}>
                  <td className={styles.auditWhen}>
                    {formatDateTime(event.created_at)}
                  </td>
                  <td>
                    <span className={styles.auditAction}>
                      {actionLabel(event.action)}
                    </span>
                  </td>
                  <td>
                    <strong className={styles.auditSummary}>{event.summary}</strong>
                    {event.details ? (
                      <span className={styles.auditDetails}>
                        {Object.entries(event.details)
                          .filter(([, value]) => value !== null && value !== undefined)
                          .map(([key, value]) => (
                            <span key={key}>
                              {key}: {detailValue(value)}
                            </span>
                          ))}
                      </span>
                    ) : null}
                  </td>
                  <td className={styles.auditActor}>{event.actor}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
