"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bus,
  CheckCircle2,
  MapPin,
  PauseCircle,
  RefreshCw,
  Siren,
  Undo2,
  UserRound,
  Users,
  X,
} from "lucide-react";

import { BrandMark } from "@/components/BrandMark";
import { SelectField } from "@/components/SelectField";
import { VoiceAlertRecorder } from "@/components/VoiceAlertRecorder";
import { clientFetch } from "@/lib/api";
import { scrollToTop } from "@/lib/motion";
import type {
  AlertType,
  ArrivalResult,
  ConductorAlert,
  ConductorStop,
  ConductorTripListItem,
  ConductorTripView,
  ExceptionResult,
  ExceptionType,
  StopStatus,
  UndoArrivalResult,
} from "@/lib/conductor";
import styles from "./conductor.module.css";

const EXCEPTION_OPTIONS: { value: ExceptionType; label: string; hint: string }[] = [
  {
    value: "passenger_did_not_get_off",
    label: "Passenger did not get off",
    hint: "Rider stayed on the bus.",
  },
  {
    value: "stop_changed",
    label: "Stop changed or skipped",
    hint: "The stop moved or was not served.",
  },
  {
    value: "safety_medical",
    label: "Safety or medical",
    hint: "Raises an urgent alert.",
  },
  {
    value: "other",
    label: "Other",
    hint: "Anything else worth noting.",
  },
];

const ALERT_TYPE_OPTIONS = [
  { value: "operational", label: "Operational" },
  { value: "passenger", label: "Passenger" },
  { value: "safety", label: "Safety" },
  { value: "other", label: "Other" },
] as const;

type ConductorAlertKind = (typeof ALERT_TYPE_OPTIONS)[number]["value"];

function formatTime(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  });
}

function formatDate(value: string): string {
  return new Date(`${value}T00:00:00+05:30`).toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "Asia/Kolkata",
  });
}

function tripStatusLabel(value: ConductorTripView["status"]): string {
  if (value === "in_progress") return "In progress";
  if (value === "completed") return "Completed";
  if (value === "cancelled") return "Cancelled";
  return "Scheduled";
}

function stopStatusLabel(value: StopStatus, isLast = false): string {
  if (value === "arrived") return isLast ? "Arrived" : "Reached";
  if (value === "departed") return "Departed";
  return "Pending";
}

function stopTimingLabel(stop: ConductorStop, isLast: boolean): string {
  if (stop.status === "pending") {
    return `Scheduled ${formatTime(stop.scheduled_arrival_at)}`;
  }
  const time = formatTime(stop.actual_arrival_at ?? stop.scheduled_arrival_at);
  if (stop.status === "departed") return `Departed ${time}`;
  return `${isLast ? "Arrived" : "Reached"} ${time}`;
}

function exceptionLabel(value: ExceptionType): string {
  return EXCEPTION_OPTIONS.find((option) => option.value === value)?.label ?? value;
}

function alertTypeLabel(value: AlertType): string {
  if (value === "stop_mismatch") return "Stop mismatch";
  if (value === "safety") return "Safety";
  if (value === "operational") return "Operational";
  if (value === "passenger") return "Passenger";
  return "Other";
}

