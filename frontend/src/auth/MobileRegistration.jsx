import { useId, useState } from "react";
import PrivacyNotice from "./PrivacyNotice";
import LegalModal from "./LegalModal";
import { Spinner } from "./icons";
import { AUTH_DEMO_MODE } from "./authApi";
import { normalizePastedMobile, sanitizeMobile, validateMobile } from "./validation";

export default function MobileRegistration({ mobile, onMobileChange, consent, onConsentChange, loading, error, onSubmit, onGuest }) {
  const ids = useId();
  const inputId = `${ids}-mobile`;
  const errorId = `${ids}-mobile-error`;
  const [touched, setTouched] = useState(false);
  const [onlyDigitsHint, setOnlyDigitsHint] = useState(false);
  const [legalDoc, setLegalDoc] = useState(null);

  const validationError = validateMobile(mobile);
  const valid = validationError === "";
  // Don't nag while the user is still typing; show after leaving the field, or
  // as soon as a complete 10-digit number turns out to be invalid.
  const showError = (touched || mobile.length === 10) && !valid;
  const canSubmit = valid && consent && !loading;

  function handleChange(event) {
    const raw = event.target.value;
    setOnlyDigitsHint(/\D/.test(raw));
    onMobileChange(sanitizeMobile(raw));
  }

  function handlePaste(event) {
    event.preventDefault();
    setOnlyDigitsHint(false);
    onMobileChange(normalizePastedMobile(event.clipboardData.getData("text")));
  }

  function handleSubmit(event) {
    event.preventDefault();
    setTouched(true);
    if (canSubmit) onSubmit();
  }

  return (
    <>
      <section className="auth-card" aria-labelledby="mobile-heading">
        <h1 id="mobile-heading" className="auth-card-title">Verify your mobile number</h1>
        <p className="auth-card-sub">Enter the mobile number registered with your GCC complaint.</p>

        <form onSubmit={handleSubmit} noValidate>
          <label className="auth-label" htmlFor={inputId}>Registered mobile number</label>
          <div className={`auth-phone${showError ? " invalid" : ""}`}>
            <span className="auth-phone-prefix" aria-hidden="true">+91</span>
            <input
              id={inputId}
              type="tel"
              inputMode="numeric"
              autoComplete="tel-national"
              placeholder="Enter 10-digit mobile number"
              value={mobile}
              onChange={handleChange}
              onPaste={handlePaste}
              onBlur={() => setTouched(true)}
              aria-invalid={showError}
              aria-describedby={`${errorId} ${inputId}-help`}
              disabled={loading}
            />
          </div>
          <p id={errorId} className="auth-field-error" role="alert">
            {showError ? validationError : onlyDigitsHint ? "Only numbers are allowed." : ""}
          </p>
          <p id={`${inputId}-help`} className="auth-help">An OTP will be sent to verify your mobile number.</p>

          <PrivacyNotice />

          <div className="auth-consent">
            <input
              id={`${ids}-consent`}
              type="checkbox"
              checked={consent}
              onChange={(event) => onConsentChange(event.target.checked)}
              disabled={loading}
            />
            <label htmlFor={`${ids}-consent`}>
              I have read and agree to the{" "}
              <button type="button" className="auth-link" onClick={() => setLegalDoc("privacy")}>
                Privacy Notice
              </button>{" "}
              and{" "}
              <button type="button" className="auth-link" onClick={() => setLegalDoc("terms")}>
                Terms &amp; Conditions
              </button>
              .
            </label>
          </div>

          {error && (
            <div className="auth-banner error" role="alert">
              {error}
            </div>
          )}

          <button type="submit" className="auth-primary" disabled={!canSubmit} aria-busy={loading}>
            {loading ? (
              <>
                <Spinner /> Sending OTP…
              </>
            ) : (
              "Send OTP"
            )}
          </button>

          <p className="auth-consent-statement">
            By proceeding, you consent to the stated processing of your mobile number for the specified services.
          </p>
        </form>
      </section>

      <section className="auth-guest" aria-label="Guest access">
        <div className="auth-or"><span>or</span></div>
        <button type="button" className="auth-secondary" onClick={onGuest}>
          Continue as Guest
        </button>
        <p>Guests can read general FAQs and civic information. Complaint-specific details need a verified mobile number.</p>
      </section>

      {AUTH_DEMO_MODE && (
        <p className="auth-demo-note">
          Demo mode: no SMS is sent and nothing is verified — the OTP service is not connected yet.
        </p>
      )}

      {legalDoc && <LegalModal doc={legalDoc} onChangeDoc={setLegalDoc} onClose={() => setLegalDoc(null)} />}
    </>
  );
}
