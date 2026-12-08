import "./auth.css";

// Small UI pieces used inside the existing chat once the user has entered via the
// authentication flow. The guest query rule lives in guestRules.js.

export function AccountCard({ auth }) {
  if (!auth) return null;
  const guest = auth.mode === "guest";
  return (
    <div className="account-card">
      <div className="account-card-text">
        <strong>{guest ? "Guest access" : "Verified"}</strong>
        <span>{guest ? "General FAQs only" : auth.maskedMobile}</span>
      </div>
      <button type="button" onClick={guest ? auth.onSignIn : auth.onSignOut}>
        {guest ? "Sign in" : "Sign out"}
      </button>
    </div>
  );
}

export function GuestBanner({ onSignIn }) {
  return (
    <div className="guest-banner" role="note">
      <span>
        <strong>Guest mode.</strong> General FAQs and civic information only. Complaint-specific details need a verified
        mobile number.
      </span>
      <button type="button" onClick={onSignIn}>
        Verify mobile number
      </button>
    </div>
  );
}

export function GuestRestrictionNotice({ onSignIn, onClose }) {
  return (
    <div className="voice-confirm-backdrop" role="presentation">
      <section className="voice-confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="guest-restrict-title">
        <h2 id="guest-restrict-title">Verification required</h2>
        <p>
          Complaint-specific information is available only to users who have verified their registered mobile number.
          You can keep asking general questions as a guest.
        </p>
        <div className="voice-confirm-actions">
          <button type="button" className="voice-stay-button" onClick={onClose} autoFocus>
            Stay as guest
          </button>
          <button type="button" className="voice-switch-button" onClick={onSignIn}>
            Verify mobile number
          </button>
        </div>
      </section>
    </div>
  );
}
