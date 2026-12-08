import { useCallback, useEffect, useRef, useState } from "react";
import App from "../App.jsx";
import AuthFlow from "./AuthFlow";
import AuthLayout from "./AuthLayout";
import {
  clearSession,
  isAccessTokenExpired,
  loadSession,
  saveSession,
} from "./authSession";
import {
  AuthError,
  fetchCurrentUser,
  refreshSession,
  signOutRemote,
} from "./authApi";
import { STORAGE_KEY } from "../conversationStore";

function clearConversationsStorage() {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Ignore storage errors.
  }
}

export default function AuthGate() {
  const [session, setSession] = useState(loadSession);
  const [authNotice, setAuthNotice] = useState("");
  const [verifiedToken, setVerifiedToken] = useState(null);
  const refreshInFlightRef = useRef(null);

  const checkingSession = Boolean(
    session?.mode === "authenticated" &&
      session?.accessToken &&
      verifiedToken !== session.accessToken
  );

  const refreshAccessToken = useCallback(async () => {
    if (refreshInFlightRef.current) {
      return refreshInFlightRef.current;
    }

    const promise = refreshSession()
      .then((data) => {
        const nextSession = {
          mode: "authenticated",
          maskedMobile:
            data.user?.masked_mobile || session?.maskedMobile || "",
          accessToken: data.access_token,
        };
        saveSession(nextSession);
        setVerifiedToken(data.access_token);
        setSession(nextSession);
        return data.access_token;
      })
      .finally(() => {
        refreshInFlightRef.current = null;
      });

    refreshInFlightRef.current = promise;
    return promise;
  }, [session?.maskedMobile]);

  useEffect(() => {
    if (!checkingSession) return;

    let cancelled = false;
    const tokenToVerify = session.accessToken;

    async function verifyOrRefresh() {
      try {
        if (!isAccessTokenExpired(tokenToVerify)) {
          await fetchCurrentUser(tokenToVerify);
          if (!cancelled) setVerifiedToken(tokenToVerify);
          return;
        }
      } catch (err) {
        if (!(err instanceof AuthError && err.code === "UNAUTHORIZED")) {
          // Keep locally saved session when backend is temporarily unreachable.
          if (!cancelled) setVerifiedToken(tokenToVerify);
          return;
        }
      }

      // Access token expired or rejected -> try the 7-day HttpOnly refresh cookie.
      try {
        await refreshAccessToken();
      } catch (refreshErr) {
        if (cancelled) return;
        if (refreshErr instanceof AuthError && refreshErr.code === "UNAUTHORIZED") {
          setVerifiedToken(null);
          clearSession();
          clearConversationsStorage();
          setAuthNotice("Your session has expired. Please sign in again.");
          setSession(null);
          return;
        }
        // Keep locally saved session when backend is temporarily unreachable.
        setVerifiedToken(tokenToVerify);
      }
    }

    verifyOrRefresh();

    return () => {
      cancelled = true;
    };
  }, [checkingSession, session?.accessToken, refreshAccessToken]);

  function enter(next) {
    setAuthNotice("");
    if (next.mode === "authenticated" && next.accessToken) {
      setVerifiedToken(next.accessToken);
    }
    saveSession(next);
    setSession(next);
  }

  function signOut() {
    signOutRemote().catch(() => {});
    setVerifiedToken(null);
    clearSession();
    clearConversationsStorage();
    setAuthNotice("");
    setSession(null);
  }

  function guestToSignIn() {
    setVerifiedToken(null);
    clearSession();
    clearConversationsStorage();
    setAuthNotice("");
    setSession(null);
  }

  function handleSessionExpired() {
    setVerifiedToken(null);
    clearSession();
    clearConversationsStorage();
    setAuthNotice("Your session has expired. Please sign in again.");
    setSession(null);
  }

  if (checkingSession) {
    return (
      <AuthLayout>
        <section className="auth-card" aria-live="polite">
          <h1 className="auth-card-title">Checking session</h1>
          <p className="auth-card-sub">Verifying your saved GCC Assist session…</p>
        </section>
      </AuthLayout>
    );
  }

  if (!session) {
    return (
      <AuthFlow
        initialNotice={authNotice}
        onAuthenticated={({ maskedMobile, accessToken }) => {
          clearConversationsStorage();
          enter({
            mode: "authenticated",
            maskedMobile,
            accessToken,
          });
        }}
        onGuest={() => {
          clearConversationsStorage();
          enter({
            mode: "guest",
            maskedMobile: "",
          });
        }}
      />
    );
  }

  return (
    <App
      auth={{
        mode: session.mode,
        maskedMobile: session.maskedMobile,
        accessToken: session.accessToken,
        onSignOut: signOut,
        onSignIn: guestToSignIn,
        onSessionExpired: handleSessionExpired,
        onRefreshToken:
          session.mode === "authenticated" ? refreshAccessToken : undefined,
      }}
    />
  );
}
