// Persistent record of the user's authentication session.
// Access JWTs are short-lived; the 7-day refresh token is kept in an HttpOnly cookie.

const KEY = "gcc-assist.auth.v1";

export function isAccessTokenExpired(token, leewaySeconds = 30) {
  if (!token || typeof token !== "string") return true;
  const parts = token.split(".");
  if (parts.length !== 3) return true;

  try {
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64 + "=".repeat((4 - (base64.length % 4)) % 4);
    const payload = JSON.parse(atob(padded));
    if (typeof payload.exp !== "number") return false;
    return Date.now() >= (payload.exp - leewaySeconds) * 1000;
  } catch {
    return true;
  }
}

export function loadSession() {
  try {
    const parsed = JSON.parse(localStorage.getItem(KEY));

    if (parsed?.mode === "authenticated" && parsed?.accessToken) {
      return {
        mode: "authenticated",
        maskedMobile: parsed.maskedMobile ?? "",
        accessToken: parsed.accessToken,
      };
    }

    if (parsed?.mode === "guest") {
      return {
        mode: "guest",
        maskedMobile: "",
      };
    }
  } catch {
    // Storage unavailable or corrupt: treat as signed out.
  }

  return null;
}

export function saveSession(session) {
  try {
    localStorage.setItem(KEY, JSON.stringify(session));
  } catch {
    // Ignore storage errors.
  }
}

export function clearSession() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Ignore storage errors.
  }
}
