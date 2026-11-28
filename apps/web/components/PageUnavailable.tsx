"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { ArrowUpRight, Loader2, RefreshCcw, Terminal } from "lucide-react";

export function PageUnavailable({
  message,
  title = "This view could not load.",
  description = "The web app is running, but the API did not return the data for this page. This is usually because the local stack is still starting.",
  showCommand = true,
  retry = true,
}: {
  message?: string | null;
  title?: string;
  description?: string;
  showCommand?: boolean;
  retry?: boolean;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function retryPage() {
    startTransition(() => router.refresh());
  }

  return (
    <div className="unavailable-card" role="alert">
      <div className="unavailable-icon">
        <Terminal size={26} />
      </div>
      <div>
        <div className="eyebrow">Data unavailable</div>
        <h1>{title}</h1>
        <p>{description}</p>
        {showCommand && (
          <pre>
            <code>docker compose up --build</code>
          </pre>
        )}
        {message && <p className="error-detail">API response: {message}</p>}
        <div className="unavailable-actions">
          {retry ? (
            <button
              type="button"
              className="button button-primary"
              onClick={retryPage}
              disabled={pending}
              aria-busy={pending}
            >
              {pending ? (
                <Loader2 size={15} className="spin" />
              ) : (
                <RefreshCcw size={15} />
              )}
              {pending ? "Retrying…" : "Retry this page"}
            </button>
          ) : (
            <Link href="/" className="button button-primary">
              <RefreshCcw size={15} /> Open ops home
            </Link>
          )}
          <a href="/backend/docs" className="button button-ghost" target="_blank" rel="noreferrer">
            API docs <ArrowUpRight size={14} />
          </a>
        </div>
      </div>
    </div>
  );
}
