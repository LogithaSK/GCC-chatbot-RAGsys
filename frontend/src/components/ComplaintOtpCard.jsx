import { useEffect, useState } from "react";
import { API_BASE_URL } from "../config";

const DEFAULT_COOLDOWN_SECONDS = 30;

export default function ComplaintOtpCard({
  challenge,
  sessionId,
  accessToken,
  onRefreshToken,
  onSessionExpired,
  onVerified,
}) {
  const [step, setStep] = useState(
    challenge?.verified ? "verified" : "confirm"
  );
  const [otp, setOtp] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [resendsRemaining, setResendsRemaining] = useState(3);

  const effectiveStep = challenge?.verified ? "verified" : step;

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(
      () => setCooldown((prev) => Math.max(0, prev - 1)),
      1000
    );
    return () => window.clearInterval(timer);
  }, [cooldown]);

  if (!challenge) return null;

  async function postWithRefresh(url, body) {
    const doFetch = (token) =>
      fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(body),
      });

    let response = await doFetch(accessToken);
    if (response.status === 401 && onRefreshToken) {
      const freshToken = await onRefreshToken().catch(() => null);
      if (freshToken) {
        response = await doFetch(freshToken);
      }
    }
    return response;
  }

  async function requestOtp(isResend = false) {
    if (loading || (isResend && (cooldown > 0 || resendsRemaining <= 0))) {
      return;
    }

    setLoading(true);
    setError("");
    setNotice("");

    try {
      const response = await postWithRefresh(
        `${API_BASE_URL}/api/complaints/access-challenge/send-otp`,
        {
          challenge_id: challenge.challenge_id,
          session_id: sessionId,
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        if (
          (response.status === 401 || response.status === 403) &&
          onSessionExpired &&
          response.status === 401
        ) {
          onSessionExpired();
          return;
        }
        throw new Error(
          data.detail || "Unable to send verification OTP right now."
        );
      }

      setStep("otp_sent");
      setOtp("");
      setCooldown(
        Number(data.resend_cooldown_seconds) || DEFAULT_COOLDOWN_SECONDS
      );
      if (typeof data.resends_remaining === "number") {
        setResendsRemaining(data.resends_remaining);
      }
      setNotice(
        `OTP sent to ${data.masked_mobile || challenge.masked_mobile}. Valid for ${data.expires_in_minutes || 5} minutes.`
      );
    } catch (err) {
      setError(err.message || "Unable to send verification OTP right now.");
    } finally {
      setLoading(false);
    }
  }

  async function submitOtp(event) {
    event.preventDefault();
    const cleanedOtp = otp.replace(/\D/g, "").slice(0, 6);
    if (cleanedOtp.length !== 6 || loading) {
      setError("Please enter the 6-digit OTP.");
      return;
    }

    setLoading(true);
    setError("");
    setNotice("");

    try {
      const response = await postWithRefresh(
        `${API_BASE_URL}/api/complaints/access-challenge/verify`,
        {
          challenge_id: challenge.challenge_id,
          session_id: sessionId,
          otp: cleanedOtp,
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        if (response.status === 401 && onSessionExpired) {
          onSessionExpired();
          return;
        }
        throw new Error(
          data.detail || "Unable to verify OTP. Please try again."
        );
      }

      setStep("verified");
      setNotice(
        `Access verified for complaint ${data.complaint_number || challenge.complaint_number}.`
      );
      if (onVerified) {
        onVerified(data);
      }
    } catch (err) {
      setError(err.message || "OTP verification failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="complaint-otp-card" role="region" aria-label="Complaint OTP Verification">
      <div className="complaint-otp-header">
        <strong>Registered mobile: {challenge.masked_mobile}</strong>
        <span>Complaint: {challenge.complaint_number}</span>
      </div>

      {effectiveStep === "confirm" && (
        <div className="complaint-otp-actions">
          <button
            type="button"
            className="complaint-otp-primary"
            disabled={loading}
            onClick={() => requestOtp(false)}
          >
            {loading ? "Sending OTP…" : "Verify using OTP"}
          </button>
        </div>
      )}

      {effectiveStep === "otp_sent" && (
        <form className="complaint-otp-form" onSubmit={submitOtp}>
          <div className="complaint-otp-input-row">
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              value={otp}
              disabled={loading}
              onChange={(event) =>
                setOtp(event.target.value.replace(/\D/g, "").slice(0, 6))
              }
              placeholder="Enter 6-digit OTP"
              aria-label="Enter 6-digit OTP"
            />
            <button
              type="submit"
              className="complaint-otp-primary"
              disabled={loading || otp.length !== 6}
            >
              {loading ? "Verifying…" : "Verify OTP"}
            </button>
          </div>

          <div className="complaint-otp-resend-row">
            <button
              type="button"
              className="complaint-otp-link"
              disabled={loading || cooldown > 0 || resendsRemaining <= 0}
              onClick={() => requestOtp(true)}
            >
              {cooldown > 0
                ? `Resend OTP (${cooldown}s)`
                : resendsRemaining <= 0
                  ? "Resend limit reached"
                  : "Resend OTP"}
            </button>
          </div>
        </form>
      )}

      {effectiveStep === "verified" && (
        <div className="complaint-otp-status success" role="status">
          Verification successful. Complaint details displayed below.
        </div>
      )}

      {notice && effectiveStep !== "verified" && (
        <div className="complaint-otp-status info" role="status">
          {notice}
        </div>
      )}

      {error && (
        <div className="complaint-otp-status error" role="alert">
          {error}
        </div>
      )}
    </div>
  );
}
