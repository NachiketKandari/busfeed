import Link from "next/link";
import { ArrowLeft, RefreshCw } from "lucide-react";

import styles from "./conductor.module.css";

export function ConductorUnavailable() {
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
            <Link href="/conductor" className={styles.primaryLink}>
              <RefreshCw size={15} /> Try again
            </Link>
            <Link href="/" className={styles.secondaryLink}>
              <ArrowLeft size={15} /> Ops view
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}
