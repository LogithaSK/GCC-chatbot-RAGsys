import {
  useState,
  useRef,
  useEffect,
  useLayoutEffect,
  useMemo,
} from "react";
import "./App.css";
import VoiceAssistant from "./VoiceAssistant.jsx";
import {
  createConversation,
  createMessage,
  makeTitle,
  loadStore,
  saveStore,
  formatTime,
} from "./conversationStore";

// Empty by default: requests go to /api/... and the Vite dev proxy forwards them
// to FastAPI. Set VITE_API_URL (e.g. http://127.0.0.1:8000) for a separate deployment.
const API_URL = import.meta.env.VITE_API_URL ?? "";

// Every conversation gets its own session id so the backend keeps separate memory.
const newSessionId = () => `gcc-web-${crypto.randomUUID()}`;

const suggestions = [
  {
    icon: "🗑️",
    title: "Garbage & Waste",
    question: "How can I report garbage burning?",
  },
  {
    icon: "🛣️",
    title: "Roads & Footpaths",
    question: "How can I report a pothole?",
  },
  {
    icon: "💡",
    title: "Street Lights",
    question: "A streetlight is not working. What should I do?",
  },
  {
    icon: "📋",
    title: "Track Complaint",
    question: "How can I track my complaint?",
  },
];

const MAX_INPUT_HEIGHT = 160;

// Composer placeholder follows the selected response language.
const PLACEHOLDERS = {
  en: "Ask about a civic issue...",
  ta: "குடிமைப் பிரச்சினை பற்றி கேளுங்கள்...",
  tanglish: "Oru civic issue pathi kelunga...",
};

