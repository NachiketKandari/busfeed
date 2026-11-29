"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { ArrowUpRight, Loader2, RefreshCcw, Terminal } from "lucide-react";

import { ButtonLink } from "@/components/ButtonLink";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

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
            <Button
              size="sm"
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
            </Button>
          ) : (
            <ButtonLink href="/" variant="default">
              <RefreshCcw size={15} /> Open ops home
            </ButtonLink>
          )}
          <a
            href="/backend/docs"
            className={cn(
              buttonVariants({ variant: "outline", size: "sm" }),
              "border-border",
            )}
            target="_blank"
            rel="noreferrer"
          >
            API docs <ArrowUpRight size={14} />
          </a>
        </div>
      </div>
    </div>
  );
}
