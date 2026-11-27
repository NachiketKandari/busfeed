import type { LanguageMixItem } from "@/lib/types";

const LANGUAGE_COLORS: Record<string, string> = {
  hi: "var(--orange)",
  en: "var(--forest)",
  mr: "var(--sky)",
};

export function LanguageMix({ data }: { data: LanguageMixItem[] }) {
  const total = data.reduce((sum, item) => sum + item.count, 0);
  let cursor = 0;
  const gradient = data
    .map((item) => {
      const start = cursor;
      cursor += item.percent;
      return `${LANGUAGE_COLORS[item.language] ?? "var(--muted)"} ${start}% ${cursor}%`;
    })
    .join(", ");

  return (
    <div className="language-mix">
      <div className="donut-shell">
        <div
          className="donut"
          style={{ background: gradient ? `conic-gradient(${gradient})` : "var(--line)" }}
          role="img"
          aria-label={`Language mix across ${total} completed calls`}
        >
          <div className="donut-center">
            <strong>{total}</strong>
            <span>calls</span>
          </div>
        </div>
      </div>
      <div className="language-legend">
        {data.map((item) => (
          <div className="legend-row" key={item.language}>
            <span className="legend-dot" style={{ backgroundColor: LANGUAGE_COLORS[item.language] }} />
            <span className="legend-label">{item.label}</span>
            <span className="legend-value">{item.percent}%</span>
            <span className="legend-count">{item.count}</span>
          </div>
        ))}
        {data.length === 0 && <div className="muted-copy">No completed calls yet.</div>}
      </div>
    </div>
  );
}
