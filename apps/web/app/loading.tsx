import { Skeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <div className="page-loading" role="status" aria-live="polite" aria-label="Loading view">
      <div className="page-loading-head">
        <Skeleton className="skeleton-eyebrow" />
        <Skeleton className="skeleton-title" />
        <Skeleton className="skeleton-subtitle" />
      </div>
      <div className="page-loading-stats">
        {Array.from({ length: 4 }).map((_, index) => (
          <Skeleton className="skeleton-stat" key={index} />
        ))}
      </div>
      <div className="page-loading-card">
        {Array.from({ length: 6 }).map((_, index) => (
          <Skeleton className="skeleton-row" key={index} />
        ))}
      </div>
      <span className="sr-only">Loading…</span>
    </div>
  );
}
