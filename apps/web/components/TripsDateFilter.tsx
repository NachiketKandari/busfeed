"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";

import { Input } from "@/components/ui/input";
import styles from "@/components/ops.module.css";

export function TripsDateFilter({
  status,
  value,
  today,
}: {
  status?: string;
  value?: string;
  today: string;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function apply(next: string) {
    const query = new URLSearchParams();
    if (status) query.set("status", status);
    if (next) query.set("service_date", next);
    const search = query.toString();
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
        className="h-7 w-[148px] text-xs"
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
