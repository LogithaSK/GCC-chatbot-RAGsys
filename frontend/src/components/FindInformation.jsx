import { useMemo, useState } from "react";
import { formatTime } from "../conversationStore";

function buildAnswerPreview(text, maxLength = 150) {
  const clean = String(text ?? "").replace(/\s+/g, " ").trim();
  if (!clean) return "";
  if (clean.length <= maxLength) return clean;
  return `${clean.slice(0, maxLength).trimEnd()}…`;
}

function formatFullDateTime(timestamp) {
  if (typeof timestamp !== "number" || !Number.isFinite(timestamp)) return "";
  const date = new Date(timestamp);
  return `${formatTime(timestamp)} · ${date.toLocaleDateString([], {
    day: "numeric",
    month: "short",
    year: "numeric",
  })}`;
}

export default function FindInformation({
  conversations,
  isGuest,
  onSelectResult,
}) {
  const [query, setQuery] = useState("");

  // Flatten all user questions across the current user/guest's stored conversations.
  const allEntries = useMemo(() => {
    const entries = [];
    for (const convo of conversations || []) {
      const msgs = convo.messages || [];
      for (let i = 0; i < msgs.length; i += 1) {
        const msg = msgs[i];
        if (msg.role !== "user") continue;
        const nextMsg = msgs[i + 1];
        const answer =
          nextMsg && nextMsg.role === "assistant" ? nextMsg.content : "";

        entries.push({
          conversationId: convo.id,
          conversationTitle: convo.title || "Conversation",
          messageId: msg.id,
          question: msg.content,
          answerPreview: buildAnswerPreview(answer),
          answerFull: answer,
          timestamp: msg.timestamp || convo.updatedAt,
        });
      }
    }
    return entries.sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0));
  }, [conversations]);

  const trimmedQuery = query.trim();
  const normalizedQuery = trimmedQuery.toLowerCase();

  const results = useMemo(() => {
    if (!normalizedQuery) return allEntries;

    const terms = normalizedQuery.split(/\s+/).filter(Boolean);

    return allEntries
      .map((entry) => {
        const qLower = entry.question.toLowerCase();
        const aLower = entry.answerFull.toLowerCase();
        const tLower = entry.conversationTitle.toLowerCase();
        const combined = `${qLower} ${aLower} ${tLower}`;

        const exactInQuestion = qLower.includes(normalizedQuery);
        const allTermsInQuestion = terms.every((term) => qLower.includes(term));
        const allTermsInConversation = terms.every((term) =>
          combined.includes(term)
        );

        if (!exactInQuestion && !allTermsInQuestion && !allTermsInConversation) {
          return null;
        }

        const score = exactInQuestion ? 3 : allTermsInQuestion ? 2 : 1;
        return { ...entry, score };
      })
      .filter(Boolean)
      .sort((a, b) => b.score - a.score || (b.timestamp || 0) - (a.timestamp || 0));
  }, [allEntries, normalizedQuery]);

  return (
    <div className="find-info-page">
      <header className="find-info-header">
        <div className="eyebrow">SEARCH CONVERSATION HISTORY</div>
        <h2>Find Information</h2>
        <p>
          {isGuest
            ? "Search questions asked during your current guest session."
            : "Search your previously asked questions and answers across saved conversations."}
        </p>

        <div className="find-search-bar" role="search">
          <span className="find-search-icon" aria-hidden="true">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
              <circle
                cx="11"
                cy="11"
                r="7"
                stroke="currentColor"
                strokeWidth="2"
              />
              <path
                d="M16.5 16.5L21 21"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
              />
            </svg>
          </span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search your previous questions..."
            aria-label="Search your previous questions"
          />
          {query && (
            <button
              type="button"
              className="find-clear-button"
              onClick={() => setQuery("")}
            >
              Clear
            </button>
          )}
        </div>
      </header>

      <section className="find-results-section" aria-live="polite">
        {allEntries.length === 0 ? (
          <div className="find-empty-state">
            <strong>No previous questions yet</strong>
            <p>
              Questions you ask in Grievance Assistant will appear here so you
              can search and revisit them anytime.
            </p>
          </div>
        ) : results.length === 0 ? (
          <div className="find-empty-state">
            <strong>No matching questions found</strong>
            <p>
              No saved questions matched &ldquo;{trimmedQuery}&rdquo;. Try a
              shorter keyword or clear the search filter.
            </p>
            <button
              type="button"
              className="guidance-cta-secondary"
              onClick={() => setQuery("")}
            >
              Clear search
            </button>
          </div>
        ) : (
          <>
            <div className="find-results-meta">
              {trimmedQuery
                ? `${results.length} matching question${results.length === 1 ? "" : "s"}`
                : `${results.length} previous question${results.length === 1 ? "" : "s"}`}
            </div>
            <ul className="find-results-list">
              {results.map((item) => (
                <li key={`${item.conversationId}-${item.messageId}`}>
                  <button
                    type="button"
                    className="find-result-card"
                    onClick={() =>
                      onSelectResult(item.conversationId, item.messageId)
                    }
                  >
                    <div className="find-result-top">
                      <span className="find-result-convo">
                        {item.conversationTitle}
                      </span>
                      <span className="find-result-time">
                        {formatFullDateTime(item.timestamp)}
                      </span>
                    </div>
                    <div className="find-result-question">{item.question}</div>
                    {item.answerPreview && (
                      <div className="find-result-preview">
                        {item.answerPreview}
                      </div>
                    )}
                    <span className="find-result-open">
                      Open conversation →
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </div>
  );
}
