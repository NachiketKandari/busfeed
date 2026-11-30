import styles from "@/components/ops.module.css";

/**
 * Provider-hosted call recording. The audio stays with the provider; this only
 * renders the link that arrived in the end-of-call webhook.
 */
export function CallRecording({
  url,
  durationSeconds,
}: {
  url: string | null;
  durationSeconds?: number | null;
}) {
  if (!url) return null;

  return (
    <div className={styles.recording}>
      <div className={styles.recordingHead}>
        <span className={styles.recordingLabel}>Call recording</span>
        {durationSeconds ? (
          <span className={styles.recordingMeta}>{durationSeconds}s</span>
        ) : null}
      </div>
      <audio
        className={styles.recordingAudio}
        controls
        preload="none"
        src={url}
      >
        Your browser cannot play this recording.
      </audio>
      <a
        className={styles.recordingLink}
        href={url}
        target="_blank"
        rel="noreferrer"
      >
        Open recording in a new tab
      </a>
    </div>
  );
}
