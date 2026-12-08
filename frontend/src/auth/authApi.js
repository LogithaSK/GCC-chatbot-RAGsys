import { API_BASE_URL } from "../config";

export class AuthError extends Error {
  constructor(code, message) {
    super(message);
    this.name = "AuthError";
    this.code = code;
  }
}

export const AUTH_DEMO_MODE = false;

function extractErrorMessage(data, status) {
  if (typeof data?.detail === "string" && data.detail.trim()) {
    return data.detail.trim();
  }

  if (Array.isArray(data?.detail) && data.detail.length > 0) {
    const first = data.detail[0];
    const loc = Array.isArray(first?.loc) ? first.loc.join(".") : "";
    if (loc.includes("otp")) {
      return "Enter a valid 6-digit OTP.";
    }
    if (loc.includes("mobile_number")) {
      return "Enter a valid 10-digit Indian mobile number.";
    }
    if (typeof first?.msg === "string" && first.msg.trim()) {
      return first.msg.trim();
    }
  }

  if (status === 422) {
    return "Please check the entered details and try again.";
  }
  if (status === 503) {
    return "Authentication service is temporarily unavailable. Please try again shortly.";
  }
  if (status >= 500) {
    return "Authentication server error. Please try again shortly.";
  }
  return "Authentication request failed.";
}

async function apiRequest(endpoint, body, { withCredentials = false } = {}) {
  let response;

  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      ...(withCredentials ? { credentials: "include" } : {}),
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new AuthError(
      "NETWORK",
      "Unable to connect to GCC backend. Please check whether the backend is running."
    );
  }

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const message = extractErrorMessage(data, response.status);

    let code = "UNKNOWN";

    if (response.status === 400 || response.status === 422) {
      code = "INVALID_OTP";
    } else if (response.status === 401 || response.status === 403) {
      code = "UNAUTHORIZED";
    } else if (response.status === 429) {
      code = "RATE_LIMITED";
    } else if (response.status === 503) {
      code = "SERVICE_UNAVAILABLE";
    } else if (response.status >= 500) {
      code = "SERVER_ERROR";
    }

    throw new AuthError(code, message);
  }

  return data;
}

export async function fetchCurrentUser(accessToken) {
  if (!accessToken) {
    throw new AuthError("UNAUTHORIZED", "Authentication required.");
  }

  let response;

  try {
    response = await fetch(`${API_BASE_URL}/api/auth/me`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
    });
  } catch {
    throw new AuthError(
      "NETWORK",
      "Unable to connect to GCC backend. Please check whether the backend is running."
    );
  }

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const message =
      data.detail || "Your session has expired. Please sign in again.";

    if (response.status === 401 || response.status === 403) {
      throw new AuthError("UNAUTHORIZED", message);
    }

    throw new AuthError("NETWORK", message);
  }

  return data;
}

export async function requestOtp({
  mobile,
  privacyNoticeAccepted,
  termsAccepted,
}) {
  return apiRequest("/api/auth/request-otp", {
    mobile_number: mobile,
    privacy_notice_accepted: privacyNoticeAccepted,
    terms_accepted: termsAccepted,
  });
}

export async function verifyOtp({ mobile, otp }) {
  const data = await apiRequest(
    "/api/auth/verify-otp",
    {
      mobile_number: mobile,
      otp,
    },
    { withCredentials: true }
  );

  if (!data.access_token) {
    throw new AuthError(
      "UNKNOWN",
      "OTP was verified, but the backend did not return an access token."
    );
  }

  return data;
}

export async function refreshSession() {
  const data = await apiRequest("/api/auth/refresh", undefined, {
    withCredentials: true,
  });

  if (!data.access_token) {
    throw new AuthError("UNAUTHORIZED", "Your session has expired. Please sign in again.");
  }

  return data;
}

export async function signOutRemote() {
  await fetch(`${API_BASE_URL}/api/auth/logout`, {
    method: "POST",
    credentials: "include",
  });
  return true;
}
