import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  ChevronRight,
  CircleAlert,
  Clock3,
  Headphones,
  MapPin,
  MessageCircleMore,
  PhoneCall,
  PhoneIncoming,
  ShieldAlert,
  Star,
} from "lucide-react";

import { Badge, StatusBadge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { LanguageMix } from "@/components/LanguageMix";
import { PageHeader } from "@/components/PageHeader";
import { PageUnavailable } from "@/components/PageUnavailable";
import { RatingStars } from "@/components/RatingStars";
import { StatCard } from "@/components/StatCard";
import { TrendChart } from "@/components/TrendChart";
import { safeServerFetch } from "@/lib/api";
import { formatDateTime, formatPercent, greetingForNow, todayLabel } from "@/lib/format";
import type { OverviewData } from "@/lib/types";

export const dynamic = "force-dynamic";

function severityTone(severity: string): "danger" | "warning" | "info" | "neutral" {
  if (severity === "high" || severity === "critical") return "danger";
  if (severity === "medium") return "warning";
  return "info";
}

function sentimentCopy(sentiment: string | null): string {
  if (sentiment === "positive") return "Positive";
  if (sentiment === "negative") return "Negative";
  if (sentiment === "neutral") return "Neutral";
  return "—";
}

export default async function OverviewPage() {
  const { data, error } = await safeServerFetch<OverviewData>("/overview");
  if (!data) return <PageUnavailable message={error} />;

  const { stats, company, campaign } = data;
  const highPriority = data.complaints.filter(
    (complaint) => complaint.severity === "high" || complaint.severity === "critical",
  ).length;
  const latest = data.recent_conversations[0];

  return (
    <>
      <PageHeader
        eyebrow={todayLabel()}
        title={
          <>
            {greetingForNow()}, Aditi<span className="serif-dot">.</span>
          </>
        }
        subtitle={
          <>
            Here&apos;s what passengers told <strong>{company.name}</strong> over the last 14 days.
          </>
        }
        actions={
          <>
            <Link href="/journeys" className="button button-ghost">
              Review journeys <ArrowRight size={15} />
            </Link>
            <Link href="/simulator" className="button button-primary">
              <PhoneCall size={16} /> Start a test call
            </Link>
          </>
        }
      />

      {stats.complaints_open > 0 && (
        <Link href="#complaints" className="insight-strip">
          <span className="insight-icon">
            <ShieldAlert size={18} />
          </span>
          <span className="insight-copy">
            <strong>
              {stats.complaints_open} passenger {stats.complaints_open === 1 ? "issue" : "issues"} still need a
              callback
            </strong>
            <span>
              {highPriority > 0 ? `${highPriority} high-priority · ` : ""}Service and safety flags from the last
              fortnight
            </span>
          </span>
          <span className="insight-link">
            Review queue <ArrowUpRight size={15} />
          </span>
        </Link>
      )}

      <section className="stat-grid" aria-label="Key feedback metrics">
        <StatCard
          label="Calls completed"
          value={stats.calls_completed}
          hint={
            <>
              of <strong>{stats.calls_attempted}</strong> attempted · {formatPercent(stats.coverage_rate)} coverage
            </>
          }
          icon={<PhoneCall size={18} />}
          tone="dark"
        >
          <div className="stat-ribbon">
            <span className="live-dot" /> {stats.today_completed} completed today
          </div>
        </StatCard>
        <StatCard
          label="Answer rate"
          value={formatPercent(stats.answer_rate, 1)}
          hint={
            <>
              {stats.answer_rate >= 40 ? "Above" : "Below"} the 40% pilot target ·{" "}
              {formatPercent(stats.completion_rate, 0)} completion
            </>
          }
          icon={<PhoneIncoming size={18} />}
        >
          <div className="mini-meter">
            <span style={{ width: `${Math.min(100, stats.answer_rate)}%` }} />
          </div>
        </StatCard>
        <StatCard
          label="Average rating"
          value={stats.avg_rating ?? "—"}
          hint={
            <>
              across {stats.calls_completed} conversations ·{" "}
              <span className="rating-inline">
                <RatingStars rating={stats.avg_rating} size={13} showEmpty={false} />
              </span>
            </>
          }
          icon={<Star size={18} />}
        />
        <StatCard
          label="Open complaints"
          value={stats.complaints_open}
          hint={
            <>
              {highPriority} priority · {stats.complaints_total} raised in total
            </>
          }
          icon={<CircleAlert size={18} />}
        >
          <div className="stat-ribbon stat-ribbon-warn">
            <span>{stats.opt_outs} opt-outs on file</span>
            <Link href="/settings#integrations">
              Consent rules <ChevronRight size={13} />
            </Link>
          </div>
        </StatCard>
      </section>

      <section className="overview-grid">
        <article className="card chart-card">
          <div className="card-head">
            <div>
              <div className="card-kicker">
                <Headphones size={14} /> Campaign performance
              </div>
              <h2 className="card-title">Conversations this fortnight</h2>
              <p className="card-subtitle">
                Attempted outreach against completed feedback conversations.
              </p>
            </div>
            <div className="chart-summary">
              <strong>{stats.calls_completed}</strong>
              <span>feedback calls</span>
            </div>
          </div>
          <div className="chart-legend">
            <span>
              <i className="legend-swatch legend-swatch-main" /> Completed
            </span>
            <span>
              <i className="legend-swatch legend-swatch-muted" /> Attempted
            </span>
            <span className="chart-window">
              <CalendarDays size={13} /> Last 14 days
            </span>
          </div>
          <TrendChart data={data.trend} />
        </article>

        <div className="overview-side">
          <article className="card donut-card">
            <div className="card-head compact">
              <div>
                <div className="card-kicker">
                  <MessageCircleMore size={14} /> Language mix
                </div>
                <h2 className="card-title">Passengers chose their language</h2>
              </div>
              <Badge tone="accent">{data.language_mix.length} languages</Badge>
            </div>
            <LanguageMix data={data.language_mix} />
          </article>

          {campaign && (
            <article className="card campaign-card">
              <div className="card-head compact">
                <div>
                  <div className="card-kicker">
                    <span className="live-dot" /> Campaign live
                  </div>
                  <h2 className="card-title">{campaign.name}</h2>
                </div>
                <Link href="/settings" className="icon-link" aria-label="Edit campaign">
                  <ArrowUpRight size={17} />
                </Link>
              </div>
              <div className="campaign-stat-row">
                <div>
                  <span>Calling window</span>
                  <strong>
                    {campaign.call_window_start}–{campaign.call_window_end} IST
                  </strong>
                </div>
                <div>
                  <span>Retries</span>
                  <strong>
                    {campaign.max_attempts} · {campaign.retry_delay_minutes}m apart
                  </strong>
                </div>
              </div>
              <div className="campaign-progress">
                <div className="campaign-progress-label">
                  <span>Eligible journeys reached</span>
                  <strong>{formatPercent(stats.coverage_rate)}</strong>
                </div>
                <div className="progress-track">
                  <span style={{ width: `${Math.min(100, stats.coverage_rate)}%` }} />
                </div>
              </div>
              <div className="campaign-footer">
                <span>
                  <Clock3 size={13} /> {stats.eligible_journeys} eligible journeys
                </span>
                <span>{campaign.language_labels.join(" · ")}</span>
              </div>
            </article>
          )}
        </div>
      </section>

      <section className="lower-grid">
        <article className="card recent-card">
          <div className="card-head compact">
            <div>
              <div className="card-kicker">
                <PhoneIncoming size={14} /> Latest conversations
              </div>
              <h2 className="card-title">What passengers are saying</h2>
            </div>
            <Link href="/calls" className="text-link">
              All calls <ArrowRight size={14} />
            </Link>
          </div>

          {data.recent_conversations.length === 0 ? (
            <EmptyState
              icon={<Headphones size={24} />}
              title="No completed calls yet"
              description="Start a simulated call to see the feedback loop in action."
            />
          ) : (
            <div className="conversation-list">
              {data.recent_conversations.map((call) => (
                <Link href={`/calls/${call.id}`} className="conversation-row" key={call.id}>
                  <span className="avatar avatar-warm">{call.passenger?.initials ?? "?"}</span>
                  <span className="conversation-person">
                    <strong>{call.passenger?.name ?? "Passenger"}</strong>
                    <span>
                      <MapPin size={12} /> {call.journey?.route ?? "Journey"} ·{" "}
                      {call.journey?.service_name ?? ""}
                    </span>
                  </span>
                  <span className="conversation-language">
                    <Badge tone="neutral">{call.language_label}</Badge>
                  </span>
                  <span className="conversation-rating">
                    <RatingStars rating={call.rating} size={13} />
                    <span>{sentimentCopy(call.sentiment)}</span>
                  </span>
                  <span className="conversation-time">
                    <strong>{call.duration_label}</strong>
                    <span>{formatDateTime(call.started_at)}</span>
                  </span>
                  <ChevronRight size={16} className="row-chevron" />
                </Link>
              ))}
            </div>
          )}
        </article>

        <article className="card complaints-card" id="complaints">
          <div className="card-head compact">
            <div>
              <div className="card-kicker">
                <CircleAlert size={14} /> Needs attention
              </div>
              <h2 className="card-title">Complaint queue</h2>
            </div>
            <Badge tone={stats.complaints_open ? "danger" : "success"}>{stats.complaints_open} open</Badge>
          </div>
          {data.complaints.length === 0 ? (
            <EmptyState
              icon={<ShieldAlert size={24} />}
              title="Queue is clear"
              description="No open safety or service complaints."
            />
          ) : (
            <div className="complaint-list">
              {data.complaints.map((complaint) => (
                <Link href={`/calls/${complaint.call_id}`} className="complaint-row" key={complaint.id}>
                  <span className={`severity-dot severity-${complaint.severity}`} />
                  <span className="complaint-copy">
                    <span>
                      <strong>{complaint.category_label}</strong>
                      <Badge tone={severityTone(complaint.severity)}>{complaint.severity_label}</Badge>
                    </span>
                    <p>{complaint.description}</p>
                    <span className="complaint-meta">
                      {complaint.passenger_name} · {complaint.route}
                      {complaint.follow_up_requested ? " · callback requested" : ""}
                    </span>
                  </span>
                  <ArrowUpRight size={15} className="complaint-arrow" />
                </Link>
              ))}
            </div>
          )}
          <Link href="/calls" className="queue-footer">
            Open call log <ArrowRight size={14} />
          </Link>
        </article>
      </section>

      <section className="closing-strip">
        <div>
          <span className="closing-icon">
            <Star size={17} />
          </span>
          <div>
            <strong>{latest ? latest.summary : "The feedback loop is ready."}</strong>
            <span>
              {latest
                ? `Latest conversation with ${latest.passenger?.name ?? "a passenger"} on ${formatDateTime(latest.started_at)}`
                : "Start a simulated call to populate this space."}
            </span>
          </div>
        </div>
        <Link href="/journeys" className="text-link">
          Find a journey to call <ArrowRight size={14} />
        </Link>
      </section>
    </>
  );
}
