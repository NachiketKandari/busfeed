"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { BusFront } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import styles from "@/components/ops.module.css";
import { clientFetch } from "@/lib/api";
import type { OpsTripDetail, RouteSummary } from "@/lib/ops";

export function NewTripForm({
  routes,
  today,
}: {
  routes: RouteSummary[];
  today: string;
}) {
  const router = useRouter();
  const [routeId, setRouteId] = useState(routes[0]?.id ?? "");
  const [serviceDate, setServiceDate] = useState(today);
  const [departure, setDeparture] = useState("07:30");
  const [busNumber, setBusNumber] = useState("");
  const [conductor, setConductor] = useState("");
  const [conductorPhone, setConductorPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (routes.length === 0) {
    return (
      <p className={styles.tableEmpty}>
        Create a route with its stops first, then schedule a bus on it.
      </p>
    );
  }

  const route = routes.find((row) => row.id === routeId);
  const canSubmit =
    Boolean(routeId) &&
    Boolean(serviceDate) &&
    Boolean(departure) &&
    Boolean(busNumber.trim()) &&
    Boolean(conductor.trim()) &&
    !busy;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    setBusy(true);
    setError(null);
    try {
      const trip = await clientFetch<OpsTripDetail>("/trips", {
        method: "POST",
        body: JSON.stringify({
          route_id: routeId,
          service_date: serviceDate,
          departure: `${departure}:00`,
          bus_number: busNumber.trim(),
          conductor_name: conductor.trim(),
          conductor_phone: conductorPhone.trim() || null,
        }),
      });
      router.push(`/trips/${trip.id}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create the trip.");
      setBusy(false);
    }
  }

  return (
    <form className={styles.riderForm} onSubmit={submit}>
      <div className={styles.riderFormGrid}>
        <div className={styles.field}>
          <Label htmlFor="trip-route">Route</Label>
          <select
            id="trip-route"
            className={styles.tableSelect}
            value={routeId}
            onChange={(event) => setRouteId(event.target.value)}
          >
            {routes.map((row) => (
              <option key={row.id} value={row.id}>
                {row.name} · {row.code}
              </option>
            ))}
          </select>
        </div>
        <div className={styles.field}>
          <Label htmlFor="trip-date">Service date</Label>
          <Input
            id="trip-date"
            type="date"
            value={serviceDate}
            onChange={(event) => setServiceDate(event.target.value)}
            required
          />
        </div>
        <div className={styles.field}>
          <Label htmlFor="trip-departure">Departure</Label>
          <Input
            id="trip-departure"
            type="time"
            value={departure}
            onChange={(event) => setDeparture(event.target.value)}
            required
          />
        </div>
        <div className={styles.field}>
          <Label htmlFor="trip-bus">Bus number</Label>
          <Input
            id="trip-bus"
            value={busNumber}
            onChange={(event) => setBusNumber(event.target.value)}
            placeholder="MH-12-PQ-4821"
            required
          />
        </div>
        <div className={styles.field}>
          <Label htmlFor="trip-conductor">Conductor</Label>
          <Input
            id="trip-conductor"
            value={conductor}
            onChange={(event) => setConductor(event.target.value)}
            placeholder="Suresh Pawar"
            required
          />
        </div>
        <div className={styles.field}>
          <Label htmlFor="trip-conductor-phone">Conductor phone (optional)</Label>
          <Input
            id="trip-conductor-phone"
            value={conductorPhone}
            onChange={(event) => setConductorPhone(event.target.value)}
            placeholder="+919876543210"
          />
        </div>
      </div>

      {route ? (
        <p className={styles.tableEmpty}>
          {route.stops.length} stops will be scheduled from {route.origin} to{" "}
          {route.destination}.
        </p>
      ) : null}

      <div className={styles.formActions}>
        <Button type="submit" size="sm" disabled={!canSubmit}>
          <BusFront size={13} />
          {busy ? "Scheduling…" : "Schedule bus"}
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