function App() {
  const [store, setStore] = useState(() => loadStore(newSessionId));
  const [input, setInput] = useState("");
  const [language, setLanguage] = useState("en");
  const [pendingIds, setPendingIds] = useState([]);
  const [errors, setErrors] = useState({});
  const [confirmDeleteId, setConfirmDeleteId] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [isListening, setIsListening] = useState(false);
  const [speechError, setSpeechError] = useState("");
  const [currentPage, setCurrentPage] = useState("chat");
  const [showVoiceExitConfirm, setShowVoiceExitConfirm] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [speakResponses, setSpeakResponses] = useState(true);
  const [isSpeaking, setIsSpeaking] = useState(false);

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);
  const recognitionRef = useRef(null);
  // Synchronous guard against double sends in the same conversation.
  const pendingRef = useRef(new Set());
  const stopTimeoutRef = useRef(null);
  const currentPageRef = useRef(currentPage);
  const speakResponsesRef = useRef(speakResponses);
  const isSpeakingRef = useRef(false);
  const utteranceRef = useRef(null);

  // Keep async browser callbacks aligned with the latest UI settings.
  useEffect(() => {
    currentPageRef.current = currentPage;
    speakResponsesRef.current = speakResponses;
  }, [currentPage, speakResponses]);

  const { conversations, activeId } = store;

  const activeConversation = useMemo(
    () => conversations.find((item) => item.id === activeId) ?? null,
    [conversations, activeId]
  );
  const messages = useMemo(
    () => activeConversation?.messages ?? [],
    [activeConversation]
  );
  const loading = pendingIds.includes(activeId);
  const error = errors[activeId] ?? "";

  // Sidebar list: saved conversations only, newest activity first.
  const history = useMemo(
    () =>
      conversations
        .filter((item) => item.messages.length > 0)
        .sort((a, b) => b.updatedAt - a.updatedAt),
    [conversations]
  );

  // Persist after every change (including answers that arrive later).
  useEffect(() => {
    saveStore(store);
  }, [store]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, loading, activeId]);

  // Auto-grow the textarea up to MAX_INPUT_HEIGHT, then scroll inside it.
  useLayoutEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_INPUT_HEIGHT)}px`;
    el.style.overflowY =
      el.scrollHeight > MAX_INPUT_HEIGHT ? "auto" : "hidden";
  }, [input]);

  // Close the mobile drawer with Escape.
  useEffect(() => {
    if (!sidebarOpen) return;
    const onKeyDown = (event) => {
      if (event.key === "Escape") setSidebarOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [sidebarOpen]);

  // Release the microphone if the component is removed mid-recording.
  useEffect(() => {
    return () => {
      window.clearTimeout(stopTimeoutRef.current);
      recognitionRef.current?.abort();
    };
  }, []);

  // Recording duration counter (runs only while recording).
  useEffect(() => {
    if (!isListening) return;
    const timer = window.setInterval(
      () => setRecordingSeconds((seconds) => seconds + 1),
      1000
    );
    return () => window.clearInterval(timer);
  }, [isListening]);

  // Update one conversation by id, wherever it is. If it was deleted in the
  // meantime nothing happens, so late answers never resurrect it.
  function updateConversation(id, change) {
    setStore((previous) => ({
      ...previous,
      conversations: previous.conversations.map((item) =>
        item.id === id ? change(item) : item
      ),
    }));
  }

  function setConversationError(id, message) {
    setErrors((previous) => {
      const next = { ...previous };
      if (message) next[id] = message;
      else delete next[id];
      return next;
    });
  }

  function stopSpeaking() {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    utteranceRef.current = null;
    isSpeakingRef.current = false;
    setIsSpeaking(false);
  }

  function speakAnswer(answer) {
    if (
      !speakResponsesRef.current ||
      !("speechSynthesis" in window) ||
      !answer
    ) {
      setIsSpeaking(false);
      isSpeakingRef.current = false;
      return;
    }

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(answer);
    utterance.lang = "en-IN";
    utterance.rate = 1;
    utterance.pitch = 1;
    utteranceRef.current = utterance;
    isSpeakingRef.current = true;
    setIsSpeaking(true);

    const finishSpeaking = () => {
      if (utteranceRef.current !== utterance) return;
      utteranceRef.current = null;
      isSpeakingRef.current = false;
      setIsSpeaking(false);
    };
    utterance.onend = finishSpeaking;
    utterance.onerror = finishSpeaking;
    window.speechSynthesis.speak(utterance);
  }

  // Manual recording only. Recording starts when the user taps the microphone
  // and ends when they tap it again. The browser's speech recognition then
  // finalises the transcript, which is placed in the editable question box.
  // Nothing is sent to the chatbot until the user clicks "Send question".
  function startVoiceInput() {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setSpeechError(
        "Voice input is not supported in this browser. Please use the latest Google Chrome or Microsoft Edge."
      );
      return;
    }

    // One recording / transcription at a time.
    if (recognitionRef.current || isTranscribing || loading) return;

    setSpeechError("");
    stopSpeaking();

    const recognition = new SpeechRecognition();

    // Keep any text already in the box and append the new speech to it.
    const startingInput = input.trim();

    let finalTranscript = "";
    let latestTranscript = "";
    let hadError = false;

    recognition.lang = "en-IN";
    // Stay open until the user taps stop (no automatic end on silence).
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      setRecordingSeconds(0);
      setIsListening(true);
    };

    recognition.onresult = (event) => {
      const results = Array.from(event.results);

      // Rebuild the complete transcript instead of appending
      // repeated interim recognition updates.
      const finalParts = results
        .filter((result) => result.isFinal)
        .map((result) => result[0]?.transcript || "");

      const interimParts = results
        .filter((result) => !result.isFinal)
        .map((result) => result[0]?.transcript || "");

      finalTranscript = finalParts.join(" ").trim();

      latestTranscript = [...finalParts, ...interimParts]
        .join(" ")
        .replace(/\s+/g, " ")
        .trim();

      if (latestTranscript) {
        setInput([startingInput, latestTranscript].filter(Boolean).join(" "));
        setSpeechError("");
      }
    };

    recognition.onerror = (event) => {
      if (event.error === "aborted") return;
      hadError = true;

      if (
        event.error === "not-allowed" ||
        event.error === "service-not-allowed"
      ) {
        setSpeechError(
          "Microphone access was blocked. Allow microphone permission in your browser and try again."
        );
      } else if (event.error === "audio-capture") {
        setSpeechError(
          "No microphone was found. Connect a microphone and try again."
        );
      } else if (event.error === "no-speech") {
        setSpeechError("No speech was detected. Please try speaking again.");
      } else if (event.error === "network") {
        setSpeechError(
          "A network problem stopped the transcription. Check your connection and try again."
        );
      } else {
        setSpeechError("Voice input could not be completed. Please try again.");
      }
    };

    recognition.onend = () => {
      window.clearTimeout(stopTimeoutRef.current);
      // Cancelled (user left the voice page): nothing more to do.
      if (recognitionRef.current !== recognition) return;
      recognitionRef.current = null;
      setIsListening(false);
      setIsTranscribing(false);

      // Empty recording: restore the box to what it held before recording.
      if (!hadError && !(finalTranscript || latestTranscript)) {
        setInput(startingInput);
        setSpeechError("No speech was detected. Please tap the microphone and try again.");
      }
      // Otherwise the transcript is already in the editable box for review.
      // It is NOT sent automatically and recording is NOT restarted.
    };

    recognitionRef.current = recognition;

    try {
      recognition.start();
    } catch {
      recognitionRef.current = null;
      setIsListening(false);
      setSpeechError("Voice input could not start. Please try again.");
    }
  }

  // User tapped the microphone again: end recording and wait for the
  // transcript to be finalised ("Transcribing...").
  function stopVoiceInput() {
    const recognition = recognitionRef.current;
    if (!recognition) return;

    setIsListening(false);
    setIsTranscribing(true);

    try {
      recognition.stop();
    } catch {
      recognition.abort();
    }

    // Safety net: never leave the UI stuck in "Transcribing".
    window.clearTimeout(stopTimeoutRef.current);
    stopTimeoutRef.current = window.setTimeout(() => {
      if (recognitionRef.current === recognition) recognition.abort();
    }, 8000);
  }

  // Leaving the voice page: drop the recording without keeping a transcript.
  function cancelVoiceInput() {
    window.clearTimeout(stopTimeoutRef.current);
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    recognition?.abort();
    setIsListening(false);
    setIsTranscribing(false);
  }

  async function sendMessage(text = input) {
    const question = text.trim();

    if (!question || !activeConversation) return;

    // Remember which conversation started this request.
    const conversationId = activeConversation.id;
    const conversationSessionId = activeConversation.sessionId;

    if (pendingRef.current.has(conversationId)) return;

    pendingRef.current.add(conversationId);
    setPendingIds((previous) => [...previous, conversationId]);
    setInput("");
    setConversationError(conversationId, "");

    const userMessage = createMessage("user", question);

    updateConversation(conversationId, (item) => ({
      ...item,
      title: item.messages.length === 0 ? makeTitle(question) : item.title,
      messages: [...item.messages, userMessage],
      updatedAt: userMessage.timestamp,
    }));

    try {
      const response = await fetch(`${API_URL}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
        session_id: conversationSessionId,
        message: userMessage.content,
        language: "en",
        }),
      });

      if (!response.ok) {
        throw new Error(
          `Backend returned HTTP ${response.status}.`
        );
      }

      const data = await response.json();
      setSessionId(data.session_id);

      const answer =
        data.answer ??
        data.response ??
        data.message ??
        data.reply;

      if (typeof answer !== "string" || !answer.trim()) {
        throw new Error(
          "The backend responded, but no answer was found. Check its response format."
        );
      }

      const assistantMessage = createMessage("assistant", answer);

      updateConversation(conversationId, (item) => ({
        ...item,
        messages: [...item.messages, assistantMessage],
        updatedAt: assistantMessage.timestamp,
      }));
      if (currentPageRef.current === "voice") speakAnswer(answer);
    } catch (err) {
      console.error("Chat request failed:", err);

      setConversationError(
        conversationId,
        `${err.message} Make sure the backend is running on port 8000 (uvicorn main:app --reload).`
      );
    } finally {
      pendingRef.current.delete(conversationId);
      setPendingIds((previous) =>
        previous.filter((id) => id !== conversationId)
      );
      // Focus after React re-enables the textarea.
      setTimeout(() => inputRef.current?.focus(), 0);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    sendMessage();
  }

  function startNewChat() {
    // Previous conversations are kept (and keep their backend sessions).
    const fresh = createConversation(newSessionId());

    setStore((previous) => {
      const current = previous.conversations.find(
        (item) => item.id === previous.activeId
      );
      // Already on an empty conversation: just reuse it.
      if (current && current.messages.length === 0) return previous;

      return {
        conversations: [
          ...previous.conversations.filter((item) => item.messages.length > 0),
          fresh,
        ],
        activeId: fresh.id,
      };
    });
    setInput("");
    setSessionId(null);
    setConfirmDeleteId(null);
    setSidebarOpen(false);
    inputRef.current?.focus();
  }

  function selectConversation(id) {
    setStore((previous) => ({
      conversations: previous.conversations.filter(
        (item) => item.id === id || item.messages.length > 0
      ),
      activeId: id,
    }));
    setConfirmDeleteId(null);
    setSidebarOpen(false);
  }

  function deleteConversation(id) {
    const target = conversations.find((item) => item.id === id);
    if (!target) return;

    // Free the server-side memory of this conversation (existing endpoint).
    fetch(`${API_URL}/api/session/${target.sessionId}`, {
      method: "DELETE",
    }).catch(() => {});

    const fresh = createConversation(newSessionId());

    setStore((previous) => {
      const remaining = previous.conversations.filter(
        (item) => item.id !== id
      );
      if (previous.activeId !== id) {
        return { ...previous, conversations: remaining };
      }

      const next = remaining
        .filter((item) => item.messages.length > 0)
        .sort((a, b) => b.updatedAt - a.updatedAt)[0];

      if (next) return { conversations: remaining, activeId: next.id };
      return { conversations: [fresh], activeId: fresh.id };
    });
    setConversationError(id, "");
    setConfirmDeleteId(null);
  }

  function requestBackToChat() {
    cancelVoiceInput();
    stopSpeaking();
    setShowVoiceExitConfirm(true);
  }

  function confirmBackToChat() {
    cancelVoiceInput();
    stopSpeaking();
    setShowVoiceExitConfirm(false);
    setCurrentPage("chat");
  }

  function handleSpeakResponsesChange(enabled) {
    setSpeakResponses(enabled);
    if (!enabled) stopSpeaking();
  }

  if (currentPage === "voice") {
    return (
      <>
        <VoiceAssistant
          messages={messages}
          input={input}
          setInput={setInput}
          loading={loading}
          error={error}
          isListening={isListening}
          speechError={speechError}
          isTranscribing={isTranscribing}
          recordingSeconds={recordingSeconds}
          speakResponses={speakResponses}
          onSpeakResponsesChange={handleSpeakResponsesChange}
          isSpeaking={isSpeaking}
          onStopSpeaking={stopSpeaking}
          onStartListening={startVoiceInput}
          onStopListening={stopVoiceInput}
          onSend={() => sendMessage(input)}
          onBack={requestBackToChat}
        />
        {showVoiceExitConfirm && (
          <div className="voice-confirm-backdrop" role="presentation">
            <section className="voice-confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="voice-exit-title">
              <h2 id="voice-exit-title">Switch to Text Chat?</h2>
              <p>Your voice conversation will be paused. You can continue in the normal chat interface.</p>
              <div className="voice-confirm-actions">
                <button
                  type="button"
                  className="voice-stay-button"
                  onClick={() => setShowVoiceExitConfirm(false)}
                >
                  Stay in Voice
                </button>
                <button type="button" className="voice-switch-button" onClick={confirmBackToChat}>Switch to Chat</button>
              </div>
            </section>
          </div>
        )}
      </>
    );
  }

  return (
    <div className="app-shell">
      {/* Sidebar */}
      {sidebarOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        id="app-sidebar"
        className={`sidebar${sidebarOpen ? " open" : ""}`}
        aria-label="Sidebar"
      >
        <div className="brand">
          <div className="brand-emblem">G</div>

          <div>
            <h1>GCC Assist</h1>
            <p>Public Grievance Support</p>
          </div>
        </div>

        <button
          className="new-chat-button"
          onClick={startNewChat}
        >
          <span>＋</span> New conversation
        </button>

        <div className="sidebar-section">
          <span className="sidebar-label">YOUR ASSISTANT</span>

          <div className="sidebar-link active">
            <span>◉</span>
            <span>Grievance Assistant</span>
          </div>

          <div className="sidebar-link">
            <span>▤</span>
            <span>Complaint Guidance</span>
          </div>

          <div className="sidebar-link">
            <span>⌕</span>
            <span>Find Information</span>
          </div>
        </div>

        <div className="history-section">
          <span className="sidebar-label">RECENT CONVERSATIONS</span>

          {history.length === 0 ? (
            <p className="history-empty">
              Your conversations will appear here.
            </p>
          ) : (
            <ul className="history-list">
              {history.map((item) => (
                <li
                  key={item.id}
                  className={`history-item${
                    item.id === activeId ? " active" : ""
                  }${confirmDeleteId === item.id ? " confirming" : ""}`}
                >
                  {confirmDeleteId === item.id ? (
                    <div className="history-confirm" role="alertdialog" aria-label="Confirm delete">
                      <span>Delete this conversation?</span>
                      <div className="history-confirm-actions">
                        <button
                          type="button"
                          className="danger"
                          onClick={() => deleteConversation(item.id)}
                        >
                          Delete
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <button
                        type="button"
                        className="history-select"
                        onClick={() => selectConversation(item.id)}
                        aria-current={item.id === activeId ? "true" : undefined}
                        title={item.title}
                      >
                        <span className="history-title">{item.title}</span>
                        <span className="history-time">
                          {formatTime(item.updatedAt)}
                        </span>
                      </button>

                      <button
                        type="button"
                        className="history-delete"
                        onClick={() => setConfirmDeleteId(item.id)}
                        aria-label={`Delete conversation: ${item.title}`}
                      >
                        ×
                      </button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="sidebar-bottom">
          <div className="status-indicator">
            <span className="status-dot" />
            <span>Knowledge Assistant</span>
          </div>

          <p className="sidebar-disclaimer">
            Information is provided using the configured
            grievance knowledge base.
          </p>
        </div>
      </aside>

      {/* Main chat area */}
      <main className="main-panel">
        <header className="topbar">
          <div className="mobile-brand">
            <button
              type="button"
              className="menu-button"
              onClick={() => setSidebarOpen((open) => !open)}
              aria-label="Open conversation history"
              aria-expanded={sidebarOpen}
              aria-controls="app-sidebar"
            >
              ☰
            </button>
            <div className="brand-emblem small">G</div>
            <span>GCC Assist</span>
          </div>

          <div className="topbar-context">
            <span className="context-dot" />
            GCC Public Grievance Redressal
          </div>

          <label className="language-control">
            <span>Language</span>

            <select
              value={language}
              onChange={(event) =>
                setLanguage(event.target.value)
              }
              aria-label="Response language"
            >
              <option value="en">English</option>
              <option value="ta">தமிழ்</option>
              <option value="tanglish">Tanglish</option>
            </select>
          </label>
        </header>

        <section className="chat-area">
          {messages.length === 0 ? (
            <div className="welcome-screen">
              <div className="welcome-symbol">
                <span>G</span>
                <span className="welcome-spark">✳</span>
              </div>

              <div className="eyebrow">
                YOUR CIVIC INFORMATION ASSISTANT
              </div>

              <h2>
                How can we help
                <br />
                <span>your neighbourhood?</span>
              </h2>

              <p className="welcome-description">
                Ask questions about civic grievances, complaint
                procedures, and the information available in the
                GCC knowledge base.
              </p>

              <div className="suggestions-heading">
                <span>EXPLORE TOPICS</span>
                <span className="suggestions-line" />
              </div>

              <div className="suggestion-grid">
                {suggestions.map((item) => (
                  <button
                    className="suggestion-card"
                    key={item.title}
                    onClick={() => sendMessage(item.question)}
                    disabled={loading}
                  >
                    <span className="suggestion-icon">
                      {item.icon}
                    </span>

                    <span className="suggestion-copy">
                      <strong>{item.title}</strong>
                      <span>{item.question}</span>
                    </span>

                    <span className="suggestion-arrow">
                      ↗
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="conversation">
              <div className="conversation-heading">
                <span>CONVERSATION</span>

                <button onClick={startNewChat}>
                  New chat
                </button>
              </div>

              {messages.map((message) => (
                <article
                  className={`message-row ${message.role}`}
                  key={message.id}
                >
                  <div
                    className={`message-avatar ${message.role}`}
                  >
                    {message.role === "assistant" ? "G" : "Y"}
                  </div>

                  <div className="message-body">
                    <div className="message-author">
                      {message.role === "assistant"
                        ? "GCC Assist"
                        : "You"}
                    </div>

                    <div className="message-content">
                      {message.content}
                    </div>
                  </div>
                </article>
              ))}

              {loading && (
                <div className="message-row assistant">
                  <div className="message-avatar assistant">
                    G
                  </div>

                  <div className="message-body">
                    <div className="message-author">
                      GCC Assist
                    </div>

                    <div className="typing-indicator">
                      <span />
                      <span />
                      <span />
                      <p>Looking through the knowledge base…</p>
                    </div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}

          {error && (
            <div className="error-banner" role="alert">
              <strong>Unable to get a response</strong>
              <span>{error}</span>
              <button
                onClick={() => setConversationError(activeId, "")}
              >
                Dismiss
              </button>
            </div>
          )}
        </section>

        {/* Message input */}
        <footer className="composer-area">
          <form
            className="composer"
            onSubmit={handleSubmit}
          >
            <textarea
              ref={inputRef}
              value={input}
              onChange={(event) =>
                setInput(event.target.value)
              }
              placeholder={PLACEHOLDERS[language]}
              lang={language === "ta" ? "ta" : "en"}
              aria-label="Your question"
              rows={1}
              disabled={loading}
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey
                ) {
                  event.preventDefault();
                  handleSubmit(event);
                }
              }}
            />

            <button
              className={`voice-button${isListening ? " listening" : ""}`}
              type="button"
              onClick={() => {
                setSpeechError("");
                setCurrentPage("voice");
              }}
              disabled={loading}
              aria-label="Open Voice Assistant"
              title="Open Voice Assistant"
            >
              {
                <svg
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="currentColor"
                  aria-hidden="true"
                >
                  <path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2z" />
                </svg>
              }
            </button>

            <button
              className="send-button"
              type="submit"
              disabled={!input.trim() || loading}
              aria-label="Send message"
            >
              {loading ? "…" : "↑"}
            </button>
          </form>

          {isListening && (
            <div className="voice-status" role="status">
              <span className="voice-pulse" /> Listening… Speak your question in English.
            </div>
          )}
          {speechError && (
            <div className="voice-error" role="alert">
              {speechError}
              <button type="button" onClick={() => setSpeechError("")}>Dismiss</button>
            </div>
          )}

          <div className="composer-hint">
            <span>
              AI-generated responses may need verification
              against official GCC information.
            </span>

            <span>Powered by Qwen AI</span>
          </div>
        </footer>
      </main>
    </div>
  );
}

export default App;