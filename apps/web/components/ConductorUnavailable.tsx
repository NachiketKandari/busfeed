"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { ArrowLeft, Loader2, RefreshCw } from "lucide-react";

import { ButtonLink } from "@/components/ButtonLink";
import { Button } from "@/components/ui/button";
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
            <Button
              type="button"
              size="sm"
              onClick={retry}
              disabled={pending}
              aria-busy={pending}
            >
              {pending ? (
                <Loader2 size={15} className="spin" />
              ) : (
                <RefreshCw size={15} />
              )}
              {pending ? "Retrying…" : "Try again"}
            </Button>
            <ButtonLink href="/" variant="ghost" size="sm">
              <ArrowLeft size={15} /> Ops view
            </ButtonLink>
          </div>
        </div>
      </div>
    </main>
  );
}
