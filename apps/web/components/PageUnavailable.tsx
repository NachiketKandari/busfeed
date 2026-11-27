import Link from "next/link";
import { ArrowUpRight, RefreshCcw, Terminal } from "lucide-react";

export function PageUnavailable({ message }: { message?: string | null }) {
  return (
    <div className="unavailable-card">
      <div className="unavailable-icon">
        <Terminal size={26} />
      </div>
      <div>
        <div className="eyebrow">Connection needed</div>
        <h1>The dashboard cannot reach the BusFeed API.</h1>
        <p>
          The web app is running, but the FastAPI service is not responding. This is usually because the
          containers are still starting, or the API process is not running.
        </p>
        <pre>
          <code>docker compose up --build</code>
        </pre>
        {message && <p className="error-detail">API response: {message}</p>}
        <div className="unavailable-actions">
          <Link href="/" className="button button-primary">
            <RefreshCcw size={15} /> Retry dashboard
          </Link>
          <a href="http://localhost:8000/api/docs" className="button button-ghost" target="_blank" rel="noreferrer">
            API docs <ArrowUpRight size={14} />
          </a>
        </div>
      </div>
    </div>
  );
}
