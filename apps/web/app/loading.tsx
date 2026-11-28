export default function Loading() {
  return (
    <div className="page-loading" role="status" aria-live="polite" aria-label="Loading view">
      <div className="page-loading-head">
        <span className="skeleton skeleton-eyebrow" />
        <span className="skeleton skeleton-title" />
        <span className="skeleton skeleton-subtitle" />
      </div>
      <div className="page-loading-stats">
        {Array.from({ length: 4 }).map((_, index) => (
          <span className="skeleton skeleton-stat" key={index} />
        ))}
      </div>
      <div className="page-loading-card">
        {Array.from({ length: 6 }).map((_, index) => (
          <span className="skeleton skeleton-row" key={index} />
        ))}
      </div>
      <span className="sr-only">Loading…</span>
    </div>
  );
}
