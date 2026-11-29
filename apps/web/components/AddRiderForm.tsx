"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { PhoneCall, UserPlus } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import styles from "@/components/ops.module.css";
import { clientFetch } from "@/lib/api";
import { LANGUAGE_LABELS } from "@/lib/ops";
import type { OpsCallNowResult, OpsManifestCreateResult } from "@/lib/ops";
import type { Language } from "@/lib/types";

type StopOption = { id: string; name: string };

export function AddRiderForm({
  tripId,
  stops,
  defaultStopId,
  disabled = false,
}: {
  tripId: string;
  stops: StopOption[];
  defaultStopId: string;
  disabled?: boolean;
}) {
  const router = useRouter();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [seat, setSeat] = useState("");
  const [destination, setDestination] = useState(defaultStopId);
  const [language, setLanguage] = useState<Language>("hi");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState<"add" | "call" | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (disabled) {
    return (
      <p className={styles.tableEmpty}>
        This trip is closed. Add riders to an open trip to place calls.
      </p>
    );
  }

  const canSubmit =
    Boolean(name.trim()) &&
    Boolean(phone.trim()) &&
    Boolean(destination) &&
    consent &&
    busy === null;

  async function submit(withCall: boolean) {
    if (!canSubmit) return;
    setBusy(withCall ? "call" : "add");
    setMessage(null);
    setError(null);

    try {
      const created = await clientFetch<OpsManifestCreateResult>(
        `/trips/${tripId}/manifest`,
        {
          method: "POST",
          body: JSON.stringify({
            name: name.trim(),
            phone: phone.trim(),
            seat: seat.trim() || undefined,
            destination_stop_id: destination,
            language,
            consent_confirmed: consent,
            actor: "Ops Lead",
          }),
        },
      );
      setMessage(created.message);

      if (withCall) {
        try {
          const result = await clientFetch<OpsCallNowResult>(
            `/trips/${tripId}/manifest/${created.row.manifest_passenger_id}/call-now`,
            { method: "POST" },
          );
          setMessage(result.message);
          setConsent(false);
        } catch (cause) {
          setConsent(false);
          setError(
            `Rider added, but the call was not queued: ${
              cause instanceof Error ? cause.message : "unknown error"
            }`,
          );
        }
      } else {
        setConsent(false);
      }

      setName("");
      setPhone("");
      setSeat("");
      router.refresh();
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Could not add the rider.",
      );
    } finally {
      setBusy(null);
    }
  }

  return (
    <form
      className={styles.riderForm}
      onSubmit={(event) => {
        event.preventDefault();
        void submit(false);
      }}
    >
      <div className={styles.riderFormHead}>
        <strong>
          <UserPlus size={13} /> Add a rider
        </strong>
        <span>
          New number, destination and language. Seat is assigned automatically
          unless you set one.
        </span>
      </div>

      <div className={styles.riderFormGrid}>
        <div className={styles.field}>
          <Label htmlFor="rider-name" className={styles.label}>
            Name
          </Label>
          <Input
            id="rider-name"
            className="h-8 text-xs"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Rider name"
            maxLength={160}
            autoComplete="off"
          />
        </div>

        <div className={styles.field}>
          <Label htmlFor="rider-phone" className={styles.label}>
            Phone
          </Label>
          <Input
            id="rider-phone"
            className="h-8 text-xs"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            placeholder="+919876543210"
            maxLength={32}
            inputMode="tel"
            autoComplete="off"
          />
        </div>

        <div className={styles.field}>
          <Label htmlFor="rider-seat" className={styles.label}>
            Seat
          </Label>
          <Input
            id="rider-seat"
            className="h-8 text-xs"
            value={seat}
            onChange={(event) => setSeat(event.target.value)}
            placeholder="Auto"
            maxLength={16}
            autoComplete="off"
          />
        </div>

        <div className={styles.field}>
          <Label htmlFor="rider-stop" className={styles.label}>
            Destination
          </Label>
          <select
            id="rider-stop"
            className={styles.tableSelect}
            value={destination}
            onChange={(event) => setDestination(event.target.value)}
          >
            {stops.map((stop) => (
              <option key={stop.id} value={stop.id}>
                {stop.name}
              </option>
            ))}
          </select>
        </div>

        <div className={styles.field}>
          <Label htmlFor="rider-language" className={styles.label}>
            Language
          </Label>
          <select
            id="rider-language"
            className={styles.tableSelect}
            value={language}
            onChange={(event) => setLanguage(event.target.value as Language)}
          >
            {Object.entries(LANGUAGE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className={styles.riderChecks}>
        <label className={styles.tableCheck}>
          <input
            type="checkbox"
            checked={consent}
            onChange={(event) => setConsent(event.target.checked)}
            required
          />
          Rider consented to a post-journey call
        </label>
      </div>

      <div className={styles.formActions}>
        <Button type="submit" size="sm" disabled={!canSubmit}>
          <UserPlus size={13} />
          {busy === "add" ? "Adding…" : "Add rider"}
        </Button>
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => void submit(true)}
          disabled={!canSubmit}
          title="Add the rider and put the call at the front of the queue."
        >
          <PhoneCall size={13} />
          {busy === "call" ? "Adding and calling…" : "Add & call now"}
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
    </form>
  );
}
