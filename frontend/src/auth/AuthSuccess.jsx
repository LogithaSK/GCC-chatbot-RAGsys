import { CheckIcon } from "./icons";

export default function AuthSuccess({ maskedMobile, onContinue }) {
  return (
    <section className="auth-card auth-success" aria-labelledby="success-heading">
      <div className="success-icon" aria-hidden="true">
        <CheckIcon size={34} />
      </div>
      <h1 id="success-heading" className="auth-card-title">Verification successful</h1>
      <p className="auth-card-sub">
        Your mobile number <strong className="auth-masked">{maskedMobile}</strong> has been verified. You can now access
        your complaint information.
      </p>
      <button type="button" className="auth-primary" onClick={onContinue} autoFocus>
        Continue to GCC Assist
      </button>
    </section>
  );
}
