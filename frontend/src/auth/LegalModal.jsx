import { useEffect, useRef } from "react";
import { LEGAL_DOCS } from "./legalContent";

// Accessible dialog: Escape / backdrop click / button close it, focus moves into it
// and returns to the link that opened it, and the page behind does not scroll.
export default function LegalModal({ doc, onChangeDoc, onClose }) {
  const closeRef = useRef(null);
  const content = LEGAL_DOCS[doc];

  useEffect(() => {
    const opener = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();

    const onKeyDown = (event) => {
      if (event.key === "Escape") onClose();
      if (event.key === "Tab") {
        const dialog = document.getElementById("legal-dialog");
        const items = dialog?.querySelectorAll("button, [href]");
        if (!items?.length) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
      if (opener instanceof HTMLElement) opener.focus();
    };
  }, [onClose]);

  return (
    <div className="legal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <section id="legal-dialog" className="legal-dialog" role="dialog" aria-modal="true" aria-labelledby="legal-title">
        <header className="legal-header">
          <h2 id="legal-title">{content.title}</h2>
          <button ref={closeRef} type="button" className="legal-close" onClick={onClose} aria-label="Close">
            ×
          </button>
        </header>

        <div className="legal-tabs" role="tablist">
          {Object.entries(LEGAL_DOCS).map(([key, value]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={key === doc}
              className={key === doc ? "active" : ""}
              onClick={() => onChangeDoc(key)}
            >
              {value.title}
            </button>
          ))}
        </div>

        <div className="legal-body">
          {content.draft && (
            <p className="legal-draft">Draft wording for review — to be replaced with the approved GCC text.</p>
          )}
          {content.sections.map((section) => (
            <div key={section.heading}>
              <h3>{section.heading}</h3>
              {section.body.map((paragraph) => (
                <p key={paragraph}>{paragraph}</p>
              ))}
            </div>
          ))}
        </div>

        <footer className="legal-footer">
          <button type="button" className="auth-primary" onClick={onClose}>
            Close
          </button>
        </footer>
      </section>
    </div>
  );
}
