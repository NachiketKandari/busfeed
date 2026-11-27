"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Check, Loader2 } from "lucide-react";

import { clientFetch } from "@/lib/api";

export function ResolveComplaintButton({
  complaintId,
  initialStatus,
}: {
  complaintId: string;
  initialStatus: "open" | "in_review" | "resolved";
}) {
  const router = useRouter();
  const [status, setStatus] = useState(initialStatus);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function resolve() {
    setLoading(true);
    setError(null);
    try {
      await clientFetch(`/complaints/${complaintId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "resolved" }),
      });
      setStatus("resolved");
      router.refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update this complaint.");
    } finally {
      setLoading(false);
    }
  }

  if (status === "resolved") {
    return (
      <div className="resolved-note">
        <Check size={15} /> Marked resolved
      </div>
    );
  }

  return (
    <div className="resolve-wrap">
      <button type="button" className="button button-ghost button-small" onClick={resolve} disabled={loading}>
        {loading ? <Loader2 size={14} className="spin" /> : <Check size={14} />}
        Mark resolved
      </button>
      {error && <span className="inline-error">{error}</span>}
    </div>
  );
}
