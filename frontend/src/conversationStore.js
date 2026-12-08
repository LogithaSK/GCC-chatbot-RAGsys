// Helpers for storing multiple conversations in the browser (localStorage).
// Kept separate from App.jsx so the component stays easy to read.

export const STORAGE_KEY = "gcc-assist.conversations.v1";
const MAX_TITLE_LENGTH = 40;

export function createConversation(sessionId) {
  const now = Date.now();
  return {
    id: crypto.randomUUID(),
    sessionId,
    title: "",
    createdAt: now,
    updatedAt: now,
    messages: [],
  };
}

function sanitizeChallenge(raw) {
  if (!raw || typeof raw !== "object") return null;
  if (!isText(raw.challenge_id) || !isText(raw.complaint_number)) return null;
  return {
    challenge_id: raw.challenge_id,
    complaint_number: raw.complaint_number,
    masked_mobile: isText(raw.masked_mobile) ? raw.masked_mobile : "******",
    requires_confirmation: Boolean(raw.requires_confirmation),
    expires_in_minutes: isNumber(raw.expires_in_minutes) ? raw.expires_in_minutes : 5,
    resend_cooldown_seconds: isNumber(raw.resend_cooldown_seconds) ? raw.resend_cooldown_seconds : 30,
    ...(raw.verified ? { verified: true } : {}),
  };
}

export function createMessage(role, content, extra = {}) {
  return {
    id: crypto.randomUUID(),
    role,
    content,
    timestamp: Date.now(),
    ...(Array.isArray(extra.clarificationOptions) && extra.clarificationOptions.length > 0
      ? { clarificationOptions: extra.clarificationOptions }
      : {}),
    ...(extra.requiresAuth ? { requiresAuth: true } : {}),
    ...(sanitizeChallenge(extra.challenge)
      ? { challenge: sanitizeChallenge(extra.challenge) }
      : {}),
  };
}

// Title = first user message, whitespace collapsed, cut cleanly with "…".
export function makeTitle(text) {
  const clean = String(text ?? "").replace(/\s+/g, " ").trim();
  if (!clean) return "New conversation";
  if (clean.length <= MAX_TITLE_LENGTH) return clean;

  const cut = clean.slice(0, MAX_TITLE_LENGTH);
  const lastSpace = cut.lastIndexOf(" ");
  const base = lastSpace > MAX_TITLE_LENGTH / 2 ? cut.slice(0, lastSpace) : cut;
  return `${base.replace(/[\s.,;:!?-]+$/, "")}…`;
}

const isNumber = (value) => typeof value === "number" && Number.isFinite(value);
const isText = (value) => typeof value === "string" && value.trim() !== "";

function sanitizeMessage(raw, fallbackTime) {
  if (!raw || typeof raw !== "object") return null;
  if (raw.role !== "user" && raw.role !== "assistant") return null;
  if (typeof raw.content !== "string") return null;

  return {
    id: isText(raw.id) ? raw.id : crypto.randomUUID(),
    role: raw.role,
    content: raw.content,
    timestamp: isNumber(raw.timestamp) ? raw.timestamp : fallbackTime,
    ...(Array.isArray(raw.clarificationOptions) && raw.clarificationOptions.length > 0
      ? { clarificationOptions: raw.clarificationOptions.filter(isText) }
      : {}),
    ...(raw.requiresAuth ? { requiresAuth: true } : {}),
    ...(sanitizeChallenge(raw.challenge)
      ? { challenge: sanitizeChallenge(raw.challenge) }
      : {}),
  };
}

function sanitizeConversation(raw, createSessionId) {
  if (!raw || typeof raw !== "object" || !Array.isArray(raw.messages)) {
    return null;
  }

  const fallbackTime = isNumber(raw.updatedAt) ? raw.updatedAt : Date.now();
  const messages = raw.messages
    .map((message) => sanitizeMessage(message, fallbackTime))
    .filter(Boolean);

  if (messages.length === 0) return null;

  const firstUser = messages.find((message) => message.role === "user");
  const lastTime = messages[messages.length - 1].timestamp;

  return {
    id: isText(raw.id) ? raw.id : crypto.randomUUID(),
    sessionId: isText(raw.sessionId) ? raw.sessionId : createSessionId(),
    title: isText(raw.title)
      ? raw.title
      : makeTitle(firstUser?.content ?? messages[0].content),
    createdAt: isNumber(raw.createdAt) ? raw.createdAt : messages[0].timestamp,
    updatedAt: isNumber(raw.updatedAt) ? raw.updatedAt : lastTime,
    messages,
  };
}

// Returns { conversations, activeId }. Never throws: bad or unavailable
// storage simply results in a fresh empty conversation.
export function loadStore(createSessionId, ownerScope = "guest", useSessionStorage = false) {
  let saved = [];
  let savedActiveId = null;

  try {
    const storage = useSessionStorage ? window.sessionStorage : window.localStorage;
    const raw = storage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      const storedScope = parsed?.ownerScope;
      const scopeMatches = !storedScope || storedScope === ownerScope;
      if (scopeMatches && Array.isArray(parsed?.conversations)) {
        const seen = new Set();
        saved = parsed.conversations
          .map((item) => sanitizeConversation(item, createSessionId))
          .filter((item) => {
            if (!item || seen.has(item.id)) return false;
            seen.add(item.id);
            return true;
          });
      }
      if (scopeMatches && typeof parsed?.activeId === "string") {
        savedActiveId = parsed.activeId;
      }
    }
  } catch (err) {
    console.warn("Could not read saved conversations:", err);
  }

  if (savedActiveId && saved.some((item) => item.id === savedActiveId)) {
    return { conversations: saved, activeId: savedActiveId };
  }

  const fresh = createConversation(createSessionId());
  return { conversations: [...saved, fresh], activeId: fresh.id };
}

// Only conversations that have messages are saved (empty drafts are not).
export function saveStore({ conversations, activeId }, ownerScope = "guest", useSessionStorage = false) {
  try {
    const storage = useSessionStorage ? window.sessionStorage : window.localStorage;
    storage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        version: 1,
        ownerScope,
        activeId,
        conversations: conversations.filter((item) => item.messages.length > 0),
      })
    );
  } catch (err) {
    console.warn("Could not save conversations:", err);
  }
}

export function formatTime(timestamp) {
  if (!isNumber(timestamp)) return "";
  const date = new Date(timestamp);
  const now = new Date();

  if (date.toDateString() === now.toDateString()) {
    return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  }
  return date.toLocaleDateString([], {
    day: "numeric",
    month: "short",
    ...(date.getFullYear() !== now.getFullYear() && { year: "numeric" }),
  });
}
