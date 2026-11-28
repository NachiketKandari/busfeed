import type { ReactNode } from "react";

import styles from "@/components/ops.module.css";

export type KpiTone = "default" | "accent" | "urgent" | "success";

export type KpiItem = {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon: ReactNode;
  tone?: KpiTone;
};

export function KpiStrip({
  items,
  label = "Today at a glance",
}: {
  items: KpiItem[];
  label?: string;
}) {
  return (
    <section className={styles.kpiStrip} aria-label={label}>
      {items.map((item) => (
        <div
          key={item.label}
          className={styles.kpiItem}
          data-tone={item.tone ?? "default"}
        >
          <span className={styles.kpiIcon} aria-hidden="true">
            {item.icon}
          </span>
          <div className={styles.kpiCopy}>
            <span className={styles.kpiLabel}>{item.label}</span>
            <span className={styles.kpiValue}>{item.value}</span>
            {item.hint ? <span className={styles.kpiHint}>{item.hint}</span> : null}
          </div>
        </div>
      ))}
    </section>
  );
}
