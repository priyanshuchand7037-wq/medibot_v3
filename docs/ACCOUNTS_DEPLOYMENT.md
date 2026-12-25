# Accounts, MongoDB and free deployment

The app now implements verified email/password accounts, registration validation, resend-verification and password reset, opaque HttpOnly sessions, origin and CSRF checks, owner-scoped text history, opt-in saving, session revocation, and history/account deletion. Firebase Authentication owns password hashing and email verification. MongoDB stores verified-account profiles, hashed session identifiers, bounded abuse-control counters and optional chat history. No password, Firebase ID/refresh token, patient upload, or private-book source passage is saved in MongoDB.

## Configuration

Keep these in backend secrets only:

```dotenv
MONGODB_URI=mongodb+srv://DATABASE_USER:PASSWORD@YOUR_CLUSTER/?retryWrites=true&w=majority
MONGODB_DB=medibot
FIREBASE_WEB_API_KEY=YOUR_FIREBASE_WEB_API_KEY
FRONTEND_URL=https://YOUR_PROJECT.pages.dev
CORS_ORIGINS=https://YOUR_PROJECT.pages.dev
AUTH_COOKIE_SECURE=true
SESSION_DAYS=7
HISTORY_MAX_CONVERSATIONS=50
HISTORY_MAX_TURNS=100
PROXY_SHARED_SECRET=YOUR_RANDOM_SHARED_PROXY_SECRET
```

The database user should have **readWrite on `medibot` only**, limited to this cluster. Add the development IP and Render's outbound addresses to Atlas Network Access. Do not copy MongoDB credentials into the frontend or GitHub. For local development, use `FRONTEND_URL=http://127.0.0.1:5173`, include that exact origin in CORS, set `AUTH_COOKIE_SECURE=false` and `DEPLOYMENT_MODE=private-local`. Public mode refuses account availability if cookies are not secure or the frontend URL is not HTTPS. Accounts remain explicitly unavailable when either MongoDB or Firebase is missing; guest chat still works.

## Firebase Spark setup (no billing needed)

