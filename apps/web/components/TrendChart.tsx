import type { TrendPoint } from "@/lib/types";

function smoothPath(points: { x: number; y: number }[]): string {
  if (points.length === 0) return "";
  if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;
  let path = `M ${points[0].x} ${points[0].y}`;
  for (let index = 0; index < points.length - 1; index += 1) {
    const current = points[index];
    const next = points[index + 1];
    const controlX = (current.x + next.x) / 2;
    path += ` C ${controlX} ${current.y}, ${controlX} ${next.y}, ${next.x} ${next.y}`;
  }
  return path;
}

export function TrendChart({ data }: { data: TrendPoint[] }) {
  const width = 760;
  const height = 252;
  const padding = { top: 16, right: 18, bottom: 36, left: 34 };
  const innerWidth = width - padding.left - padding.right;
  const innerHeight = height - padding.top - padding.bottom;
  const maxValue = Math.max(4, ...data.map((point) => point.attempted), ...data.map((point) => point.completed));
  const xFor = (index: number): number =>
    data.length <= 1 ? padding.left + innerWidth / 2 : padding.left + (index / (data.length - 1)) * innerWidth;
  const yFor = (value: number): number =>
    padding.top + innerHeight - (value / maxValue) * innerHeight;

  const attemptedPoints = data.map((point, index) => ({ x: xFor(index), y: yFor(point.attempted) }));
  const completedPoints = data.map((point, index) => ({ x: xFor(index), y: yFor(point.completed) }));
  const completedLine = smoothPath(completedPoints);
  const attemptedLine = smoothPath(attemptedPoints);
  const areaPath = `${completedLine} L ${completedPoints.at(-1)?.x ?? padding.left} ${padding.top + innerHeight} L ${completedPoints[0]?.x ?? padding.left} ${padding.top + innerHeight} Z`;

  return (
    <div className="trend-chart">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Calls attempted and completed over the last 14 days">
        <defs>
          <linearGradient id="completed-area" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--orange)" stopOpacity="0.24" />
            <stop offset="100%" stopColor="var(--orange)" stopOpacity="0.015" />
          </linearGradient>
        </defs>

        {[0, 1, 2, 3, 4].map((step) => {
          const value = (maxValue / 4) * step;
          const y = yFor(value);
          return (
            <g key={step}>
              <line
                x1={padding.left}
                y1={y}
                x2={width - padding.right}
                y2={y}
                className="chart-grid-line"
              />
              <text x={padding.left - 10} y={y + 4} textAnchor="end" className="chart-axis-text">
                {Math.round(value)}
              </text>
            </g>
          );
        })}

        <path d={areaPath} fill="url(#completed-area)" />
        <path d={attemptedLine} className="chart-line chart-line-muted" />
        <path d={completedLine} className="chart-line chart-line-main" />

        {data.map((point, index) => (
          <g key={point.date}>
            <circle
              cx={xFor(index)}
              cy={yFor(point.completed)}
              r="3.2"
              className="chart-dot"
              data-point={`${point.label}: ${point.attempted} attempted, ${point.completed} completed`}
            />
            {index % 2 === 0 && (
              <text
                x={xFor(index)}
                y={height - 10}
                textAnchor="middle"
                className="chart-axis-text chart-axis-x"
              >
                {point.label.split(" ")[0]}
              </text>
            )}
          </g>
        ))}
      </svg>
    </div>
  );
}
