import { useState } from "react";
import AuthLayout from "./AuthLayout";
import MobileRegistration from "./MobileRegistration";
import OtpVerification from "./OtpVerification";
import AuthSuccess from "./AuthSuccess";
import { AuthError, requestOtp, verifyOtp } from "./authApi";
import { isValidMobile, maskMobile } from "./validation";

// Stages: "mobile" -> "otp" -> "success". Guest access skips straight out.
// The full mobile number only ever lives in this component's memory.
export default function AuthFlow({ initialNotice = "", onAuthenticated, onGuest }) {
  const [stage, setStage] = useState("mobile");
  const [mobile, setMobile] = useState("");
  const [consent, setConsent] = useState(false);
  const [verifiedSession, setVerifiedSession] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const maskedMobile = maskMobile(mobile);

  const messageFor = (err) =>
    err instanceof AuthError ? err.message : "Something went wrong. Please check your connection and try again.";

  async function handleSendOtp() {
    if (!isValidMobile(mobile) || !consent || loading) return;
    setLoading(true);
    setError("");
    
    try {
      await requestOtp({
        mobile,
        privacyNoticeAccepted: consent,
        termsAccepted: consent,
      });

      setNotice("");
      setStage("otp");
    }catch (err) {
      setError(messageFor(err));
    } finally {
    setLoading(false);
    }
  }

  async function handleVerify(otp) {
    if (loading) return;
    
    setLoading(true);
    setError("");
    
    try {
      const result = await verifyOtp({ mobile, otp });
      setVerifiedSession(result);
      setStage("success");
    } catch (err) {
      setError(messageFor(err));
    } finally {
      setLoading(false);
    }
  }

  // Resolves true when a new code was requested (so the OTP screen can reset).
  async function handleResend() {
    setError("");
    setNotice("");
    
    try {
      await requestOtp({
        mobile,
        privacyNoticeAccepted: consent,
        termsAccepted: consent,
      });

    setNotice("A new OTP has been requested.");
    return true;
    } catch (err) {
      setError(messageFor(err));
      return false;
    }
  }
    
  function handleChangeNumber() {
    setError("");
    setNotice("");
    setStage("mobile");
  }

  return (
    <AuthLayout>
      {stage === "mobile" && (
        <div className="auth-intro">
          <h1 className="auth-welcome">Welcome to GCC Assist</h1>
          <p>Access your Greater Chennai Corporation grievance information securely.</p>
          {initialNotice && !error && (
            <div className="auth-banner info" role="status">
              {initialNotice}
            </div>
          )}
        </div>
      )}

      {stage === "mobile" && (
        <MobileRegistration
          mobile={mobile}
          onMobileChange={setMobile}
          consent={consent}
          onConsentChange={setConsent}
          loading={loading}
          error={error}
          onSubmit={handleSendOtp}
          onGuest={onGuest}
        />
      )}

      {stage === "otp" && (
        <OtpVerification
          maskedMobile={maskedMobile}
          loading={loading}
          error={error}
          notice={notice}
          onVerify={handleVerify}
          onResend={handleResend}
          onChangeNumber={handleChangeNumber}
        />
      )}

     {stage === "success" && (
      <AuthSuccess
      maskedMobile={maskedMobile}
      onContinue={() =>
        onAuthenticated({
          maskedMobile,
          accessToken: verifiedSession.access_token,
        })
      }
    />
)}
    </AuthLayout>
  );
}
