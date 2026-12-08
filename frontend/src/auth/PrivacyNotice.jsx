import { ShieldCheckIcon } from "./icons";

// Text hierarchy follows the supplied reference: title, two paragraphs, divider,
// then the "Your information matters" security line. It is a notice, not an input card.
export default function PrivacyNotice() {
  return (
    <section className="privacy-notice" aria-labelledby="privacy-notice-title">
      <h3 id="privacy-notice-title">Privacy Notice</h3>
      <p>
        Your mobile number will be collected solely for user authentication, complaint identification and
        retrieval, and providing services through the GCC chatbot.
      </p>
      <p>It will not be used for promotional messages, advertisements or unrelated purposes.</p>

      <div className="privacy-divider" />

      <div className="privacy-security">
        <ShieldCheckIcon size={16} />
        <strong>Your information matters</strong>
      </div>
      <p className="privacy-security-text">
        Your information will be handled securely and accessed only for authorised service-related purposes.
      </p>
    </section>
  );
}
