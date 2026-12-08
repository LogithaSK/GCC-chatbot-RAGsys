import "./auth.css";

export default function AuthLayout({ children, showFooter = true }) {
  return (
    <div className="auth-page">
      <div className="auth-shell">
        <header className="auth-header">
          <div className="auth-brand">
            <div className="brand-emblem">G</div>
            <div>
              <strong>GCC Assist</strong>
              <span>Public Grievance Support</span>
            </div>
          </div>
          <span className="auth-secure-pill">Secure access</span>
        </header>

        {children}

        {showFooter && <footer className="auth-footer">Greater Chennai Corporation · Public Grievance Support</footer>}
      </div>
    </div>
  );
}
