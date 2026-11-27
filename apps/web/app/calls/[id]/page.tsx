import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft,
  AudioLines,
  CalendarClock,
  CheckCircle2,
  Clock3,
  ExternalLink,
  Globe2,
  Headphones,
  Info,
  MessageSquareText,
  Phone,
  PhoneCall,
  ShieldAlert,
  Sparkles,
  Star,
  Wrench,
} from "lucide-react";

import { Badge, StatusBadge } from "@/components/Badge";
import { PageUnavailable } from "@/components/PageUnavailable";
import { RatingStars } from "@/components/RatingStars";
import { ResolveComplaintButton } from "@/components/ResolveComplaintButton";
import { ApiError, serverFetch } from "@/lib/api";
import {
  formatCurrency,
  formatDateTime,
  formatTranscriptTime,
  sentimentTone,
} from "@/lib/format";
import type { CallDetail } from "@/lib/types";

export const dynamic = "force-dynamic";

const CATEGORY_ICONS: Record<string, string> = {
  cleanliness: "CL",
  safety: "SF",
  punctuality: "PT",
  bus_condition: "BC",
  stops: "ST",
  staff: "DR",
};

function severityTone(severity: string): "danger" | "warning" | "info" {
  if (severity === "high" || severity === "critical") return "danger";
  if (severity === "medium") return "warning";
  return "info";
}

function ScoreSegments({ score }: { score: number | null }) {
  return (
    <span className="score-segments" aria-label={score ? `${score} out of 5` : "Not rated"}>
      {Array.from({ length: 5 }).map((_, index) => (
        <span key={index} className={score && index < score ? "filled" : ""} />
      ))}
    </span>
  );
}

