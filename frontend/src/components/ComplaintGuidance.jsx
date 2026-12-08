import { useState } from "react";

const PGR_PORTAL_URL = "https://erp.chennaicorporation.gov.in/pgr/";
const GCC_WEBSITE_URL = "https://chennaicorporation.gov.in/";

export default function ComplaintGuidance({ onAskAssistant }) {
  const [expandedSections, setExpandedSections] = useState({
    online: true,
    whatsapp: true,
    helpline: true,
    status: true,
    escalation: true,
    tips: true,
  });

  function toggleSection(key) {
    setExpandedSections((prev) => ({
      ...prev,
      [key]: !prev[key],
    }));
  }

  return (
    <div className="guidance-page">
      <header className="guidance-hero">
        <div className="eyebrow">OFFICIAL STEP-BY-STEP GUIDE</div>
        <h2>How to Register a Complaint with Greater Chennai Corporation</h2>
        <p>
          The Greater Chennai Corporation provides multiple ways for residents to
          report civic problems such as damaged roads, potholes, garbage
          accumulation, streetlight failures, drainage issues, water stagnation,
          and public health concerns.
        </p>
        <p>
          You can register a complaint online, through WhatsApp, or by calling
          the GCC helpline.
        </p>
        <div className="guidance-quick-actions">
          <a
            href={PGR_PORTAL_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="guidance-cta-primary"
          >
            Open Official PGR Portal ↗
          </a>
          <a href="tel:1913" className="guidance-cta-secondary">
            Call Helpline 1913
          </a>
          {onAskAssistant && (
            <button
              type="button"
              className="guidance-cta-secondary"
              onClick={onAskAssistant}
            >
              Ask Grievance Assistant
            </button>
          )}
        </div>
      </header>

      {/* A. Register a Complaint Online */}
      <section className="guidance-card" aria-labelledby="guide-online-heading">
        <button
          type="button"
          className="guidance-card-toggle"
          aria-expanded={expandedSections.online}
          onClick={() => toggleSection("online")}
        >
          <div>
            <span className="guidance-badge">Section A</span>
            <h3 id="guide-online-heading">Register a Complaint Online</h3>
          </div>
          <span className="guidance-chevron" aria-hidden="true">
            {expandedSections.online ? "−" : "+"}
          </span>
        </button>

        {expandedSections.online && (
          <div className="guidance-card-body">
            <p className="guidance-portal-link-row">
              Official GCC Public Grievance Redressal Portal:{" "}
              <a
                href={PGR_PORTAL_URL}
                target="_blank"
                rel="noopener noreferrer"
              >
                {PGR_PORTAL_URL}
              </a>
            </p>

            <div className="guidance-steps">
              <article className="guidance-step">
                <h4>Step 1 – Open the GCC grievance portal</h4>
                <ol>
                  <li>Visit the official GCC Public Grievance Redressal System.</li>
                  <li>Select Register Your Complaints or Register Complaints.</li>
                  <li>Open the online complaint registration form.</li>
                </ol>
              </article>

              <article className="guidance-step">
                <h4>Step 2 – Enter your mobile number and verify using OTP</h4>
                <ol>
                  <li>Enter your active mobile number.</li>
                  <li>Request an OTP.</li>
                  <li>Check your mobile phone for the verification message.</li>
                  <li>Enter the OTP.</li>
                  <li>Submit it for verification.</li>
                </ol>
                <p className="guidance-note">
                  Mobile number verification is required before proceeding with
                  online registration.
                </p>
              </article>

              <article className="guidance-step">
                <h4>Step 3 – Enter your personal details</h4>
                <p>Fill in the details requested by the portal, such as:</p>
                <ul>
                  <li>Name and initials.</li>
                  <li>Gender, where applicable.</li>
                  <li>Street address.</li>
                  <li>PIN code.</li>
                  <li>Contact phone number.</li>
                  <li>Email address, if applicable.</li>
                </ul>
              </article>

              <article className="guidance-step">
                <h4>Step 4 – Select your complaint location</h4>
                <p>Choose the appropriate area, locality, and street.</p>
                <p>
                  If a specific-location field is available, provide a useful
                  landmark.
                </p>
                <div className="guidance-example">
                  <strong>Example:</strong> Near the main entrance of ABC Park,
                  Anna Nagar.
                </div>
              </article>

              <article className="guidance-step">
                <h4>Step 5 – Select the complaint category</h4>
                <p>Choose the category that best matches the problem.</p>
                <p>Examples:</p>
                <ul>
                  <li>Road and Footpath.</li>
                  <li>Street Light.</li>
                  <li>Garbage.</li>
                  <li>Public Health.</li>
                  <li>Water Stagnation.</li>
                  <li>Public Toilet.</li>
                  <li>Park and Playground.</li>
                  <li>General complaints.</li>
                </ul>
              </article>

              <article className="guidance-step">
                <h4>Step 6 – Enter complaint details</h4>
                <p>Provide:</p>
                <ul>
                  <li>Complaint Title.</li>
                  <li>Complaint Description.</li>
                  <li>Specific Location.</li>
                  <li>Assessment Number, if requested.</li>
                </ul>
                <p className="guidance-note">
                  The official registration form specifies a maximum description
                  length of 400 characters.
                </p>
                <div className="guidance-example">
                  <div>
                    <strong>Title:</strong> Damaged Road Near Main Street
                  </div>
                  <div>
                    <strong>Description:</strong> The road near the main street
                    has several damaged patches and potholes, making it difficult
                    for vehicles and pedestrians to travel safely. Kindly inspect
                    and repair the road.
                  </div>
                </div>
              </article>

              <article className="guidance-step">
                <h4>Step 7 – Upload supporting photographs or videos</h4>
                <p>
                  If available, upload photographs or videos showing the issue.
                </p>
                <p>
                  Examples include potholes, accumulated garbage, broken
                  streetlights, and blocked drainage.
                </p>
              </article>

              <article className="guidance-step">
                <h4>Step 8 – Review and submit</h4>
                <ol>
                  <li>Review the information.</li>
                  <li>Check the complaint category and location.</li>
                  <li>Review attachments.</li>
                  <li>Complete mandatory fields.</li>
                  <li>
                    Select anonymous registration if desired and supported by
                    the portal.
                  </li>
                  <li>Submit the complaint.</li>
                </ol>
              </article>

              <article className="guidance-step">
                <h4>Step 9 – Save your complaint number</h4>
                <p>
                  After successful submission, save the complaint reference
                  number. You will need it for future tracking.
                </p>
              </article>
            </div>
          </div>
        )}
      </section>

      {/* B. Register Through WhatsApp */}
      <section className="guidance-card" aria-labelledby="guide-whatsapp-heading">
        <button
          type="button"
          className="guidance-card-toggle"
          aria-expanded={expandedSections.whatsapp}
          onClick={() => toggleSection("whatsapp")}
        >
          <div>
            <span className="guidance-badge">Section B</span>
            <h3 id="guide-whatsapp-heading">Register Through WhatsApp</h3>
          </div>
          <span className="guidance-chevron" aria-hidden="true">
            {expandedSections.whatsapp ? "−" : "+"}
          </span>
        </button>

        {expandedSections.whatsapp && (
          <div className="guidance-card-body">
            <p className="guidance-portal-link-row">
              GCC WhatsApp number:{" "}
              <a
                href="https://wa.me/919445061913"
                target="_blank"
                rel="noopener noreferrer"
              >
                9445061913
              </a>
            </p>
            <ol>
              <li>Save the number in your phone contacts.</li>
              <li>Open WhatsApp.</li>
              <li>Start a conversation.</li>
              <li>Send Hi or Vanakkam.</li>
              <li>Follow the chatbot menu.</li>
              <li>Open Most Used Services.</li>
              <li>Select PGR (Public Grievance Redressal).</li>
              <li>Follow the instructions.</li>
              <li>Save the acknowledgement or complaint reference.</li>
            </ol>
            <p className="guidance-note">
              The available menu options may change.
            </p>
          </div>
        )}
      </section>

      {/* C. Register Through GCC Helpline */}
      <section className="guidance-card" aria-labelledby="guide-helpline-heading">
        <button
          type="button"
          className="guidance-card-toggle"
          aria-expanded={expandedSections.helpline}
          onClick={() => toggleSection("helpline")}
        >
          <div>
            <span className="guidance-badge">Section C</span>
            <h3 id="guide-helpline-heading">Register Through GCC Helpline</h3>
          </div>
          <span className="guidance-chevron" aria-hidden="true">
            {expandedSections.helpline ? "−" : "+"}
          </span>
        </button>

        {expandedSections.helpline && (
          <div className="guidance-card-body">
            <p className="guidance-portal-link-row">
              GCC Helpline: <a href="tel:1913">1913</a>
            </p>
            <ol>
              <li>Call 1913.</li>
              <li>Explain the civic issue.</li>
              <li>Provide the affected area and locality.</li>
              <li>Mention a nearby landmark.</li>
              <li>Provide contact details if requested.</li>
              <li>Ask for the complaint reference number.</li>
            </ol>
          </div>
        )}
      </section>

      {/* D. How to Check Complaint Status */}
      <section className="guidance-card" aria-labelledby="guide-status-heading">
        <button
          type="button"
          className="guidance-card-toggle"
          aria-expanded={expandedSections.status}
          onClick={() => toggleSection("status")}
        >
          <div>
            <span className="guidance-badge">Section D</span>
            <h3 id="guide-status-heading">How to Check Complaint Status</h3>
          </div>
          <span className="guidance-chevron" aria-hidden="true">
            {expandedSections.status ? "−" : "+"}
          </span>
        </button>

        {expandedSections.status && (
          <div className="guidance-card-body">
            <h4>Online</h4>
            <p className="guidance-portal-link-row">
              <a
                href={PGR_PORTAL_URL}
                target="_blank"
                rel="noopener noreferrer"
              >
                {PGR_PORTAL_URL}
              </a>
            </p>
            <ol>
              <li>Open the official PGR portal.</li>
              <li>Select Check Your Complaint Status.</li>
              <li>Enter the complaint number.</li>
              <li>Submit to view available status information.</li>
            </ol>

            <h4>Through the helpline</h4>
            <p>
              Call <a href="tel:1913">1913</a> and keep the complaint number
              ready.
            </p>
          </div>
        )}
      </section>

      {/* E. What to Do If Your Complaint Is Not Resolved */}
      <section className="guidance-card" aria-labelledby="guide-escalation-heading">
        <button
          type="button"
          className="guidance-card-toggle"
          aria-expanded={expandedSections.escalation}
          onClick={() => toggleSection("escalation")}
        >
          <div>
            <span className="guidance-badge">Section E</span>
            <h3 id="guide-escalation-heading">
              What to Do If Your Complaint Is Not Resolved
            </h3>
          </div>
          <span className="guidance-chevron" aria-hidden="true">
            {expandedSections.escalation ? "−" : "+"}
          </span>
        </button>

        {expandedSections.escalation && (
          <div className="guidance-card-body">
            <ol>
              <li>Check the latest complaint status and remarks.</li>
              <li>Review the concerned department&apos;s response.</li>
              <li>Use the available follow-up or reopen option if supported.</li>
              <li>Explain why the issue remains unresolved.</li>
              <li>Attach updated photographs where appropriate.</li>
              <li>
                Contact GCC at <a href="tel:1913">1913</a> if further assistance
                is needed.
              </li>
            </ol>
          </div>
        )}
      </section>

      {/* F. Important Tips */}
      <section className="guidance-card" aria-labelledby="guide-tips-heading">
        <button
          type="button"
          className="guidance-card-toggle"
          aria-expanded={expandedSections.tips}
          onClick={() => toggleSection("tips")}
        >
          <div>
            <span className="guidance-badge">Section F</span>
            <h3 id="guide-tips-heading">Important Tips</h3>
          </div>
          <span className="guidance-chevron" aria-hidden="true">
            {expandedSections.tips ? "−" : "+"}
          </span>
        </button>

        {expandedSections.tips && (
          <div className="guidance-card-body">
            <ul>
              <li>Provide the correct complaint location.</li>
              <li>Select the relevant complaint category.</li>
              <li>Write a clear description.</li>
              <li>Upload supporting photographs where useful.</li>
              <li>Use an active mobile number for OTP verification.</li>
              <li>Save the complaint reference number.</li>
              <li>Avoid unnecessary duplicate complaints.</li>
              <li>
                Never share OTPs with anyone claiming to be a GCC official.
              </li>
            </ul>
          </div>
        )}
      </section>

      {/* Official GCC Links */}
      <section className="guidance-card guidance-links-card" aria-labelledby="guide-links-heading">
        <div className="guidance-card-body">
          <h3 id="guide-links-heading">Official GCC Links</h3>
          <ul className="guidance-official-links">
            <li>
              <strong>PGR Portal:</strong>{" "}
              <a
                href={PGR_PORTAL_URL}
                target="_blank"
                rel="noopener noreferrer"
              >
                {PGR_PORTAL_URL}
              </a>
            </li>
            <li>
              <strong>GCC Website:</strong>{" "}
              <a
                href={GCC_WEBSITE_URL}
                target="_blank"
                rel="noopener noreferrer"
              >
                {GCC_WEBSITE_URL}
              </a>
            </li>
            <li>
              <strong>Helpline:</strong> <a href="tel:1913">1913</a>
            </li>
            <li>
              <strong>WhatsApp:</strong>{" "}
              <a
                href="https://wa.me/919445061913"
                target="_blank"
                rel="noopener noreferrer"
              >
                9445061913
              </a>
            </li>
          </ul>
        </div>
      </section>
    </div>
  );
}
