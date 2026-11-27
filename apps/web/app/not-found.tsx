import Link from "next/link";
import { ArrowLeft, SearchX } from "lucide-react";

export default function NotFound() {
  return (
    <div className="unavailable-card">
      <div className="unavailable-icon">
        <SearchX size={26} />
      </div>
      <div>
        <div className="eyebrow">404 · Not found</div>
        <h1>That record isn&apos;t in the feedback loop.</h1>
        <p>The call, journey or passenger may have been removed when the demo workspace was reset.</p>
        <div className="unavailable-actions">
          <Link href="/" className="button button-primary">
            <ArrowLeft size={15} /> Back to overview
          </Link>
          <Link href="/calls" className="button button-ghost">
            Open call log
          </Link>
        </div>
      </div>
    </div>
  );
}