export default async function CallDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let call: CallDetail | null = null;
  let errorMessage: string | null = null;
  try {
    call = await serverFetch<CallDetail>(`/calls/${id}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    errorMessage = error instanceof Error ? error.message : "Could not load this call.";
  }
  if (!call) return <PageUnavailable message={errorMessage} />;

  const passenger = call.passenger;
  const feedback = call.feedback;
  const complaint = call.complaint;
  const rating = feedback?.overall_rating ?? call.rating;

  return (
    <>
      <div className="call-detail-top">
        <Link href="/calls" className="back-link">
          <ArrowLeft size={15} /> Back to call log
        </Link>
        <div className="call-detail-actions">
          <Badge tone={call.mode === "live" ? "accent" : "neutral"} dot>
            {call.mode === "live" ? "Bolna live call" : "Simulated call"}
          </Badge>
          <Link href={`/simulator?journey=${call.journey?.id ?? ""}`} className="button button-ghost button-small">
            <PhoneCall size={14} /> Run this conversation
          </Link>
        </div>
      </div>

      <header className="call-hero">
        <div className="call-hero-person">
          <span className="avatar avatar-xl">{passenger?.initials ?? "?"}</span>
          <div>
            <div className="eyebrow">Conversation with</div>
            <h1>{passenger?.name ?? "Passenger"}</h1>
            <div className="call-hero-meta">
              <span>{call.journey?.route}</span>
              <span>·</span>
              <span>{call.journey?.service_name}</span>
              <span>·</span>
              <span>{formatDateTime(call.started_at)}</span>
            </div>
          </div>
        </div>
        <div className="call-hero-status">
          <StatusBadge status={call.status} label={call.status_label} dot />
          <span className="call-id">{call.id}</span>
        </div>
      </header>

      <section className="call-score-grid">
        <article className="score-card">
          <div className="score-card-top">
            <span className="card-kicker">
              <Star size={14} /> Overall experience
            </span>
            <Badge tone={rating && rating >= 4 ? "success" : rating === 3 ? "warning" : rating ? "danger" : "neutral"}>
              {sentimentTone(call.sentiment)}
            </Badge>
          </div>
          <div className="big-score">
            <strong>{rating ?? "—"}</strong>
            <span>/ 5</span>
          </div>
          <RatingStars rating={rating} size={18} />
          <p>
            {feedback?.would_recommend === true
              ? "Would recommend Sahyadri Roadways"
              : feedback?.would_recommend === false
                ? "Would not recommend right now"
                : "Recommendation not captured"}
          </p>
        </article>

        <article className="call-meta-card">
          <span className="card-kicker">
            <Clock3 size={14} /> Call facts
          </span>
          <dl>
            <div>
              <dt>Duration</dt>
              <dd>{call.duration_label}</dd>
            </div>
            <div>
              <dt>Language</dt>
              <dd>
                <Globe2 size={13} /> {call.language_label}
              </dd>
            </div>
            <div>
              <dt>Channel</dt>
              <dd>
                <Headphones size={13} /> {call.mode === "live" ? "Bolna" : "Mock engine"}
              </dd>
            </div>
            <div>
              <dt>Ended</dt>
              <dd>{formatDateTime(call.ended_at)}</dd>
            </div>
          </dl>
        </article>

        <article className="call-summary-card">
          <span className="card-kicker">
            <Sparkles size={14} /> What the agent heard
          </span>
          <p className="summary-quote">{call.summary ?? "No call summary was recorded."}</p>
          {feedback?.suggestion && <div className="summary-note">“{feedback.suggestion}”</div>}
          <div className="summary-foot">
            <span>
              <AudioLines size={13} /> {call.turns.length} transcript turns
            </span>
            <span>
              <Wrench size={13} /> {call.tool_events.length} tool calls
            </span>
          </div>
        </article>
      </section>

      <div className="call-detail-grid">
        <div className="call-detail-left">
          <article className="card">
            <div className="card-head compact">
              <div>
                <div className="card-kicker">
                  <CheckCircle2 size={14} /> Structured feedback
                </div>
                <h2 className="card-title">The journey, scored</h2>
              </div>
              {feedback && <Badge tone="accent">6 categories</Badge>}
            </div>
            {feedback ? (
              <div className="category-list">
                {feedback.categories.map((category) => (
                  <div className="category-row" key={category.key}>
                    <span className="category-symbol">{CATEGORY_ICONS[category.key] ?? "—"}</span>
                    <span className="category-name">{category.label}</span>
                    <ScoreSegments score={category.rating} />
                    <span className="category-score">{category.rating ?? "—"}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="inline-empty">
                <Info size={16} /> No structured feedback was captured for this call.
              </div>
            )}
          </article>

          {complaint && (
            <article className={`card complaint-detail-card complaint-${complaint.severity}`}>
              <div className="card-head compact">
                <div>
                  <div className="card-kicker">
                    <ShieldAlert size={14} /> Complaint
                  </div>
                  <h2 className="card-title">{complaint.category_label}</h2>
                </div>
                <Badge tone={severityTone(complaint.severity)}>{complaint.severity_label}</Badge>
              </div>
              <p className="complaint-detail-copy">{complaint.description}</p>
              <div className="complaint-detail-meta">
                <span>
                  <CalendarClock size={13} /> {formatDateTime(complaint.created_at)}
                </span>
                <span>{complaint.follow_up_requested ? "Callback requested" : "No callback requested"}</span>
                <StatusBadge status={complaint.status} label={complaint.status.replace("_", " ")} dot />
              </div>
              <div className="complaint-detail-actions">
                <ResolveComplaintButton complaintId={complaint.id} initialStatus={complaint.status} />
                <Link href="/calls" className="text-link">
                  See related call log <ExternalLink size={13} />
                </Link>
              </div>
            </article>
          )}

          <article className="card">
            <div className="card-head compact">
              <div>
                <div className="card-kicker">
                  <Info size={14} /> Call metadata
                </div>
                <h2 className="card-title">Provider & delivery</h2>
              </div>
            </div>
            <dl className="meta-list">
              <div>
                <dt>Mode</dt>
                <dd>{call.mode === "live" ? "Live Bolna call" : "Mock engine · synthetic"}</dd>
              </div>
              <div>
                <dt>Provider</dt>
                <dd>{call.provider}</dd>
              </div>
              <div>
                <dt>Execution ID</dt>
                <dd className="mono-cell">{call.provider_call_id ?? "—"}</dd>
              </div>
              <div>
                <dt>Recipient</dt>
                <dd>{call.recipient_phone_masked}</dd>
              </div>
              <div>
                <dt>Cost</dt>
                <dd>{formatCurrency(call.cost_amount, call.cost_currency)}</dd>
              </div>
              <div>
                <dt>Recording</dt>
                <dd>{call.recording_url ? "Available" : "Not stored in mock mode"}</dd>
              </div>
            </dl>
            {call.recording_url ? (
              <audio className="audio-player" controls src={call.recording_url}>
                Your browser does not support audio playback.
              </audio>
            ) : (
              <div className="recording-note">
                <Headphones size={15} /> {call.mode === "mock" ? "Simulated calls do not create audio files." : "No recording URL was returned."}
              </div>
            )}
          </article>
        </div>

        <div className="call-detail-right">
          <article className="card transcript-card">
            <div className="card-head compact">
              <div>
                <div className="card-kicker">
                  <MessageSquareText size={14} /> Transcript
                </div>
                <h2 className="card-title">The conversation</h2>
              </div>
              <Badge tone="neutral">{call.language_label}</Badge>
            </div>

            {call.turns.length === 0 ? (
              <div className="inline-empty">
                <MessageSquareText size={16} /> No transcript was captured for this call.
              </div>
            ) : (
              <div className="transcript">
                {call.turns.map((turn) => (
                  <div key={turn.id} className={`transcript-turn ${turn.speaker}`}>
                    <div className="transcript-avatar">
                      {turn.speaker === "agent" ? <PhoneCall size={14} /> : passenger?.initials ?? "P"}
                    </div>
                    <div className="transcript-bubble">
                      <div className="transcript-meta">
                        <strong>{turn.speaker === "agent" ? "Priya · AI assistant" : passenger?.name ?? "Passenger"}</strong>
                        <span>{formatTranscriptTime(turn.at_ms)}</span>
                        <span className="language-tag">{turn.language_label}</span>
                      </div>
                      <p>{turn.text}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </article>

          <article className="card tool-card">
            <div className="card-head compact">
              <div>
                <div className="card-kicker">
                  <Wrench size={14} /> Agent activity
                </div>
                <h2 className="card-title">Tools used during the call</h2>
              </div>
              <Badge tone="accent">{call.tool_events.length} events</Badge>
            </div>
            {call.tool_events.length === 0 ? (
              <div className="inline-empty">
                <Wrench size={16} /> No agent tool calls were recorded.
              </div>
            ) : (
              <div className="tool-list">
                {call.tool_events.map((event) => (
                  <div className="tool-row" key={event.id}>
                    <span className="tool-icon">
                      <CheckCircle2 size={14} />
                    </span>
                    <span className="tool-copy">
                      <strong>{event.label}</strong>
                      <span>{event.latency_ms} ms · {formatDateTime(event.created_at)}</span>
                    </span>
                    <span className="tool-status">OK</span>
                  </div>
                ))}
              </div>
            )}
          </article>
        </div>
      </div>
    </>
  );
}
