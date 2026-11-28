"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronRight,
  Globe2,
  Headphones,
  Loader2,
  Mic,
  PhoneCall,
  PhoneOff,
  Radio,
  Send,
  Sparkles,
  Volume2,
  VolumeX,
  Wrench,
} from "lucide-react";

import { Badge } from "@/components/Badge";
import { clientFetch } from "@/lib/api";
import { formatClock, formatShortDate } from "@/lib/format";
import { scrollToTop } from "@/lib/motion";
import type {
  IntegrationStatus,
  JourneyItem,
  Language,
  SimulatorMessage,
  SimulatorResponse,
  SimulatorTool,
} from "@/lib/types";

const LANGUAGES: { value: Language; label: string; native: string }[] = [
  { value: "en", label: "English", native: "English" },
  { value: "hi", label: "Hinglish", native: "हिंदी" },
  { value: "mr", label: "Marathi", native: "मराठी" },
];

function speechLanguage(language: Language): string {
  return language === "hi" ? "hi-IN" : language === "mr" ? "mr-IN" : "en-IN";
}

interface RecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((event: { results: { 0: { 0: { transcript: string } } } }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
}

export function CallSimulator({
  journeys,
  initialJourneyId,
  integration,
}: {
  journeys: JourneyItem[];
  initialJourneyId: string;
  integration: IntegrationStatus;
}) {
  const initial = journeys.find((journey) => journey.id === initialJourneyId) ?? journeys[0];
  const [selectedId, setSelectedId] = useState(initial?.id ?? "");
  const [language, setLanguage] = useState<Language>(initial?.passenger.preferred_language ?? "hi");
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [callId, setCallId] = useState<string | null>(null);
  const [startedJourney, setStartedJourney] = useState<JourneyItem | null>(null);
  const [messages, setMessages] = useState<SimulatorMessage[]>([]);
  const [quickReplies, setQuickReplies] = useState<string[]>([]);
  const [tools, setTools] = useState<SimulatorTool[]>([]);
  const [progress, setProgress] = useState({ answered: 0, total: 7 });
  const [state, setState] = useState("idle");
  const [summary, setSummary] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [sending, setSending] = useState(false);
  const [starting, setStarting] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [listening, setListening] = useState(false);
  const [livePhone, setLivePhone] = useState("");
  const [liveConfirm, setLiveConfirm] = useState(false);
  const [liveLoading, setLiveLoading] = useState(false);
  const [liveError, setLiveError] = useState<string | null>(null);
  const [liveCallId, setLiveCallId] = useState<string | null>(null);
  const transcriptRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<RecognitionLike | null>(null);

  const selected = journeys.find((journey) => journey.id === selectedId) ?? initial;
  const active = Boolean(callId);
  const totalMessages = messages.length;

  useEffect(() => {
    if (!callId || done) return;
    const timer = window.setInterval(() => setElapsed((value) => value + 1), 1000);
    return () => window.clearInterval(timer);
  }, [callId, done]);

  useEffect(() => {
    const node = transcriptRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [totalMessages, quickReplies.length]);

  useEffect(() => {
    if (callId) scrollToTop();
  }, [callId]);

  useEffect(() => {
    return () => {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
      recognitionRef.current?.stop();
    };
  }, []);

  const selectedLanguage = useMemo(() => LANGUAGES.find((item) => item.value === language) ?? LANGUAGES[0], [language]);

  function speak(text: string, spokenLanguage: Language = language) {
    if (!voiceEnabled || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = speechLanguage(spokenLanguage);
    const voices = window.speechSynthesis.getVoices();
    const match =
      voices.find((voice) => voice.lang.toLowerCase() === speechLanguage(spokenLanguage).toLowerCase()) ??
      voices.find((voice) => voice.lang.toLowerCase().startsWith(speechLanguage(spokenLanguage).slice(0, 2)));
    if (match) utterance.voice = match;
    utterance.rate = 0.94;
    utterance.pitch = 1.02;
    window.speechSynthesis.speak(utterance);
  }

  function speakMessages(items: SimulatorMessage[]) {
    if (!voiceEnabled) return;
    items.filter((item) => item.speaker === "agent").forEach((item) => speak(item.text, item.language));
  }

  function chooseJourney(journeyId: string) {
    setSelectedId(journeyId);
    const journey = journeys.find((item) => item.id === journeyId);
    if (journey) setLanguage(journey.passenger.preferred_language);
  }

  async function startCall() {
    if (!selected) return;
    setStarting(true);
    setError(null);
    setMessages([]);
    setQuickReplies([]);
    setTools([]);
    setSummary(null);
    setDone(false);
    setElapsed(0);
    setCallId(null);
    try {
      const response = await clientFetch<SimulatorResponse>("/simulator/sessions", {
        method: "POST",
        body: JSON.stringify({ journey_id: selected.id, language }),
      });
      setCallId(response.call_id);
      setStartedJourney(selected);
      setMessages(response.messages);
      setQuickReplies(response.quick_replies);
      setProgress(response.progress);
      setTools(response.tools);
      setState(response.state);
      setDone(response.done);
      speakMessages(response.messages);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not start the simulated call.");
    } finally {
      setStarting(false);
    }
  }

  async function sendText(rawText: string) {
    const text = rawText.trim();
    if (!text || !callId || done || sending) return;
    setSending(true);
    setError(null);
    setInput("");
    const optimistic = { speaker: "passenger" as const, text, language };
    setMessages((current) => [...current, optimistic]);
    try {
      const response = await clientFetch<SimulatorResponse>(`/simulator/sessions/${callId}/turns`, {
        method: "POST",
        body: JSON.stringify({ text, language }),
      });
      setMessages((current) => [...current, ...response.messages]);
      setQuickReplies(response.quick_replies);
      setTools(response.tools);
      setProgress(response.progress);
      setState(response.state);
      setDone(response.done);
      if (response.summary) setSummary(response.summary);
      if (response.duration_seconds) setElapsed(response.duration_seconds);
      speakMessages(response.messages);
    } catch (caught) {
      setMessages((current) => current.filter((message) => message !== optimistic));
      setInput(text);
      setError(caught instanceof Error ? caught.message : "The agent could not process that response.");
    } finally {
      setSending(false);
    }
  }

  async function endCall() {
    if (!callId || done || sending) return;
    setSending(true);
    setError(null);
    recognitionRef.current?.stop();
    setListening(false);
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    try {
      const response = await clientFetch<SimulatorResponse>(`/simulator/sessions/${callId}/end`, { method: "POST" });
      setMessages((current) => [...current, ...response.messages]);
      setQuickReplies([]);
      setTools(response.tools);
      setState("done");
      setDone(true);
      if (response.summary) setSummary(response.summary);
      if (response.duration_seconds) setElapsed(response.duration_seconds);
      speakMessages(response.messages);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not end the call.");
    } finally {
      setSending(false);
    }
  }

  function resetCall() {
    recognitionRef.current?.stop();
    setListening(false);
    setCallId(null);
    setStartedJourney(null);
    setMessages([]);
    setQuickReplies([]);
    setTools([]);
    setSummary(null);
    setDone(false);
    setElapsed(0);
    setError(null);
    setState("idle");
    setProgress({ answered: 0, total: 7 });
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
  }

  function startListening() {
    if (typeof window === "undefined" || listening) return;
    const speechWindow = window as typeof window & {
      SpeechRecognition?: new () => RecognitionLike;
      webkitSpeechRecognition?: new () => RecognitionLike;
    };
    const Recognition = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
    if (!Recognition) {
      setError("Speech recognition is not available in this browser. Type the passenger response instead.");
      return;
    }
    const recognition = new Recognition();
    recognition.lang = speechLanguage(language);
    recognition.interimResults = false;
    recognition.continuous = false;
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      setInput(transcript);
      void sendText(transcript);
    };
    recognition.onerror = () => {
      setListening(false);
      setError("I could not hear that. Try again, or type the response.");
    };
    recognition.onend = () => setListening(false);
    recognitionRef.current?.stop();
    recognitionRef.current = recognition;
    setListening(true);
    try {
      recognition.start();
    } catch {
      setListening(false);
      setError("I could not start listening. Try again, or type the response.");
    }
  }

  async function placeLiveCall() {
    if (!selected || !livePhone.trim() || !liveConfirm) return;
    setLiveLoading(true);
    setLiveError(null);
    setLiveCallId(null);
    try {
      const response = await clientFetch<{ call: { id: string }; message: string }>("/calls/live", {
        method: "POST",
        body: JSON.stringify({
          journey_id: selected.id,
          phone_number: livePhone.trim(),
          language,
          confirm: true,
        }),
      });
      setLiveCallId(response.call.id);
    } catch (caught) {
      setLiveError(caught instanceof Error ? caught.message : "Could not place the live call.");
    } finally {
      setLiveLoading(false);
    }
  }

  if (!journeys.length) {
    return (
      <div className="card inline-empty">
        <AlertTriangle size={18} /> No completed journeys with consent are available to call.
      </div>
    );
  }

  return (
    <div className="simulator-layout">
      <div className="simulator-left">
        {!active ? (
          <section className="card setup-card">
            <div className="card-head compact">
              <div>
                <div className="card-kicker">
                  <Sparkles size={14} /> Simulator setup
                </div>
                <h2 className="card-title">Rehearse the call</h2>
              </div>
              <Badge tone="neutral">No real number</Badge>
            </div>

            <label className="field">
              <span>Journey</span>
              <select value={selectedId} onChange={(event) => chooseJourney(event.target.value)}>
                {journeys.map((journey) => (
                  <option key={journey.id} value={journey.id}>
                    {journey.passenger.name} · {journey.route} · {formatShortDate(journey.completed_at)}
                    {journey.last_call ? " · called" : " · ready"}
                  </option>
                ))}
              </select>
            </label>

            {selected && (
              <div className="journey-preview">
                <span className="avatar avatar-warm">{selected.passenger.initials}</span>
                <div>
                  <strong>{selected.passenger.name}</strong>
                  <span>
                    {selected.route} · {selected.service_name}
                  </span>
                  <small>
                    {selected.delay_minutes > 0 ? `${selected.delay_minutes} min delay` : "On time"} ·{" "}
                    {selected.passenger.preferred_language_label}
                  </small>
                </div>
              </div>
            )}

            <div className="field">
              <span>Start language</span>
              <div className="language-chips">
                {LANGUAGES.map((item) => (
                  <button
                    key={item.value}
                    type="button"
                    className={`language-chip ${language === item.value ? "active" : ""}`}
                    aria-pressed={language === item.value}
                    onClick={() => setLanguage(item.value)}
                  >
                    <span>{item.native}</span>
                    <small>{item.label}</small>
                  </button>
                ))}
              </div>
            </div>

            <button
              type="button"
              className="toggle-row"
              aria-pressed={voiceEnabled}
              onClick={() => setVoiceEnabled((value) => !value)}
            >
              <span className={`toggle ${voiceEnabled ? "on" : ""}`}>
                <span />
              </span>
              <span>
                <strong>Browser voice</strong>
                <small>Speak agent turns aloud · {selectedLanguage.label}</small>
              </span>
              {voiceEnabled ? <Volume2 size={16} /> : <VolumeX size={16} />}
            </button>

            <button type="button" className="button button-primary button-wide" onClick={startCall} disabled={starting}>
              {starting ? <Loader2 size={16} className="spin" /> : <PhoneCall size={16} />}
              {starting ? "Connecting…" : "Start simulated call"}
            </button>
            <p className="fine-print">
              This starts a mock conversation in the local database. No phone number is dialled and no Bolna credit
              is used.
            </p>
            {error && <div className="inline-error">{error}</div>}
          </section>
        ) : (
          <section className={`phone-card ${done ? "phone-done" : ""}`}>
            <div className="phone-top">
              <span className="phone-brand">
                <Headphones size={13} /> SAHYADRI · VOICE
              </span>
              <span className="phone-signal">
                <span />
                <span />
                <span />
              </span>
            </div>
            <div className="phone-avatar-wrap">
              <div className={`call-pulse ${done ? "stopped" : ""}`} />
              <span className="phone-avatar">P</span>
            </div>
            <div className="phone-name">Priya</div>
            <div className="phone-role">AI assistant · Sahyadri Roadways</div>
            <div className="phone-status">
              <span className={`live-dot ${done ? "muted" : ""}`} />
              {done ? "Call ended" : state === "consent" ? "Ringing · awaiting answer" : "In conversation"}
            </div>
            <div className="phone-timer">{formatClock(elapsed)}</div>
            {!done && (
              <div className="waveform" aria-hidden="true">
                {Array.from({ length: 26 }).map((_, index) => (
                  <span key={index} style={{ animationDelay: `${(index % 7) * 90}ms` }} />
                ))}
              </div>
            )}
            {done && (
              <div className="phone-done-mark">
                <Check size={17} /> Feedback saved
              </div>
            )}
            <div className="phone-controls">
              <button
                type="button"
                className="phone-control"
                onClick={() => {
                  setVoiceEnabled((value) => !value);
                  if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
                }}
                aria-label={voiceEnabled ? "Mute agent voice" : "Unmute agent voice"}
              >
                {voiceEnabled ? <Volume2 size={18} /> : <VolumeX size={18} />}
                <span>{voiceEnabled ? "Mute" : "Voice"}</span>
              </button>
              <button
                type="button"
                className="phone-control phone-end"
                onClick={done ? resetCall : endCall}
                disabled={!done && sending}
                aria-label={done ? "Start another call" : "End call"}
              >
                {done ? <RefreshIcon /> : <PhoneOff size={18} />}
                <span>{done ? "Again" : "End"}</span>
              </button>
              <button
                type="button"
                className="phone-control"
                onClick={startListening}
                disabled={done || sending || listening}
                aria-pressed={listening}
              >
                <Mic size={18} />
                <span>{listening ? "Listening" : "Speak"}</span>
              </button>
            </div>
            <div className="phone-footnote">
              <span>Mock call</span>
              <span>{startedJourney?.passenger.phone_masked}</span>
            </div>
          </section>
        )}

        {active && (
          <section className="call-progress-card">
            <div className="call-progress-top">
              <span>Feedback captured</span>
              <strong>
                {progress.answered} / {progress.total}
              </strong>
            </div>
            <div className="progress-track">
              <span style={{ width: `${(progress.answered / progress.total) * 100}%` }} />
            </div>
            <div className="call-progress-foot">
              <span>
                <Wrench size={12} /> {tools.length} agent tools
              </span>
              <span>
                <Globe2 size={12} /> {selectedLanguage.label}
              </span>
            </div>
          </section>
        )}

        <section className="card live-card">
          <div className="card-head compact">
            <div>
              <div className="card-kicker">
                <Radio size={14} /> Live calling
              </div>
              <h2 className="card-title">Test through Bolna</h2>
            </div>
            <Badge tone={integration.bolna.configured ? "success" : "warning"} dot>
              {integration.bolna.configured ? "Configured" : "Not configured"}
            </Badge>
          </div>
          {!integration.bolna.configured ? (
            <div className="live-locked">
              <p>{integration.bolna.message}</p>
              <code>BOLNA_API_KEY</code>
              <code>BOLNA_AGENT_ID</code>
              <Link href="/settings#integrations" className="text-link">
                Connection settings <ChevronRight size={13} />
              </Link>
            </div>
          ) : !integration.live_call_ready ? (
            <div className="live-locked">
              <p>
                Live calling is configured, but public calls stay locked until a single test number is set in
                <code>TEST_PHONE_NUMBER</code>.
              </p>
              <Link href="/settings#integrations" className="text-link">
                Connection settings <ChevronRight size={13} />
              </Link>
            </div>
          ) : (
            <div className="live-form">
              <label className="field">
                <span>Real test number</span>
                <input
                  value={livePhone}
                  onChange={(event) => setLivePhone(event.target.value)}
                  placeholder="+919876543210"
                  inputMode="tel"
                />
              </label>
              <label className="check-row">
                <input
                  type="checkbox"
                  checked={liveConfirm}
                  onChange={(event) => setLiveConfirm(event.target.checked)}
                />
                <span>I confirm this is a consented test number. Bolna credit will be used.</span>
              </label>
              <button
                type="button"
                className="button button-ghost button-wide"
                onClick={placeLiveCall}
                disabled={liveLoading || !livePhone.trim() || !liveConfirm}
              >
                {liveLoading ? <Loader2 size={15} className="spin" /> : <PhoneCall size={15} />}
                {liveLoading ? "Placing call…" : "Place live test call"}
              </button>
              {liveError && <div className="inline-error">{liveError}</div>}
              {liveCallId && (
                <Link href={`/calls/${liveCallId}`} className="call-created-note">
                  <CheckCircle2 size={15} /> Call queued · open the record <ArrowRight size={13} />
                </Link>
              )}
            </div>
          )}
        </section>
      </div>

      <section className="card transcript-panel">
        <div className="card-head compact transcript-head">
          <div>
            <div className="card-kicker">
              <Headphones size={14} /> {active ? "Live transcript" : "What happens on the call"}
            </div>
            <h2 className="card-title">
              {active ? (done ? "Call complete" : "Priya is listening") : "A two-minute conversation"}
            </h2>
          </div>
          {active ? (
            <Badge tone={done ? "success" : "accent"} dot>
              {done ? "Completed" : "Live"}
            </Badge>
          ) : (
            <Badge tone="neutral">English · हिंदी · मराठी</Badge>
          )}
        </div>

        {active && error && (
          <div className="inline-error" role="alert">
            {error}
          </div>
        )}

        {!active ? (
          <div className="simulator-intro">
            <div className="intro-mark">
              <span className="intro-bubble">Hi! मैं Priya बोल रही हूँ.</span>
              <span className="intro-caption">Priya · AI assistant</span>
            </div>
            <h3>One call. Seven signals.</h3>
            <p>
              The agent introduces itself, checks the journey context, asks for an overall rating and six service
              ratings, follows up on complaints and answers company questions from the FAQ tool.
            </p>
            <div className="intro-steps">
              <div>
                <span>01</span>
                <strong>Personalise</strong>
                <p>Uses the passenger&apos;s name, route and delay from the journey tool.</p>
              </div>
              <div>
                <span>02</span>
                <strong>Listen</strong>
                <p>Accepts English, Hindi and Marathi — including natural mid-sentence switches.</p>
              </div>
              <div>
                <span>03</span>
                <strong>Close the loop</strong>
                <p>Flags complaints, offers a callback and saves structured feedback to the dashboard.</p>
              </div>
            </div>
            <div className="intro-note">
              <AlertTriangle size={15} /> This is a clearly labelled simulation. The live Bolna adapter is ready for a
              real test number when credentials are configured.
            </div>
          </div>
        ) : (
          <>
            {done && summary && (
              <div className="call-summary-banner">
                <span className="call-summary-icon">
                  <CheckCircle2 size={19} />
                </span>
                <div>
                  <strong>Feedback saved to the dashboard</strong>
                  <p>{summary}</p>
                </div>
                {callId && (
                  <Link href={`/calls/${callId}`} className="button button-primary button-small">
                    Open call record <ArrowRight size={14} />
                  </Link>
                )}
              </div>
            )}

            <div className="live-transcript" ref={transcriptRef} aria-live="polite">
              {messages.map((message, index) => (
                <div className={`sim-message ${message.speaker}`} key={`${message.speaker}-${index}`}>
                  <span className={`sim-avatar ${message.speaker}`}>
                    {message.speaker === "agent" ? <PhoneCall size={14} /> : startedJourney?.passenger.initials ?? "P"}
                  </span>
                  <div className="sim-bubble-wrap">
                    <div className="sim-bubble-meta">
                      <strong>{message.speaker === "agent" ? "Priya" : startedJourney?.passenger.name ?? "Passenger"}</strong>
                      <span>{LANGUAGES.find((item) => item.value === message.language)?.label ?? message.language}</span>
                      {message.speaker === "agent" && (
                        <button
                          type="button"
                          className="bubble-audio"
                          onClick={() => speak(message.text, message.language)}
                          aria-label="Replay agent message"
                        >
                          <Volume2 size={12} />
                        </button>
                      )}
                    </div>
                    <div className="sim-bubble">{message.text}</div>
                  </div>
                </div>
              ))}
              {sending && (
                <div className="sim-message agent">
                  <span className="sim-avatar agent">
                    <PhoneCall size={14} />
                  </span>
                  <div className="typing-bubble">
                    <span />
                    <span />
                    <span />
                  </div>
                </div>
              )}
            </div>

            {!done && (
              <div className="quick-replies">
                {quickReplies.map((reply) => (
                  <button
                    key={reply}
                    type="button"
                    onClick={() => sendText(reply)}
                    disabled={sending}
                    className="quick-reply"
                  >
                    {reply}
                  </button>
                ))}
              </div>
            )}

            {!done ? (
              <form
                className="composer"
                onSubmit={(event) => {
                  event.preventDefault();
                  void sendText(input);
                }}
              >
                <button
                  type="button"
                  className={`composer-mic ${listening ? "listening" : ""}`}
                  onClick={startListening}
                  disabled={listening || sending}
                  aria-pressed={listening}
                  aria-label="Speak as the passenger"
                  title="Speak as the passenger"
                >
                  <Mic size={17} />
                </button>
                <input
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  placeholder="Type the passenger response…"
                  aria-label="Passenger response"
                  readOnly={sending}
                />
                <button
                  type="submit"
                  className="composer-send"
                  disabled={!input.trim() || sending}
                  aria-label="Send passenger response"
                >
                  <Send size={16} />
                </button>
              </form>
            ) : (
              <div className="transcript-done">
                <span>
                  <CheckCircle2 size={15} /> Conversation complete. The call record is ready.
                </span>
                <button type="button" className="text-button" onClick={resetCall}>
                  Start another
                </button>
              </div>
            )}
          </>
        )}

        {active && tools.length > 0 && (
          <div className="tool-trace">
            <span className="tool-trace-label">
              <Wrench size={13} /> Agent tools
            </span>
            {tools.slice(-4).map((tool, index) => (
              <span className="tool-pill" key={`${tool.tool}-${index}`}>
                <Check size={11} /> {tool.label} <small>{tool.latency_ms}ms</small>
              </span>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function RefreshIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M21 12a9 9 0 1 1-2.64-6.36" strokeLinecap="round" />
      <path d="M21 3v6h-6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
