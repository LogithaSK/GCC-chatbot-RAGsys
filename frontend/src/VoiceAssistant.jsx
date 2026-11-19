import { useEffect, useRef } from "react";

function formatDuration(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

export default function VoiceAssistant({
  messages,
  input,
  setInput,
  loading,
  error,
  isListening,
  speechError,
  isTranscribing,
  recordingSeconds,
  speakResponses,
  onSpeakResponsesChange,
  isSpeaking,
  onStopSpeaking,
  onStartListening,
  onStopListening,
  onSend,
  onBack,
}) {
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  return (
    <main className="voice-page">
      <header className="voice-page-header">
        <button type="button" className="voice-back-button" onClick={onBack}>
          <span aria-hidden="true">←</span> Back to Chat
        </button>
        <div className="voice-page-brand">
          <span className="brand-emblem small">G</span>
          <span>GCC Voice Assistant</span>
        </div>
        <span className="voice-header-tag">PUBLIC GRIEVANCE SUPPORT</span>
      </header>

      <section className="voice-page-content">
        <div className="voice-intro">
          <div className="voice-page-eyebrow">YOUR CIVIC INFORMATION ASSISTANT</div>
          <h1>How can I help you today?</h1>
          <p>Speak your question about Greater Chennai Corporation services.</p>
        </div>

        <div className="voice-conversation" aria-live="polite">
          {messages.length === 0 ? (
            <div className="voice-empty-state">
              <span className="voice-empty-icon" aria-hidden="true">✦</span>
              <strong>Your conversation will appear here</strong>
              <span>Tap the microphone and ask your question.</span>
            </div>
          ) : (
            messages.map((message) => (
              <article className={`voice-message ${message.role}`} key={message.id}>
                <span className="voice-message-role">
                  {message.role === "assistant" ? "GCC ASSIST" : "YOU"}
                </span>
                <p>{message.content}</p>
              </article>
            ))
          )}
          {loading && (
            <div className="voice-processing" role="status">
              <span className="voice-processing-dot" /> Looking through the GCC knowledge base…
            </div>
          )}
          {error && <div className="voice-page-error" role="alert">{error}</div>}
          <div ref={endRef} />
        </div>

        <div className="voice-controls-panel">
          <div className="voice-speech-options">
            <label className="voice-speak-toggle">
              <input
                type="checkbox"
                checked={speakResponses}
                onChange={(event) => onSpeakResponsesChange(event.target.checked)}
              />
              <span>Speak answers aloud</span>
            </label>
            {isSpeaking && (
              <button type="button" className="voice-stop-speaking" onClick={onStopSpeaking}>
                Stop speaking
              </button>
            )}
          </div>
          <div className={`voice-mic-orbit${isListening ? " active" : ""}`}>
            <button
              type="button"
              className={`voice-main-mic${isListening ? " listening" : ""}${isTranscribing ? " transcribing" : ""}`}
              onClick={isListening ? onStopListening : onStartListening}
              disabled={loading || isTranscribing}
              aria-label={
                isListening
                  ? "Stop recording"
                  : isTranscribing
                    ? "Transcribing"
                    : "Start recording"
              }
              aria-pressed={isListening}
            >
              {isListening ? (
                <span className="voice-stop-symbol" aria-hidden="true">■</span>
              ) : (
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2z" />
                </svg>
              )}
            </button>
          </div>
          <strong role="status" aria-live="polite">
            {isListening ? (
              <span className="voice-recording-status">
                <span className="voice-rec-dot" aria-hidden="true" />
                Recording
                <span className="voice-rec-time">{formatDuration(recordingSeconds)}</span>
              </span>
            ) : isTranscribing ? (
              "Transcribing…"
            ) : isSpeaking ? (
              "Speaking the answer…"
            ) : loading ? (
              "Preparing your answer…"
            ) : (
              "Tap to speak"
            )}
          </strong>
          <span className="voice-control-hint">
            {isListening
              ? "Tap the microphone again to stop recording."
              : isTranscribing
                ? "Converting your speech to text…"
                : "Tap the microphone, speak, then tap again to stop. You can edit the text before sending."}
          </span>

          <label className="voice-transcript-label" htmlFor="voice-transcript">YOUR QUESTION</label>
          <textarea
            id="voice-transcript"
            className="voice-transcript-input"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Your recognized speech will appear here. You can edit it before sending."
            rows={3}
            disabled={loading || isListening || isTranscribing}
          />
          <button
            type="button"
            className="voice-send-button"
            onClick={onSend}
            disabled={!input.trim() || loading || isListening || isTranscribing}
          >
            {loading ? "Processing…" : "Send question"}
            <span aria-hidden="true">→</span>
          </button>
          {speechError && <div className="voice-page-error" role="alert">{speechError}</div>}
        </div>
      </section>
      <footer className="voice-page-footer">
        <span>GCC Assist · Information from the configured grievance knowledge base</span>
        <span>Powered by Qwen AI</span>
      </footer>
    </main>
  );
}
