"use client";

import { useEffect, useRef, useState } from "react";
import { Keyboard, Mic, RotateCcw, Square } from "lucide-react";

import styles from "@/components/conductor.module.css";
import { clientUpload } from "@/lib/api";
import type { TranscriptionResult } from "@/lib/conductor";

const MAX_SECONDS = 30;
const LANGUAGE_NAMES: Record<string, string> = {
  "hi-IN": "Hindi",
  "mr-IN": "Marathi",
  "kn-IN": "Kannada",
  "en-IN": "English",
  hi: "Hindi",
  mr: "Marathi",
  kn: "Kannada",
  en: "English",
};

function languageName(code: string | null): string | null {
  if (!code) return null;
  return LANGUAGE_NAMES[code] ?? code;
}

function formatSeconds(value: number): string {
  const minutes = Math.floor(value / 60);
  const seconds = value % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

export function VoiceAlertRecorder({
  value,
  onTranscript,
  disabled = false,
  noun = "alert",
  placeholder,
  emptyTitle = "Tap the mic to speak",
  hint = "Speak in Hindi, Marathi, Kannada or English. We transcribe it automatically.",
}: {
  value: string;
  onTranscript: (text: string) => void;
  disabled?: boolean;
  noun?: string;
  placeholder?: string;
  emptyTitle?: string;
  hint?: string;
}) {
  const [phase, setPhase] = useState<"idle" | "recording" | "transcribing">(
    "idle",
  );
  const [seconds, setSeconds] = useState(0);
  const [language, setLanguage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<"speak" | "type">("speak");
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const intervalRef = useRef<number | null>(null);
  const stopTimerRef = useRef<number | null>(null);
  const mountedRef = useRef(true);

  function clearTimers() {
    if (intervalRef.current !== null) {
      window.clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    if (stopTimerRef.current !== null) {
      window.clearTimeout(stopTimerRef.current);
      stopTimerRef.current = null;
    }
  }

  function releaseStream() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }

  useEffect(() => {
    return () => {
      mountedRef.current = false;
      clearTimers();
      const recorder = recorderRef.current;
      if (recorder && recorder.state !== "inactive") recorder.stop();
      releaseStream();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function upload(chunks: Blob[], mimeType: string) {
    releaseStream();
    recorderRef.current = null;
    if (chunks.length === 0) {
      if (mountedRef.current) {
        setPhase("idle");
        setError("Nothing was recorded. Try again.");
      }
      return;
    }
    const extension = mimeType.includes("mp4")
      ? "m4a"
      : mimeType.includes("ogg")
        ? "ogg"
        : "webm";
    const form = new FormData();
    form.append("file", new Blob(chunks, { type: mimeType }), `alert.${extension}`);
    try {
      const result = await clientUpload<TranscriptionResult>(
        "/conductor/transcribe",
        form,
      );
      if (!mountedRef.current) return;
      onTranscript(result.text);
      setLanguage(result.language);
      setError(null);
    } catch (cause) {
      if (!mountedRef.current) return;
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not transcribe that recording.",
      );
    } finally {
      if (mountedRef.current) setPhase("idle");
    }
  }

  async function startRecording() {
    setError(null);
    setLanguage(null);
    if (
      typeof MediaRecorder === "undefined" ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      setMode("type");
      setError(`This browser cannot record audio. Type the ${noun} instead.`);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const candidates = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/mp4",
      ];
      const mimeType = candidates.find((type) =>
        MediaRecorder.isTypeSupported(type),
      );
      const recorder = new MediaRecorder(
        stream,
        mimeType ? { mimeType } : undefined,
      );
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        void upload(chunksRef.current, recorder.mimeType || "audio/webm");
      };
      streamRef.current = stream;
      recorderRef.current = recorder;
      recorder.start(250);
      setPhase("recording");
      setSeconds(0);
      intervalRef.current = window.setInterval(
        () => setSeconds((current) => Math.min(MAX_SECONDS, current + 1)),
        1000,
      );
      stopTimerRef.current = window.setTimeout(stopRecording, MAX_SECONDS * 1000);
    } catch (cause) {
      releaseStream();
      setMode("type");
      setError(
        cause instanceof Error && cause.name === "NotAllowedError"
          ? `Microphone permission was denied. Type the ${noun} instead.`
          : `Could not start the microphone. Type the ${noun} instead.`,
      );
    }
  }

  function stopRecording() {
    clearTimers();
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      setPhase("transcribing");
      recorder.stop();
    } else {
      setPhase("idle");
    }
  }

  const detected = languageName(language);

  return (
    <div className={styles.voiceRecorder}>
      <div className={styles.voiceTabs} role="group" aria-label="Alert input method">
        <button
          type="button"
          className={`${styles.voiceTab} ${
            mode === "speak" ? styles.voiceTabActive : ""
          }`}
          aria-pressed={mode === "speak"}
          onClick={() => setMode("speak")}
          disabled={phase !== "idle"}
        >
          <Mic size={13} /> Speak
        </button>
        <button
          type="button"
          className={`${styles.voiceTab} ${
            mode === "type" ? styles.voiceTabActive : ""
          }`}
          aria-pressed={mode === "type"}
          onClick={() => setMode("type")}
          disabled={phase !== "idle"}
        >
          <Keyboard size={13} /> Type
        </button>
      </div>

      {mode === "type" ? (
        <textarea
          className={styles.textarea}
          value={value}
          onChange={(event) => {
            onTranscript(event.target.value);
            setLanguage(null);
          }}
          maxLength={2000}
          rows={3}
          placeholder={placeholder ?? `Type the ${noun}`}
          aria-label={`${noun[0].toUpperCase()}${noun.slice(1)} text`}
        />
      ) : (
        <div className={styles.voiceRow}>
          <button
            type="button"
            className={`${styles.micButton} ${
              phase === "recording" ? styles.micRecording : ""
            }`}
            onClick={
              phase === "recording" ? stopRecording : () => void startRecording()
            }
            disabled={disabled || phase === "transcribing"}
            aria-label={
              phase === "recording"
                ? `Stop recording the ${noun}`
                : `Record the ${noun}`
            }
            aria-busy={phase === "transcribing"}
          >
            {phase === "recording" ? <Square size={22} /> : <Mic size={24} />}
          </button>
          <div className={styles.voiceCopy}>
            <strong>
              {phase === "recording"
                ? `Listening… ${formatSeconds(seconds)}`
                : phase === "transcribing"
                  ? "Transcribing…"
                  : value
                    ? `${noun[0].toUpperCase()}${noun.slice(1)} recorded`
                    : emptyTitle}
            </strong>
            <span>
              {phase === "recording"
                ? "Tap the square to stop. Maximum 30 seconds."
                : value
                  ? value
                  : hint}
            </span>
          </div>
          {value && phase === "idle" ? (
            <button
              type="button"
              className={styles.voiceAgain}
              onClick={() => void startRecording()}
              disabled={disabled}
            >
              <RotateCcw size={13} /> Record again
            </button>
          ) : null}
        </div>
      )}

      {detected ? (
        <span className={styles.voiceLanguage}>Detected: {detected}</span>
      ) : null}
      {error ? (
        <p className={styles.voiceError} role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}
