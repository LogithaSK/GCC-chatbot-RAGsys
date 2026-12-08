// Central frontend configuration.
//
// VITE_API_BASE_URL  Backend base URL, e.g. http://127.0.0.1:8000
//                    Left empty (the default) requests go to /api/... on the Vite
//                    dev server, which proxies them to the backend (see vite.config.js).
//                    VITE_API_URL (the older variable) is still honoured.
// VITE_AUTH_DEMO_MODE  "true" / "false". When true, the authentication screens use a
//                    clearly-labelled local simulation instead of a real OTP service.
//                    Defaults to true during `npm run dev` and false in production builds.

const env = import.meta.env;

export const API_BASE_URL = String(
  env.VITE_API_BASE_URL ?? env.VITE_API_URL ?? ""
).replace(/\/+$/, "");

export const AUTH_DEMO_MODE =
  env.VITE_AUTH_DEMO_MODE === "true" ||
  (env.VITE_AUTH_DEMO_MODE !== "false" && env.DEV === true);

// Demo-mode OTP, only ever used when AUTH_DEMO_MODE is on.
export const DEMO_OTP = "123456";