export function ConductorTrip({
  initialTrip,
  trips = [],
}: {
  initialTrip: ConductorTripView;
  trips?: ConductorTripListItem[];
}) {
  const router = useRouter();
  const [trip, setTrip] = useState(initialTrip);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [arrival, setArrival] = useState<ArrivalResult | null>(null);
  const [panel, setPanel] = useState<"exception" | "alert" | null>(null);
  const [undoCandidate, setUndoCandidate] = useState<{
    id: string;
    name: string;
    callsCompleted: number;
  } | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const sheetRef = useRef<HTMLElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const busyRef = useRef(busy);
  const lastTriggerRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    busyRef.current = busy;
  }, [busy]);

  useEffect(() => {
    if (!panel) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        if (!busyRef.current) {
          setPanel(null);
          window.requestAnimationFrame(() => lastTriggerRef.current?.focus());
        }
        return;
      }
      if (event.key !== "Tab") return;
      const focusable = sheetRef.current?.querySelectorAll<HTMLElement>(
        'button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable || focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [panel]);

  const [exceptionStopId, setExceptionStopId] = useState("");
  const [exceptionType, setExceptionType] = useState<ExceptionType>(
    "passenger_did_not_get_off",
  );
  const [exceptionNote, setExceptionNote] = useState("");

  const [alertStopId, setAlertStopId] = useState("");
  const [alertType, setAlertType] = useState<ConductorAlertKind>("operational");
  const [alertSeverity, setAlertSeverity] = useState<"warning" | "urgent">("warning");
  const [alertMessage, setAlertMessage] = useState("");

  const nextStop = trip.stops.find((stop) => stop.id === trip.next_stop_id) ?? null;
  const openAlerts = trip.alerts.filter((alert) => alert.status === "open").length;
  const markedStops = trip.stops.filter((stop) => stop.status !== "pending").length;
  const markedStopRows = [...trip.stops]
    .filter((stop) => stop.status !== "pending")
    .sort((left, right) => left.sequence - right.sequence);
  const lastMarkedStopId =
    markedStopRows.length > 0 ? markedStopRows[markedStopRows.length - 1].id : null;

  function fail(err: unknown) {
    setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
  }

  async function refreshTrip() {
    const next = await clientFetch<ConductorTripView>(`/conductor/trips/${trip.id}`);
    setTrip(next);
  }

  async function handleRefresh() {
    if (refreshing) return;
    setRefreshing(true);
    setError(null);
    setNotice(null);
    try {
      await refreshTrip();
      setNotice("Trip refreshed.");
    } catch (err) {
      fail(err);
    } finally {
      setRefreshing(false);
    }
  }

  async function markArrived(stopId: string) {
    if (busy) return;
    setBusy(`arrive:${stopId}`);
    setError(null);
    setNotice(null);
    setArrival(null);
    try {
      const result = await clientFetch<ArrivalResult>(
        `/conductor/trips/${trip.id}/stops/${stopId}/arrive`,
        { method: "POST" },
      );
      setTrip(result.trip);
      setArrival(result);
      setNotice(result.message);
      scrollToTop();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(null);
    }
  }

  async function undoArrival(stopId: string) {
    if (busy) return;
    setBusy(`undo:${stopId}`);
    setError(null);
    setNotice(null);
    setArrival(null);
    try {
      const result = await clientFetch<UndoArrivalResult>(
        `/conductor/trips/${trip.id}/stops/${stopId}/undo-arrival`,
        { method: "POST" },
      );
      setTrip(result.trip);
      setNotice(result.message);
      setUndoCandidate(null);
      scrollToTop();
    } catch (err) {
      fail(err);
      setUndoCandidate(null);
    } finally {
      setBusy(null);
    }
  }

  function openPanel(nextPanel: "exception" | "alert") {
    const defaultStop = trip.next_stop_id ?? trip.stops[0]?.id ?? "";
    setPanel(nextPanel);
    setError(null);
    setNotice(null);
    setArrival(null);
    if (nextPanel === "exception") {
      setExceptionStopId(defaultStop);
      setExceptionType("passenger_did_not_get_off");
      setExceptionNote("");
    } else {
      setAlertStopId(defaultStop);
      setAlertType("operational");
      setAlertSeverity("warning");
      setAlertMessage("");
    }
  }

  function restoreFocus() {
    window.requestAnimationFrame(() => lastTriggerRef.current?.focus());
  }

  function closePanel() {
    if (busy === "exception" || busy === "alert") return;
    setPanel(null);
    restoreFocus();
  }

  async function submitException(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!exceptionStopId) {
      setError("Choose a stop first.");
      return;
    }
    setBusy("exception");
    setError(null);
    setNotice(null);
    try {
      const result = await clientFetch<ExceptionResult>(
        `/conductor/trips/${trip.id}/stops/${exceptionStopId}/exceptions`,
        {
          method: "POST",
          body: JSON.stringify({
            exception_type: exceptionType,
            note: exceptionNote.trim() || null,
          }),
        },
      );
      setPanel(null);
      restoreFocus();
      setNotice(
        result.alert
          ? `${exceptionLabel(exceptionType)} recorded. An urgent safety alert was raised.`
          : `${exceptionLabel(exceptionType)} recorded.`,
      );
      await refreshTrip();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(null);
    }
  }

  async function submitAlert(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = alertMessage.trim();
    if (message.length < 3) {
      setError("Record or type a short alert first.");
      return;
    }
    setBusy("alert");
    setError(null);
    setNotice(null);
    try {
      const created = await clientFetch<ConductorAlert>(
        `/conductor/trips/${trip.id}/alerts`,
        {
          method: "POST",
          body: JSON.stringify({
            type: alertType,
            severity: alertType === "safety" ? "urgent" : alertSeverity,
            message,
            stop_id: alertStopId || null,
          }),
        },
      );
      setPanel(null);
      restoreFocus();
      setNotice(`${alertTypeLabel(created.type)} alert raised.`);
      await refreshTrip();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(null);
    }
  }

  async function acknowledge(alertId: string) {
    setBusy(`ack:${alertId}`);
    setError(null);
    setNotice(null);
    try {
      await clientFetch<ConductorAlert>(
        `/conductor/alerts/${alertId}/acknowledge`,
        {
          method: "POST",
          body: JSON.stringify({ acknowledged_by: "Conductor" }),
        },
      );
      setNotice("Alert acknowledged.");
      await refreshTrip();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(null);
    }
  }

  return (
    <main className={styles.page}>
      <div className={styles.shell} inert={panel ? true : undefined}>
        <header className={styles.topbar}>
          <BrandMark compact />
          <div className={styles.topbarRight}>
            <span className={styles.role}>Conductor</span>
            <button
              type="button"
              className={styles.iconButton}
              onClick={() => void handleRefresh()}
              disabled={refreshing}
              aria-label="Refresh trip"
              aria-busy={refreshing}
            >
              <RefreshCw size={16} className={refreshing ? "spin" : undefined} />
            </button>
            <Link href="/" className={styles.opsLink}>
              Ops view
            </Link>
          </div>
        </header>

        {trips.length > 1 && (
          <div className={styles.tripSwitcher}>
            <span className={styles.tripSwitcherLabel}>Trip &amp; conductor</span>
            <SelectField
              value={trip.id}
              options={trips.map((item) => ({
                value: item.id,
                label: `${item.conductor} · ${item.route} · ${item.bus_number}`,
              }))}
              onValueChange={(next) => {
                if (next && next !== trip.id) {
                  router.push(`/conductor/trips/${next}`);
                }
              }}
              ariaLabel="Select trip and conductor"
              size="sm"
            />
          </div>
        )}

        <section className={styles.tripCard}>
          <div className={styles.tripTop}>
            <div>
              <div className={styles.eyebrow}>
                {trip.service} · {formatDate(trip.service_date)}
              </div>
              <h1>{trip.route}</h1>
            </div>
            <span
              className={`${styles.tripStatus} ${
                trip.status === "in_progress"
                  ? styles.tripInProgress
                  : trip.status === "completed"
                    ? styles.tripCompleted
                    : trip.status === "cancelled"
                      ? styles.tripCancelled
                      : styles.tripScheduled
              }`}
            >
              {tripStatusLabel(trip.status)}
            </span>
          </div>
          <div className={styles.tripMeta}>
            <span>
              <Bus size={14} /> {trip.bus_number}
            </span>
            <span>
              <UserRound size={14} /> {trip.conductor}
            </span>
            <span>
              <Users size={14} /> {trip.manifest.total} rider
              {trip.manifest.total === 1 ? "" : "s"}
            </span>
          </div>
        </section>

        {trip.calls_paused && (
          <div className={styles.pausedBanner} role="status">
            <PauseCircle size={18} />
            <div>
              <strong>Calls are paused</strong>
              <span>Arrivals are recorded, but no calls will be queued.</span>
            </div>
          </div>
        )}

        {notice && (
          <div className={styles.notice} role="status" aria-live="polite">
            {notice}
          </div>
        )}
        {error && !panel && (
          <div className={styles.error} role="alert">
            {error}
          </div>
        )}

        {nextStop ? (
          <section className={styles.nextCard}>
            <div className={styles.nextTop}>
              <span>Next stop</span>
              <span>{formatTime(nextStop.scheduled_arrival_at)}</span>
            </div>
            <h2 className={styles.nextStopName}>{nextStop.name}</h2>
            <p className={styles.nextCopy}>
              {nextStop.passengers_destined} rider
              {nextStop.passengers_destined === 1 ? "" : "s"} destined here
            </p>
            <button
              type="button"
              className={styles.arriveButton}
              onClick={() => void markArrived(nextStop.id)}
              disabled={Boolean(busy)}
              aria-busy={busy === `arrive:${nextStop.id}`}
            >
              <MapPin size={20} />
              {busy === `arrive:${nextStop.id}`
                ? "Recording arrival…"
                : `Reached ${nextStop.name}`}
            </button>
          </section>
        ) : (
          <section className={styles.nextCard}>
            <h2 className={styles.nextStopName}>All stops marked</h2>
            <p className={styles.nextCopy}>No pending stops remain on this trip.</p>
          </section>
        )}

        {arrival && (
          <section
            className={`${styles.arrivalCard} ${
              arrival.jobs_created > 0 ? styles.arrivalSuccess : ""
            }`}
            aria-live="polite"
          >
            <CheckCircle2 size={21} />
            <div>
              <strong>
                {arrival.jobs_created > 0
                  ? `${arrival.jobs_created} call${arrival.jobs_created === 1 ? "" : "s"} queued`
                  : "Arrival recorded"}
              </strong>
              <span>{arrival.message}</span>
            </div>
          </section>
        )}

        <section className={styles.section}>
          <div className={styles.sectionHead}>
            <h2>Stops</h2>
            <span>
              {markedStops}/{trip.stops.length} marked
            </span>
          </div>
          <ol className={styles.stopList}>
            {trip.stops.map((stop, index) => {
              const isLast = index === trip.stops.length - 1;
              const statusClass =
                stop.status === "arrived"
                  ? styles.statusArrived
                  : stop.status === "departed"
                    ? styles.statusDeparted
                    : styles.statusPending;
              return (
                <li
                  key={stop.id}
                  className={`${styles.stopRow} ${stop.is_next ? styles.stopNext : ""} ${
                    stop.status === "departed" ? styles.stopDone : ""
                  }`}
                >
                  <span className={styles.stopDot} aria-hidden="true" />
                  <div className={styles.stopCopy}>
                    <div className={styles.stopTitle}>
                      <strong>{stop.name}</strong>
                      <span className={`${styles.statusChip} ${statusClass}`}>
                        {stopStatusLabel(stop.status, isLast)}
                      </span>
                    </div>
                    <div className={styles.stopMeta}>
                      <span>{stopTimingLabel(stop, isLast)}</span>
                      <span>
                        {stop.passengers_destined} rider
                        {stop.passengers_destined === 1 ? "" : "s"}
                      </span>
                      {stop.calls_queued > 0 && <span>{stop.calls_queued} queued</span>}
                      {stop.calls_completed > 0 && (
                        <span>{stop.calls_completed} completed</span>
                      )}
                      {stop.calls_failed > 0 && <span>{stop.calls_failed} failed</span>}
                    </div>
                    {stop.exceptions.length > 0 && (
                      <div className={styles.stopFlags}>
                        {stop.exceptions.map((event) => (
                          <span key={event.id}>{exceptionLabel(event.exception_type)}</span>
                        ))}
                      </div>
                    )}
                    {stop.id === lastMarkedStopId ? (
                      undoCandidate?.id === stop.id ? (
                        <div className={styles.undoConfirm} role="group">
                          <span>
                            {undoCandidate.callsCompleted > 0 ? (
                              <>
                                A call was already connected for{" "}
                                <strong>{undoCandidate.name}</strong>. Those riders
                                will not be called again, but the rest will be
                                queued when you mark the stop again. Undo anyway?
                              </>
                            ) : (
                              <>
                                Undo the arrival at{" "}
                                <strong>{undoCandidate.name}</strong>? Any queued
                                calls for this stop will be cancelled.
                              </>
                            )}
                          </span>
                          <div className={styles.undoConfirmActions}>
                            <button
                              type="button"
                              className={styles.undoConfirmNo}
                              onClick={() => setUndoCandidate(null)}
                              disabled={Boolean(busy)}
                            >
                              Cancel
                            </button>
                            <button
                              type="button"
                              className={styles.undoConfirmYes}
                              onClick={() => void undoArrival(stop.id)}
                              disabled={Boolean(busy)}
                              aria-busy={busy === `undo:${stop.id}`}
                            >
                              {busy === `undo:${stop.id}` ? "Undoing…" : "Yes, undo"}
                            </button>
                          </div>
                        </div>
                      ) : (
                        <button
                          type="button"
                          className={styles.undoStopButton}
                          onClick={() =>
                            setUndoCandidate({
                              id: stop.id,
                              name: stop.name,
                              callsCompleted: stop.calls_completed,
                            })
                          }
                          disabled={Boolean(busy)}
                        >
                          <Undo2 size={12} />
                          Undo this arrival
                        </button>
                      )
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ol>
        </section>

        {trip.alerts.length > 0 && (
          <section className={styles.section}>
            <div className={styles.sectionHead}>
              <h2>Alerts</h2>
              <span>{openAlerts} open</span>
            </div>
            <div className={styles.alertList}>
              {trip.alerts.map((alert) => (
                <article
                  key={alert.id}
                  className={`${styles.alertCard} ${
                    alert.severity === "urgent" ? styles.alertUrgent : ""
                  }`}
                >
                  <div className={styles.alertTop}>
                    <span className={styles.alertBadge}>{alertTypeLabel(alert.type)}</span>
                    <span
                      className={
                        alert.severity === "urgent" ? styles.urgentText : styles.warningText
                      }
                    >
                      {alert.severity === "urgent" ? "Urgent" : "Warning"}
                    </span>
                  </div>
                  <p>{alert.message}</p>
                  <div className={styles.alertMeta}>
                    {alert.stop_name && <span>{alert.stop_name}</span>}
                    {alert.passenger_name && (
                      <span>
                        {alert.passenger_name}
                        {alert.seat ? ` · ${alert.seat}` : ""}
                      </span>
                    )}
                    <span>{formatTime(alert.created_at)}</span>
                    {alert.still_onboard && (
                      <span className={styles.urgentText}>Still on board</span>
                    )}
                  </div>
                  <div className={styles.alertActions}>
                    {alert.status === "open" ? (
                      <button
                        type="button"
                        className={styles.ackButton}
                        onClick={() => void acknowledge(alert.id)}
                        disabled={Boolean(busy)}
                        aria-busy={busy === `ack:${alert.id}`}
                      >
                        {busy === `ack:${alert.id}` ? "Acknowledging…" : "Acknowledge"}
                      </button>
                    ) : (
                      <span className={styles.acked}>
                        Acknowledged
                        {alert.acknowledged_by ? ` by ${alert.acknowledged_by}` : ""}
                      </span>
                    )}
                  </div>
                </article>
              ))}
            </div>
          </section>
        )}

        {trip.exceptions.length > 0 && (
          <section className={styles.section}>
            <div className={styles.sectionHead}>
              <h2>Exceptions</h2>
              <span>{trip.exceptions.length}</span>
            </div>
            <ul className={styles.exceptionList}>
              {trip.exceptions.map((event) => (
                <li key={event.id}>
                  <div>
                    <strong>{exceptionLabel(event.exception_type)}</strong>
                    <span>
                      {event.stop_name} · {formatTime(event.created_at)}
                    </span>
                  </div>
                  {event.note && <p>{event.note}</p>}
                </li>
              ))}
            </ul>
          </section>
        )}

        {trip.alerts.length === 0 && trip.exceptions.length === 0 && (
          <p className={styles.clearState}>
            <CheckCircle2 size={14} /> No alerts or exceptions on this trip.
          </p>
        )}

        <div className={styles.bottomBar}>
          <button
            type="button"
            className={`${styles.secondaryButton} ${styles.exceptionButton}`}
            onClick={(event) => {
              lastTriggerRef.current = event.currentTarget;
              openPanel("exception");
            }}
            disabled={Boolean(busy)}
          >
            <AlertTriangle size={18} /> Add exception
          </button>
          <button
            type="button"
            className={`${styles.secondaryButton} ${styles.alertButton}`}
            onClick={(event) => {
              lastTriggerRef.current = event.currentTarget;
              openPanel("alert");
            }}
            disabled={Boolean(busy)}
          >
            <Siren size={18} /> Add alert
          </button>
        </div>
      </div>

      {panel && (
        <>
          <div className={styles.scrim} onClick={closePanel} aria-hidden="true" />
          <section
            ref={sheetRef}
            className={styles.sheet}
            role="dialog"
            aria-modal="true"
            aria-labelledby="conductor-sheet-title"
          >
            <div className={styles.sheetHead}>
              <div>
                <span
                  className={`${styles.eyebrow} ${
                    panel === "exception"
                      ? styles.eyebrowWarning
                      : styles.eyebrowDanger
                  }`}
                >
                  {panel === "exception" ? (
                    <AlertTriangle size={13} />
                  ) : (
                    <Siren size={13} />
                  )}
                  {panel === "exception" ? "Record an exception" : "Raise an alert"}
                </span>
                <h2 id="conductor-sheet-title">
                  {panel === "exception" ? "Exception details" : "Alert details"}
                </h2>
              </div>
              <button
                ref={closeRef}
                type="button"
                className={styles.closeButton}
                onClick={closePanel}
                disabled={busy === "exception" || busy === "alert"}
                aria-label="Close"
              >
                <X size={18} />
              </button>
            </div>

            {error && (
              <div className={styles.error} role="alert">
                {error}
              </div>
            )}

            {panel === "exception" ? (
              <form onSubmit={submitException} className={styles.form}>
                <div className={styles.field}>
                  <span className={styles.label}>Stop</span>
                  <SelectField
                    value={exceptionStopId}
                    options={trip.stops.map((stop) => ({
                      value: stop.id,
                      label: `${stop.sequence}. ${stop.name}`,
                    }))}
                    onValueChange={setExceptionStopId}
                    ariaLabel="Stop"
                  />
                </div>

                <fieldset className={styles.fieldset}>
                  <legend className={styles.label}>Exception type</legend>
                  <div className={styles.optionGrid}>
                    {EXCEPTION_OPTIONS.map((option) => (
                      <label
                        key={option.value}
                        className={`${styles.optionCard} ${
                          exceptionType === option.value ? styles.optionActive : ""
                        }`}
                      >
                        <input
                          type="radio"
                          name="exception_type"
                          value={option.value}
                          checked={exceptionType === option.value}
                          onChange={() => setExceptionType(option.value)}
                          className={styles.radioInput}
                        />
                        <strong>{option.label}</strong>
                        <span>{option.hint}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>

                <div className={styles.field}>
                  <span className={styles.label}>
                    Note <span className={styles.optional}>(optional)</span>
                  </span>
                  <VoiceAlertRecorder
                    value={exceptionNote}
                    onTranscript={setExceptionNote}
                    noun="note"
                    placeholder="Type the note (optional)"
                    emptyTitle="Tap the mic to add a note"
                    hint="Speak in Hindi, Marathi, Kannada or English. Optional."
                  />
                </div>

                <button
                  type="submit"
                  className={`${styles.submitButton} ${styles.submitWarning}`}
                  disabled={busy === "exception"}
                  aria-busy={busy === "exception"}
                >
                  {busy === "exception" ? "Saving…" : "Save exception"}
                </button>
              </form>
            ) : (
              <form onSubmit={submitAlert} className={styles.form}>
                <div className={styles.twoColumn}>
                  <div className={styles.field}>
                    <span className={styles.label}>Type</span>
                    <SelectField
                      value={alertType}
                      options={ALERT_TYPE_OPTIONS.map((option) => ({
                        value: option.value,
                        label: option.label,
                      }))}
                      onValueChange={(value) =>
                        setAlertType(value as ConductorAlertKind)
                      }
                      ariaLabel="Alert type"
                    />
                  </div>
                  <div className={styles.field}>
                    <span className={styles.label}>Severity</span>
                    <SelectField
                      value={alertType === "safety" ? "urgent" : alertSeverity}
                      options={[
                        { value: "warning", label: "Warning" },
                        { value: "urgent", label: "Urgent" },
                      ]}
                      onValueChange={(value) =>
                        setAlertSeverity(value as "warning" | "urgent")
                      }
                      disabled={alertType === "safety"}
                      ariaLabel="Alert severity"
                    />
                  </div>
                </div>
                {alertType === "safety" && (
                  <p className={styles.fieldHint}>Safety alerts are always urgent.</p>
                )}

                <div className={styles.field}>
                  <span className={styles.label}>
                    Related stop <span className={styles.optional}>(optional)</span>
                  </span>
                  <SelectField
                    value={alertStopId}
                    options={[
                      { value: "", label: "Whole trip" },
                      ...trip.stops.map((stop) => ({
                        value: stop.id,
                        label: `${stop.sequence}. ${stop.name}`,
                      })),
                    ]}
                    onValueChange={setAlertStopId}
                    ariaLabel="Related stop"
                  />
                </div>

                <div className={styles.field}>
                  <span className={styles.label}>Message</span>
                  <VoiceAlertRecorder
                    value={alertMessage}
                    onTranscript={setAlertMessage}
                    disabled={busy === "alert"}
                  />
                </div>

                <button
                  type="submit"
                  className={`${styles.submitButton} ${styles.submitDanger}`}
                  disabled={busy === "alert"}
                  aria-busy={busy === "alert"}
                >
                  {busy === "alert" ? "Raising…" : "Raise alert"}
                </button>
              </form>
            )}
          </section>
        </>
      )}
    </main>
  );
}
