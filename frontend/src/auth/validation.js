export const MOBILE_LENGTH = 10;
export const OTP_LENGTH = 6;

// Typed input: keep digits only, at most 10.
export function sanitizeMobile(value) {
  return String(value ?? "").replace(/\D/g, "").slice(0, MOBILE_LENGTH);
}

// Pasted input: also drop a leading +91 / 91 / 0 so "+91 98765 43210" works.
export function normalizePastedMobile(value) {
  let digits = String(value ?? "").replace(/\D/g, "");
  if (digits.length > MOBILE_LENGTH && digits.startsWith("91")) digits = digits.slice(2);
  else if (digits.length > MOBILE_LENGTH && digits.startsWith("0")) digits = digits.slice(1);
  return digits.slice(0, MOBILE_LENGTH);
}

// Returns an error message, or "" when the number is valid.
export function validateMobile(digits) {
  if (!digits) return "Enter your 10-digit mobile number.";
  if (digits.length < MOBILE_LENGTH) {
    return `Mobile number must be exactly 10 digits (${digits.length} of 10 entered).`;
  }
  if (!/^[6-9]/.test(digits)) {
    return "Enter a valid Indian mobile number starting with 6, 7, 8 or 9.";
  }
  return "";
}

export const isValidMobile = (digits) => validateMobile(digits) === "";

// 9876543210 -> "+91 98••• ••210"
export function maskMobile(digits) {
  if (!digits || digits.length !== MOBILE_LENGTH) return "+91 ••••• •••••";
  return `+91 ${digits.slice(0, 2)}••• ••${digits.slice(-3)}`;
}
