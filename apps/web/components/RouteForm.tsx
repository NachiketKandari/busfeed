"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Plus, Route as RouteIcon, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import styles from "@/components/ops.module.css";
import { clientFetch } from "@/lib/api";
import type { RouteSummary } from "@/lib/ops";

type StopRow = { name: string; offset: string };

const STARTER: StopRow[] = [
  { name: "", offset: "0" },
  { name: "", offset: "60" },
];

export function RouteForm() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [serviceName, setServiceName] = useState("");
  const [stops, setStops] = useState<StopRow[]>(STARTER);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function updateStop(index: number, patch: Partial<StopRow>) {
    setStops((rows) =>
      rows.map((row, position) => (position === index ? { ...row, ...patch } : row)),
    );
  }

  const canSubmit =
    Boolean(code.trim()) &&
    Boolean(name.trim()) &&
    Boolean(origin.trim()) &&
    Boolean(destination.trim()) &&
    stops.length >= 2 &&
    stops.every((row) => row.name.trim()) &&
    !busy;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    setBusy(true);
    setError(null);
    try {
      await clientFetch<RouteSummary>("/routes", {
        method: "POST",
        body: JSON.stringify({
          code: code.trim(),
          name: name.trim(),
          origin: origin.trim(),
          destination: destination.trim(),
          service_name: serviceName.trim(),
          stops: stops.map((row) => ({
            name: row.name.trim(),
            offset_minutes: Number(row.offset) || 0,
          })),
        }),
      });
      router.refresh();
      setCode("");
      setName("");
      setOrigin("");
      setDestination("");
      setServiceName("");
      setStops(STARTER);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create the route.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className={styles.riderForm} onSubmit={submit}>
      <div className={styles.riderFormGrid}>
        <div className={styles.field}>
          <Label htmlFor="route-code">Route code</Label>
          <Input
            id="route-code"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            placeholder="PUNE-BOM-01"
            required
          />
        </div>
        <div className={styles.field}>
          <Label htmlFor="route-name">Route name</Label>
          <Input
            id="route-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Pune → Mumbai"
            required
          />
        </div>
        <div className={styles.field}>
          <Label htmlFor="route-origin">Origin</Label>
          <Input
            id="route-origin"
            value={origin}
            onChange={(event) => setOrigin(event.target.value)}
            placeholder="Pune"
            required
          />
        </div>
        <div className={styles.field}>
          <Label htmlFor="route-destination">Destination</Label>
          <Input
            id="route-destination"
            value={destination}
            onChange={(event) => setDestination(event.target.value)}
            placeholder="Mumbai"
            required
          />
        </div>
        <div className={styles.field}>
          <Label htmlFor="route-service">Service name</Label>
          <Input
            id="route-service"
            value={serviceName}
            onChange={(event) => setServiceName(event.target.value)}
            placeholder="Deccan Voyager"
          />
        </div>
      </div>

      <div className={styles.riderStops}>
        <span className={styles.riderStopsHead}>
          Stops, with minutes after departure
        </span>
        {stops.map((row, index) => (
          <div key={index} className={styles.riderStopRow}>
            <Input
              value={row.name}
              onChange={(event) => updateStop(index, { name: event.target.value })}
              placeholder={`Stop ${index + 1}`}
              aria-label={`Stop ${index + 1} name`}
              required
            />
            <Input
              type="number"
              min={0}
              value={row.offset}
              onChange={(event) => updateStop(index, { offset: event.target.value })}
              aria-label={`Stop ${index + 1} minutes after departure`}
              className="w-[110px]"
              required
            />
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() =>
                setStops((rows) => rows.filter((_, position) => position !== index))
              }
              disabled={stops.length <= 2}
              aria-label={`Remove stop ${index + 1}`}
            >
              <Trash2 size={13} />
            </Button>
          </div>
        ))}
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() =>
            setStops((rows) => [
              ...rows,
              { name: "", offset: String(Number(rows[rows.length - 1]?.offset) + 30 || 30) },
            ])
          }
        >
          <Plus size={13} /> Add stop
        </Button>
      </div>

      <div className={styles.formActions}>
        <Button type="submit" size="sm" disabled={!canSubmit}>
          <RouteIcon size={13} />
          {busy ? "Saving…" : "Create route"}
        </Button>
      </div>

      {error ? (
        <div className={styles.inlineError} role="alert">
          {error}
        </div>
      ) : null}
    </form>
  );
}
