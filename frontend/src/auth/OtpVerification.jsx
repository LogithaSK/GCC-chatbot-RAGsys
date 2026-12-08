import { useEffect, useRef, useState } from "react";
import { Spinner } from "./icons";
import { AUTH_DEMO_MODE } from "./authApi";
import { DEMO_OTP } from "../config";
import { OTP_LENGTH } from "./validation";

const RESEND_SECONDS = 30;

export default function OtpVerification({ maskedMobile, loading, error, notice, onVerify, onResend, onChangeNumber }) {
  const [digits, setDigits] = useState(() => Array(OTP_LENGTH).fill(""));
  const [secondsLeft, setSecondsLeft] = useState(RESEND_SECONDS);
  const [resending, setResending] = useState(false);
  const inputs = useRef([]);

  const code = digits.join("");
  const complete = code.length === OTP_LENGTH;
  const counting = secondsLeft > 0;

  useEffect(() => {
    inputs.current[0]?.focus();
  }, []);

  useEffect(() => {
    if (!counting) return;
    const timer = window.setInterval(() => setSecondsLeft((s) => Math.max(0, s - 1)), 1000);
    return () => window.clearInterval(timer);
  }, [counting]);

  function focusAt(index) {
    inputs.current[Math.max(0, Math.min(OTP_LENGTH - 1, index))]?.focus();
  }

  function handleChange(index, event) {
    const typed = event.target.value.replace(/\D/g, "");
    if (!typed) {
      setDigits((prev) => prev.map((d, i) => (i === index ? "" : d)));
      return;
    }
    // Typing (or autofill) can deliver several digits at once: spread them out.
    setDigits((prev) => {
      const next = [...prev];
      typed
        .slice(0, OTP_LENGTH - index)
        .split("")
        .forEach((d, offset) => {
          next[index + offset] = d;
        });
      return next;
    });
    focusAt(index + typed.length);
  }

  function handleKeyDown(index, event) {
    if (event.key === "Backspace" && !digits[index]) {
      event.preventDefault();
      setDigits((prev) => prev.map((d, i) => (i === index - 1 ? "" : d)));
      focusAt(index - 1);
    } else if (event.key === "ArrowLeft") {
      focusAt(index - 1);
    } else if (event.key === "ArrowRight") {
      focusAt(index + 1);
    }
  }

  function handlePaste(event) {
    event.preventDefault();
    const pasted = event.clipboardData.getData("text").replace(/\D/g, "").slice(0, OTP_LENGTH);
    if (!pasted) return;
    setDigits(Array.from({ length: OTP_LENGTH }, (_, i) => pasted[i] ?? ""));
    focusAt(pasted.length >= OTP_LENGTH ? OTP_LENGTH - 1 : pasted.length);
  }

  function handleSubmit(event) {
    event.preventDefault();
    if (complete && !loading) onVerify(code);
  }

  async function handleResend() {
    if (counting || resending || loading) return;
    setResending(true);
    const ok = await onResend();
    setResending(false);
    if (ok) {
      setDigits(Array(OTP_LENGTH).fill(""));
      setSecondsLeft(RESEND_SECONDS);
      focusAt(0);
    }
  }

  return (
    <section className="auth-card" aria-labelledby="otp-heading">
      <h1 id="otp-heading" className="auth-card-title">Verify your mobile number</h1>
      <p className="auth-card-sub">
        Enter the 6-digit OTP for <strong className="auth-masked">{maskedMobile}</strong>.
      </p>

      <form onSubmit={handleSubmit} noValidate>
        <span className="auth-label" id="otp-label">One-time password</span>
        <div className={`otp-row${error ? " invalid" : ""}`} role="group" aria-labelledby="otp-label" onPaste={handlePaste}>
          {digits.map((digit, index) => (
            <input
              key={index}
              ref={(el) => {
                inputs.current[index] = el;
              }}
              type="text"
              inputMode="numeric"
              autoComplete={index === 0 ? "one-time-code" : "off"}
              aria-label={`Digit ${index + 1} of ${OTP_LENGTH}`}
              aria-invalid={Boolean(error)}
              value={digit}
              onChange={(event) => handleChange(index, event)}
              onKeyDown={(event) => handleKeyDown(index, event)}
              onFocus={(event) => event.target.select()}
              disabled={loading}
            />
          ))}
        </div>

        {error && (
          <div className="auth-banner error" role="alert">
            {error}
          </div>
        )}
        {!error && notice && (
          <div className="auth-banner info" role="status">
            {notice}
          </div>
        )}

        <button type="submit" className="auth-primary" disabled={!complete || loading} aria-busy={loading}>
          {loading ? (
            <>
              <Spinner /> Verifying…
            </>
          ) : (
            "Verify OTP"
          )}
        </button>
      </form>

      <div className="otp-actions">
        <button type="button" className="auth-link" onClick={handleResend} disabled={counting || resending || loading}>
          {resending ? "Requesting…" : "Resend OTP"}
        </button>
        <span className="otp-countdown" aria-live="polite">
          {counting ? `Resend available in 0:${String(secondsLeft).padStart(2, "0")}` : "You can request a new code now."}
        </span>
      </div>

      <button type="button" className="auth-link otp-change" onClick={onChangeNumber} disabled={loading}>
        ← Change mobile number
      </button>

      {AUTH_DEMO_MODE && (
        <p className="auth-demo-note inline">
          Demo mode: no SMS was sent. Use <strong>{DEMO_OTP}</strong> to see the success state; any other code shows the error state.
        </p>
      )}
    </section>
  );
}
