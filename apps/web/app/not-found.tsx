import { ArrowLeft, SearchX } from "lucide-react";

import { ButtonLink } from "@/components/ButtonLink";

export default function NotFound() {
  return (
    <div className="unavailable-card">
      <div className="unavailable-icon">
        <SearchX size={26} />
      </div>
      <div>
        <div className="eyebrow">404 · Not found</div>
        <h1>That record isn&apos;t in the feedback loop.</h1>
        <p>The feedback, issue or trip may have been removed when the demo workspace was reset.</p>
        <div className="unavailable-actions">
          <ButtonLink href="/" variant="default" size="default">
            <ArrowLeft size={15} /> Back to overview
          </ButtonLink>
          <ButtonLink href="/trips">View trips</ButtonLink>
        </div>
      </div>
    </div>
  );
}
