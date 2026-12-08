# GCC Assist – Frontend

React 19 + Vite 8 single-page app for the Greater Chennai Corporation grievance chatbot
(text chat, voice assistant, and the new mobile-number authentication flow).

## Run locally

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # production build into dist/
npm run lint
```

The backend (FastAPI) is expected at `http://127.0.0.1:8000`. In dev, Vite proxies `/api` and
`/health` to it (`vite.config.js`; override with `VITE_BACKEND_URL`). Optional settings are in
`.env.example`; the main one is `VITE_API_BASE_URL` (default: empty = use the proxy).

## Authentication flow (frontend only)

`Welcome / Verify mobile number (+ Privacy Notice, consent)` → `OTP` → `Success` → existing chat.
`Continue as Guest` enters the chat with general FAQ access only.

- Mobile: +91, exactly 10 digits, starts with 6–9; digits-only input; `+91…` pastes are normalised.
- Send OTP stays disabled until the number is valid **and** the consent box is ticked.
- Privacy Notice / Terms & Conditions open in a modal (the Terms text is **draft wording** to replace).
- OTP: 6 boxes (paste/autofill supported), masked number, 30 s resend countdown, change number.
- Guests: banner + "Sign in" in the sidebar; questions about a specific complaint (status of "my
  complaint", complaint numbers) are intercepted with a "Verification required" prompt.
  This is a UX guard only — **the backend must enforce it**.
- Only the access mode and a masked number are stored (`sessionStorage`). Never the full number or OTP.
  Signing out also clears saved chats from the browser.

### Demo mode

No OTP backend exists yet, so under `npm run dev` the screens use a clearly labelled local simulation
(`VITE_AUTH_DEMO_MODE`): no SMS is sent and nothing is verified. OTP `123456` succeeds; any other
code shows the error state. In production builds demo mode is off, and Send OTP reports that the
service is not connected.

## Backend integration points (to implement later)

All in `src/auth/authApi.js`. No endpoint paths or payloads are assumed — fill in the `TODO(backend)` blocks.

| Function | Purpose |
|---|---|
| `requestOtp({ mobile })` | Send an OTP to the mobile number |
| `verifyOtp({ mobile, otp })` | Verify the OTP and establish a session/token |
| `signOutRemote()` | Invalidate the server session |

Throw `AuthError(code, message)` with `NOT_CONFIGURED`, `NETWORK`, `INVALID_OTP`, `OTP_EXPIRED`,
`RATE_LIMITED` or `UNKNOWN`. Also needed: sending the session token with `/api/chat` calls
(`src/App.jsx`, `sendMessage`) and server-side restriction of complaint data for guests.

## Files changed / added

Modified
- `src/main.jsx` – renders `AuthGate` (which renders `App`) instead of `App` directly.
- `src/App.jsx` – accepts optional `auth` prop; guest banner, account card, guest guard; API base URL now from `config.js`.
- `README.md` – this file.

Added
- `src/config.js` – `VITE_API_BASE_URL` (falls back to the old `VITE_API_URL`), demo-mode flag.
- `src/auth/AuthGate.jsx` – chooses auth flow vs chat; sign-in/out handling.
- `src/auth/AuthFlow.jsx`, `AuthLayout.jsx`, `MobileRegistration.jsx`, `PrivacyNotice.jsx`, `LegalModal.jsx`, `OtpVerification.jsx`, `AuthSuccess.jsx` – the screens.
- `src/auth/guestAccess.jsx`, `guestRules.js` – guest UI and the complaint-query guard.
- `src/auth/authApi.js` – API placeholders; `authSession.js` – session flag; `validation.js`; `legalContent.js`; `icons.jsx`; `auth.css`.
- `.env.example`.

Unchanged: `VoiceAssistant.jsx`, `conversationStore.js`, `App.css`, `index.css`, `vite.config.js`, all backend code.
