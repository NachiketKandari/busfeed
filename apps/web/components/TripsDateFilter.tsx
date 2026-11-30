"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";

import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";

export function TripsDateFilter({
  status,
  value,
  query,
  today,
}: {
  status?: string;
  value?: string;
  query?: string;
  today: string;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function apply(next: string) {
    const params = new URLSearchParams();
    if (status) params.set("status", status);
    if (query) params.set("q", query);
    if (next) params.set("service_date", next);
    const search = params.toString();
    startTransition(() =>
      router.push(search ? `/trips?${search}` : "/trips", { scroll: false }),
    );
  }

  return (
    <div className={styles.filterGroup}>
      <label className={styles.filterLabel} htmlFor="service-date">
        Service date
      </label>
      <Input
        id="service-date"
        type="date"
        value={value ?? ""}
        onChange={(event) => apply(event.target.value)}
        className="h-8 w-[130px] !text-[11px]"
        aria-busy={pending || undefined}
      />
      {value !== today ? (
        <button
          type="button"
          className={styles.filterChip}
          onClick={() => apply(today)}
          disabled={pending}
        >
          Today
        </button>
      ) : null}
      {value ? (
        <button
          type="button"
          className={styles.filterTextButton}
          onClick={() => apply("")}
          disabled={pending}
        >
          Clear date
        </button>
      ) : null}
    </div>
  );
}