1. Create a project at [Firebase Console](https://console.firebase.google.com/) using the Spark/free plan. Analytics is optional.
2. Authentication → Get started → Sign-in method: enable **Email/Password**. No SMS provider, phone authentication, paid Identity Platform feature or service-account key is needed by this app.
3. Project settings → General → Your apps: register a Web app. Copy its `apiKey` into the backend's `FIREBASE_WEB_API_KEY`. It remains backend-only in this implementation. Restrict that API key to Identity Toolkit API as appropriate for server requests; browser-referrer restrictions do not work for backend calls.
4. Authentication → Settings → Authorized domains: add the actual Pages hostname. Add `localhost` / `127.0.0.1` only if testing local links. New projects may not include local domains automatically.
5. Authentication → Settings → Password policy: require at least **12 characters**. The frontend/backend also enforce a 12–128 character signup/reset passphrase. Login accepts existing passwords without silently trimming/changing them.
6. Authentication → Templates: customize the email action handler URL for verification/reset to **`https://YOUR_PROJECT.pages.dev/auth/action`**. Firebase appends `mode` and `oobCode`. This is essential for resetting Medibot sessions after a password reset; do not leave the reset flow on an unrelated hosted handler. The app removes codes from the address bar immediately, consumes them only on confirmation, and doesn't sign a user in just because they opened a link.
7. Verify sender/project branding and email-enumeration protection settings. Test actual verification, resend and reset emails using your own test account. Free email quotas apply; the app displays provider/quota failures and never pretends an email was sent when the provider reports failure.

No Firebase admin credential is needed: the backend calls Google's HTTPS Identity Toolkit endpoints for signup, password sign-in, account lookup and email-code actions. It issues its own revocable session only after Google confirms `emailVerified=true`. The browser never supplies a trusted user ID.

## Cloudflare Pages: keep login cookies first-party

Use **Root directory `frontend`**, build command **`npm run build`**, output **`dist`**, Node **22**. Set the build environment variable **`VITE_API_BASE_URL=/api`**. This supersedes the older direct-backend-URL setup when accounts are used.

The included `frontend/functions/api/[[path]].ts` proxies the allowed API routes to Render. Set these **Pages Functions runtime variables** for production (and separately for any intentionally enabled preview):

```dotenv
BACKEND_ORIGIN=https://YOUR_RENDER_SERVICE.onrender.com
PROXY_SHARED_SECRET=THE_SAME_SECRET_AS_RENDER
```

`BACKEND_ORIGIN` is the HTTPS origin only, not a path. Keep the proxy secret outside `VITE_` variables. The proxy forwards only required headers, sets its own trusted visitor-IP header, preserves HttpOnly Set-Cookie responses, rejects arbitrary paths/insecure destinations, and disables caching. It does not expose database/API secrets. `frontend/public/_routes.json` limits Functions invocation to `/api/*`, so static pages don't use a Function. Pages Functions have separate free Workers quotas; see [limits](https://developers.cloudflare.com/workers/platform/limits/).

Why this matters: `pages.dev` and `onrender.com` are different sites. Calling Render directly from a Pages website can make login depend on third-party cookies, which some browsers block. The same-origin `/api` proxy avoids that dependency. Local development can continue using direct `http://127.0.0.1:8000` with credentialed CORS.

## Render

Root directory **`backend`**, build **`pip install -r requirements.txt`**, start **`uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log`**, health path **`/health`**, plan **Free**, Python **3.13.12**. Add the secrets above plus existing Groq settings. Keep `DEPLOYMENT_MODE=public` and `ENABLE_PRIVATE_REFERENCE=false`. The private Gale book is not redistributed in the public app.

The database is external to Render and survives restarts. Startup pings Atlas and ensures the unique-email, session-expiry and history-ownership indexes. Unreachable storage disables accounts instead of creating a fake in-memory account store. `/health` reports `database_connected` and `accounts` without revealing credentials. A general `/health` success alone does not prove email delivery is configured.

## User behavior

- New users verify their email before sign-in. Display names and emails are validated, extra account fields are rejected, and validation responses omit submitted passwords.
- Save my chat history is **off by default**. Enabling it saves later chat questions/answers and minimal source references only. Uploaded reports/photos and report/photo explanations are not persisted by this history feature.
- Every saved-history read, continuation and deletion includes a server-verified owner filter. A conversation ID is never sufficient authorization. Continuing another user's ID is rejected before any AI request is made.
- Session cookies are HttpOnly, SameSite=Lax and Secure in public mode, with no Domain attribute. Stored identifiers are hashed; expiry is checked on every request, independently of MongoDB TTL cleanup. Mutating account/history calls and authenticated chat require a synchronizer CSRF token and an allowed Origin.
- Account attempts use bounded, expiring per-IP/per-email counters. The proxy's visitor-IP header is trusted only with the shared secret. Other provider and upload limits remain in effect.
- History limits are enforced server-side, including an atomic per-account reservation for new conversations. A failed save does not erase the answer; the UI explicitly says it wasn't saved. Deletion counters and ownership filters prevent one account from deleting another's text.
- Sign out clears this browser's displayed health state. Sign out on all devices and password reset revoke sessions. Account deletion requires the current password and removes the managed identity and local saved chats. If external identity deletion succeeds but storage cleanup fails, the account is marked deleting and cannot sign in; an operator must finish cleanup of that marked UID. This limitation is explicit, not a successful-deletion claim.

## Verification commands

From the project folder:

```powershell
.\.venv\Scripts\python -m pip install -r backend\requirements-dev.txt
cd backend
..\.venv\Scripts\python -m pytest -q
cd ..\frontend
npm ci
npm run build
node --test tests/proxy.test.mjs
npm run test:e2e
```

Automated tests replace live identity/database services with labelled synthetic fixtures. They never connect to the operator's Atlas/Firebase account. An additional live Atlas ping/index check was performed separately. Do not claim production verification/reset emails work until tested with a configured Firebase project and the actual public action URL. Tests are not an independent security audit or a medical accuracy certification.
