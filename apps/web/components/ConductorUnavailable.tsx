"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { ArrowLeft, Loader2, RefreshCw } from "lucide-react";

import styles from "./conductor.module.css";

export function ConductorUnavailable() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function retry() {
    startTransition(() => router.refresh());
  }

  return (
    <main className={styles.page}>
      <div className={styles.shell}>
        <div className={styles.unavailable}>
          <div className={styles.eyebrow}>Conductor</div>
          <h1>No active trip right now</h1>
          <p>
            The conductor view could not load a trip. Check the connection and try
            again.
          </p>
          <div className={styles.unavailableActions}>
            <button
              type="button"
              onClick={retry}
              className={styles.primaryLink}
              disabled={pending}
              aria-busy={pending}
            >
              {pending ? (
                <Loader2 size={15} className="spin" />
              ) : (
                <RefreshCw size={15} />
              )}
              {pending ? "Retrying…" : "Try again"}
            </button>
            <Link href="/" className={styles.secondaryLink}>
              <ArrowLeft size={15} /> Ops view
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}
