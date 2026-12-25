# Medibot V3

**Accounts and deployment:** verified email/password accounts and opt-in private text history are implemented. MongoDB Atlas stores saved chats; Firebase Authentication handles passwords, verification and reset emails. See [exact account and same-origin deployment setup](docs/ACCOUNTS_DEPLOYMENT.md). For public Cloudflare Pages deployments use `VITE_API_BASE_URL=/api` plus the included Pages Function with `BACKEND_ORIGIN` and `PROXY_SHARED_SECRET`; this replaces the older direct-backend URL instructions for cookie-based accounts. Account availability is explicitly disabled until real MongoDB/Firebase settings are present.

**Google Maps setup:** optional Google Places API (New) support is now included for on-page care cards and available ratings. See [exact Google key setup and testing steps](docs/GOOGLE_PLACES.md), including Google's no-billing Demo Key option for eligible local prototypes. Set `GOOGLE_PLACES_API_KEY` in backend secrets only; live Google results have not been verified without your key.

A responsive React/Vite PWA and FastAPI health-information app, built from scratch. It identifies itself as an AI assistant, not a doctor. It is an educational project: it does not diagnose, prescribe, interpret X-rays, or promise to eliminate hallucinations.

The December 17 update makes chat the landing page, adds four top tabs and a gradient design, improves multi-page report extraction, and adds on-page nearby-care cards. See [current UI/report behavior and limitations](docs/REDESIGN.md). Detailed AI explanations are now the default across chat, report explanation and photo analysis. AI submission uses an inline privacy disclosure, with no blocking popup; submitting with AI covers the health content and relevant source/book excerpts, and remembers only that preference across refreshes. The detail selector, extra More detail action and book badge have been removed.

**Start here:** the application works without an AI key in source-reading/manual-report mode. A free Groq API key activates conversational English/Hindi answers; an explicitly configured free vision model activates photo transcription and cautious skin descriptions. No local LLM, Ollama, paid plan, maps key, database, or admin PDF upload is required.

## What is implemented

| Flow | Working without a key | With a configured free AI account |
| --- | --- | --- |
| Ask Medibot | English MedlinePlus excerpts, cited source details, explicit unsupported answers, recent tab-local history | Short English/Hindi answers grounded in retrieved summaries, follow-up questions |
| Blood reports | Digital PDF extraction, editable test/value/unit/range fields, mandatory review, deterministic range comparisons, English/Hindi explanations for nine common test-name groups | Photo transcription with mandatory correction before comparison |
| Skin/burn photos | Upload preview, symptoms, clear unavailable state, general source reading and care links | Cautious visual descriptions; never confirmed diagnoses |
| Find Care | OpenStreetMap cards when its service is available; category-specific Google Maps search/directions links | Optional separate Google Places key enables Google cards and available ratings; no AI needed |
| Listen | Device/browser speech reads the displayed answer; missing Hindi voices get a clear message | No paid speech API |
| Android PWA | Manifest, regular/maskable icons, install prompt, cached offline shell, update notice | Health requests still need internet |

**Limits:** no-key chat is an English source excerpt, not a simulated AI conversation. Full Hindi chat needs AI; unsupported and urgent guidance and common report explanations are bilingual without AI. Unknown report tests get an explicit unsupported explanation. Scanned PDFs, unusual layouts, non-numeric values, comma-formatted numbers, missing units, and ambiguous population ranges may require manual entry. PDF extraction does not send PDFs to Groq. Photos require vision configuration. Live Groq inference and physical Android installation were not tested because no key/device or deployment account was supplied.

## Project layout

```text
frontend/                   React + TypeScript, Vite, Lucide, self-hosted fonts
  src/                      UI, API client, responsive styles
  public/                   PWA icons, favicon, Cloudflare security headers
  e2e/                      Chromium flows, accessibility and PWA checks
backend/
  app/                      API, retrieval, provider, range comparison, education
  data/topics.json          Real approved public summaries (not patient content)
  scripts/update_knowledge.py   Repeatable MedlinePlus XML importer
  scripts/evaluate.py       Synthetic evaluation and retrieval benchmark
  tests/fixtures/           Explicitly synthetic PDF/image; no patient records
docs/                       Measured evaluation outputs and manual review
.github/workflows/          CI and scheduled knowledge updates
render.yaml                 Render Free deployment configuration
```

## Run locally on Windows (PowerShell)

Install Python 3.13+ and Node.js 22.12+ with npm. This workspace was tested with Python 3.14.2 and Node 24.18.1. Run these commands **from the project root**:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local
Set-Location frontend
npm ci
Set-Location ..
```

The approved corpus and synthetic fixtures are already included. To refresh the corpus and regenerate development fixtures/icons:

```powershell
Set-Location backend
..\.venv\Scripts\python -m scripts.update_knowledge
..\.venv\Scripts\python -m scripts.make_fixtures
Set-Location ..
```

Open **Terminal 1**, from the project root:

```powershell
Set-Location backend
..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open **Terminal 2**, from the project root:

```powershell
Set-Location frontend
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Check [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) and interactive API docs at `/docs`. Stop either server with Ctrl+C. Restart the backend after changing its `.env`. Vite also needs a restart after changing frontend environment variables.

On macOS/Linux, create the same `.venv`, use `.venv/bin/python` / `../.venv/bin/python` in place of the Windows executables, `cp` instead of `Copy-Item`, and `cd` instead of `Set-Location`. CI runs on Linux.

## Everyday conversation and answer detail

Greetings such as “hello”, “hi”, “नमस्ते”, thanks and simple help questions receive friendly local replies. They do not require medical citations or an external AI call. A greeting combined with a health question still goes through medical retrieval.

Ask Medibot uses detailed answers automatically, with headings and short points when supported by the retrieved sources. There is no answer-length selector or More detail button. The AI is asked to explain general options, uncertainty and useful next steps without inventing facts or personal prescriptions. Provider/key failures are identified explicitly; source excerpts are labelled when AI was not used.

A broad word such as “sugar” starts with general blood-glucose/food context and a clarifying question, rather than assuming a diagnosis or giving clinical cutoffs. Follow-ups such as “What foods should I eat?” can retain the latest blood-glucose topic and retrieve the Diabetic Diet summary. Relevant sentence windows are selected under a bounded provider-context budget, with full originals retained in source details. A header saying AI is enabled describes **new questions**; each old answer retains its original source-reading/AI mode.

The approved corpus contains summaries, not complete medical textbooks. Better retrieval and answer structure improve how much relevant content is used; they do not create coverage that the source lacks or guarantee that a model will follow every instruction. Additional reference content would require its own approved reuse terms and an updated evaluation.

The named Gale Volume 1 PDF can now be indexed as a **private local reference**, with entry/year/page citations. It is not included in the public corpus or deployment. The one-time AI permission explicitly covers relevant book excerpts when this private reference is available. See [private-reference setup and limits](docs/PRIVATE_REFERENCE.md). Answers render actual headings, bullets and numbered steps; Listen reads the same visible text.

## Activate live AI (optional)

1. Create a free Groq account and API key in the [Groq console](https://console.groq.com/keys). Review its [data policy](https://console.groq.com/docs/your-data) before using personal content. Do not enable a paid plan for this demo.
2. Open **backend/.env**, never a frontend file. Set `GROQ_API_KEY` to your key and `GROQ_TEXT_MODEL=openai/gpt-oss-20b`.
3. For photos, first confirm `qwen/qwen3.8-27b` is available in **your free account**, then set `GROQ_VISION_MODEL=qwen/qwen3.8-27b`. Leave it empty to disable vision. Current availability is documented in [Groq vision docs](https://console.groq.com/docs/vision); access can change.
4. Restart the backend. `/health` should show `chat_ai: true`, and `vision_ai: true` if a vision model is configured. These flags indicate configuration, not a successful provider authentication test.
5. Submit a non-personal question. On first use, a short inline sharing confirmation appears; no AI request runs until you choose **Agree & send**. This remembers permission on this device. Check the answer sources. In Hindi, check meaning, uncertainty, values and units before relying on it. For photos, start with a non-personal test image. Provider errors are shown explicitly; no mock analysis is returned.

Typing a question, choosing a file or opening a tab sends **no external AI request**. A first submission waits for the inline sharing confirmation; cancellation leaves the question unsent. Later AI actions use the remembered permission. Backend PDF parsing and deterministic comparisons do not require external-AI consent. Only the AI permission preference is stored in local storage. Guest chats, reports and photos remain tab-local; verified users can separately opt in to MongoDB chat history. The shield icon in the header opens **Privacy & AI settings**, including **Forget AI permission**. This clears permission and requires confirmation on the next AI submission. No native confirmation popup or persistent sharing banner is shown. Provider outages/free-limit errors remain visible; no analysis is fabricated.

The frontend uses a restrained medical theme with boxed navigation, matching workspace cards, a separate chat composer, grouped upload/location controls and source details on demand. Photo upload and symptoms appear side by side on larger screens and stack on mobile. Repeated instruction panels, page subtitles and the informational footer are removed. AI identity remains in the compact brand caption; source citations remain attached to answers.

## Environment variables

| Variable | Where | Value / purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | Backend only | Optional secret; blank disables AI |
| `GROQ_TEXT_MODEL` | Backend | `openai/gpt-oss-20b` |
| `GROQ_VISION_MODEL` | Backend | Blank by default; optionally `qwen/qwen3.8-27b` |
| `CORS_ORIGINS` | Backend | Exact comma-separated origins, with scheme and no path; production uses your exact Pages URL |
| `PORT` | Render | Supplied by Render; used by the start command |
| `MAX_UPLOAD_MB` | Backend | `6`; keep at 6 to match frontend validation |
| `RATE_LIMIT_PER_MINUTE` | Backend | `20` per network IP, in memory; shared networks share the limit |
| `VITE_API_BASE_URL` | Frontend build | `/api` on Cloudflare Pages for first-party sign-in cookies; direct `http://127.0.0.1:8000` for local development |
| `PYTHON_VERSION` | Render | `3.13.12`, matching the deployment blueprint |

Every `VITE_` value is public. **Never put keys or secrets in a `VITE_` variable.** Production has no localhost fallback: a missing backend URL displays a configuration error.

## Publish this folder to GitHub

Install Git and sign in to your own GitHub account. Create an **empty** repository called `medibot-v3` on GitHub; do not initialize a second README there. A public repository can use free GitHub Actions for the public knowledge-update job. Only publish this source and public/synthetic data.

From this project's root in PowerShell, replace `YOUR_USERNAME`:

```powershell
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Build Medibot V3"
git remote add origin https://github.com/YOUR_USERNAME/medibot-v3.git
git push -u origin main
```

Before committing, confirm `.env`, `.env.local`, `.venv`, `node_modules`, private uploads, and conversations are absent from staged files. `.gitignore` covers the runtime/dependency folders and environment files. Synthetic fixtures are safe to publish and labelled. If Git asks for your name/email, configure your own Git identity and repeat the commit. Authenticate the push using GitHub's supported browser/token flow, not an account password.

## Deploy the backend to Render Free

1. Sign in to Render and connect the GitHub repository. Choose **New → Web Service** (a native Python service).
2. Set these exact fields:

| Render field | Value |
| --- | --- |
| Branch | `main` |
| Root Directory | `backend` |
| Runtime | Python |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log` |
| Instance Type | **Free** |
| Health Check Path | `/health` |
| Auto Deploy | On commit |

3. Set `PYTHON_VERSION=3.13.12`. Initially set `CORS_ORIGINS=http://localhost:5173` until Pages gives you its URL. Set optional Groq variables from the table above. No persistent disk or database is required.
4. Deploy. Copy the assigned backend URL. Open `https://YOUR-SERVICE.onrender.com/health`; expect JSON with `status: "ok"`, a non-zero topic count, knowledge dates, and AI configuration flags. The first request after inactivity can take about a minute.
5. Keep the **entire `backend/data/topics.json`** in GitHub. Every instance rebuilds the in-memory retrieval index from that snapshot at startup. If the snapshot is absent, startup automatically fetches the NLM XML and fails visibly if that is unavailable. Restarting or deleting temporary runtime files does not destroy the repository's copy.

The root `render.yaml` also supports Render's Blueprint flow. The manual field values above match it. The native start command expands Render's `PORT`; no hardcoded production port or localhost bind is used.

## Deploy the frontend to Cloudflare Pages

1. Sign in to Cloudflare. In **Workers & Pages**, choose **Pages → Connect to Git** / import an existing repository. Choose Pages rather than creating a Workers-only application.
2. Connect `medibot-v3`, choose branch `main`, and set:

| Pages field | Value |
| --- | --- |
| Framework preset | Vite (or None with the settings below) |
| Root directory | `frontend` |
| Build command | `npm run build` |
| Build output directory | `dist` |
| Environment variable | `VITE_API_BASE_URL=/api` |
| Node version variable | `NODE_VERSION=22` |

3. Pages installs dependencies using `frontend/package-lock.json`. Configure Pages Functions runtime `BACKEND_ORIGIN=https://YOUR-SERVICE.onrender.com` and the same `PROXY_SHARED_SECRET` as Render. Deploy and copy the production URL. The `functions/api/[[path]].ts` proxy keeps session cookies on the website origin. See [account setup](docs/ACCOUNTS_DEPLOYMENT.md).
4. Return to **Render → Environment** and replace `CORS_ORIGINS` with this exact HTTPS origin. No trailing path or wildcard. For two intentionally supported origins, separate them with a comma. Save/redeploy Render.
5. Open the Pages URL and wait for the topic count in the footer. If the backend URL changes, update the Pages Function's `BACKEND_ORIGIN`. Changing `VITE_API_BASE_URL` requires a rebuild because Vite variables are compiled into the assets.

Preview deployment URLs are distinct origins. They are not automatically trusted. Use the production URL for testing or explicitly add the exact preview origin to CORS. For a custom domain, add its exact origin to Render too.

## Verify deployment and install on Android

Use only synthetic/non-personal data for these checks:

1. Open backend `/health`. Confirm topic count and dates; check the Render deploy logs if startup fails. Access logs are disabled by the provided start command.
2. Open the public frontend on laptop and phone. Ask “What is anemia?” with AI consent **off**; confirm the source is MedlinePlus's Anemia page. Try an unrelated question; expect an unsupported response.
3. Try the labelled sample report, change a value, and verify that the review checkbox resets. Compare 10.2 against 12–15.5 with unit g/dL: below; correct to 13.2: within. Clear the unit: needs clarification. No value should diagnose a disease.
4. Switch to Hindi and explain the reviewed report. Test Listen. Missing Hindi voices should show a message. With live AI configured and consent on, test English/Hindi chat and read original sources.
5. Try skin upload with vision disabled: no analysis. With a working free vision model, verify a cautious description, uncertainty and questions; reject unsupported diagnoses. Check a deliberate invalid key/free-limit response is an explicit error.
6. Open Find Care. Location should be requested **only** after pressing “Use my current location.” Enter a city instead if you prefer. Maps opens a search; choose a result and press **Directions** there. Verify services/hours directly with the provider.
7. On Android Chrome, visit the **HTTPS Pages URL**. Use Medibot's Install button if shown, or Chrome's menu → **Add to home screen / Install app**. Launch it from the new icon. No Play Store release is involved. If the option is absent, check HTTPS, the manifest/icons and service worker, and whether it is already installed.
8. After one online load, turn airplane mode on and reopen/reload. The app shell should open, while health requests explain they need internet. Conversations/uploads are not cached. Turn connectivity back on before sending questions.

No public deployment URL has been verified in this workspace; account connection and deployment remain your steps.

## Automatic approved-knowledge updates

The importer discovers the latest compressed health-topic XML at [MedlinePlus XML Files](https://medlineplus.gov/xml.html). It selects English records and stores **only title, URL, creation date, aliases and full summary** plus dataset/retrieval dates and XML checksum. It never crawls linked sites, drug monographs, encyclopedia articles, images, or third-party text. It rejects a suspiciously incomplete corpus (fewer than 500 topics) and replaces the snapshot atomically.

[MedlinePlus's reuse policy](https://medlineplus.gov/about/using/usingcontent/) permits these public-domain health-topic summaries with attribution. Every source view credits **Source: MedlinePlus, National Library of Medicine.** A retrieval date is not a medical review date. Hindi AI output and the small reviewed Hindi report glossary are not official NLM translations.

`.github/workflows/knowledge-update.yml` runs Tuesday–Saturday at 10:30 UTC (16:00 IST), and manually on demand. It fetches/validates the XML, runs backend tests, and commits **only** `backend/data/topics.json`. No server filesystem or paid cron is required.

To activate/check it on GitHub:

1. Open the repository's **Actions** tab and enable workflows if prompted. In **Settings → Actions → General**, allow the workflow to write repository contents if your organization requires that setting. Branch rules must permit the update bot's commit; otherwise use a bot PR workflow consistent with your repository policy.
2. Choose **Update approved MedlinePlus knowledge → Run workflow → main**.
3. Open its run. All steps should be green; its summary shows topic count, retrieval time and dataset date. Confirm a new public-corpus commit exists and `topics.json` has the expected `fetched_at` value.
4. Confirm Render's auto-deploy picked up that commit. If it did not, use **Manual Deploy → Deploy latest commit**. Check `/health`'s knowledge timestamp after deployment. A green Actions job alone does not prove your backend has deployed the new snapshot.

GitHub schedules can be delayed and are disabled after prolonged inactivity in public repositories (see [GitHub schedule docs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)). Check Actions periodically and re-enable if necessary. This is an automated repeatable refresh, not a guarantee that every upstream change appears instantly.

## Tests and measured evaluation

From the project root (PowerShell):

```powershell
Set-Location backend
..\.venv\Scripts\python -m pytest -q
..\.venv\Scripts\python -m scripts.evaluate
Set-Location ..\frontend
npm ci
npx playwright install chromium
npm run build
npm run test:e2e
Set-Location ..
```

`frontend/.env.local` from setup supplies the API URL for the production preview. Browser tests automatically start the API, Vite and production preview if they are not running. **Stop an already running backend before the full browser suite:** the test runner starts it with a high test-only rate limit; otherwise repeated tests can legitimately hit the demo's 20 requests/minute limit. They use synthetic local fixtures; live inference is not needed. Run with no live key so the expected unavailable/source modes remain deterministic. The Linux CI workflow installs Chromium and runs the same build/tests.

The evaluation records actual outputs at [docs/evaluation-results.json](docs/evaluation-results.json); the manual inspection and limits are in [docs/EVALUATION.md](docs/EVALUATION.md). Retrieval is lexical/BM25-style with a conservative title/alias gate and a small English/Hindi/test alias map. No embedding model, reranker, model download, or vector database is loaded. Measurements justified keeping the lightweight implementation; traced index memory is not total server RSS or a medical accuracy measure.

## Privacy and technical boundaries

Messages and previews live only in this tab's memory. The client sends at most eight recent messages from that session. There are no shared server conversation records, accounts, analytics trackers, cookies, local-storage chat history or patient database. Refresh clears the session. Revoke object URLs on replacement; New conversation clears chat and stops audio.

Uploaded files are bounded at the request body and file levels, checked by file signature/image decoding, processed transiently and closed in `finally`. Multipart parsers may temporarily spool large files; closing the upload removes that temporary file. JPEG re-encoding strips image EXIF metadata before provider transmission. Names inside the image/report are **not** automatically redacted. Avoid identifiable content in this educational demo. API responses use `Cache-Control: no-store`; service workers cache only static app assets. No private request bodies or AI provider errors are logged by application code. Render/Groq/network operators have their own policies and may process connection metadata.

The report engine accepts exact decimal values and explicit ranges like `12 - 15.5`, `< 5`, or `>= 5`, including inclusive boundary handling. It makes no unit conversions, sex/age selection, disease inference, or assumed reference ranges. A user must choose the applicable printed range. Bilingual test education is deliberately limited to supported names; a clinician should interpret personal results and context.

The API has a bounded in-memory rate limiter and exact-origin CORS. CORS is a browser policy, not authentication; shared IPs can share a limit, and a public unauthenticated demo can exhaust an account's free quota. No claim of production clinical suitability or regulatory compliance is made. Keep paid billing disabled, monitor your account quota, and use non-personal educational inputs.

## Current free-tier constraints (verified 13 December 2026 IST)

- **Render Free:** sleeps after 15 idle minutes, wakes in about a minute, has an ephemeral filesystem, and grants 750 free instance-hours per workspace/month. Other services share this allowance; bandwidth/build limits also apply. This app includes wake-up messaging and a repository-backed knowledge snapshot. See [Render Free documentation](https://render.com/docs/free).
- **Cloudflare Pages Free:** currently 500 builds/month, one concurrent build and a 20-minute build timeout. This is a static frontend; no paid Workers API is used. See [Pages limits](https://developers.cloudflare.com/pages/platform/limits/).
- **Groq Free:** the public table currently lists `openai/gpt-oss-20b` and `qwen/qwen3.8-27b` at 30 requests/minute, 1,000/day, 8,000 tokens/minute and 200,000/day. Limits apply to the organization and can vary; your [account limits](https://console.groq.com/settings/limits) and [current rate-limit docs](https://console.groq.com/docs/rate-limits) take precedence. Vision consumes the quota too. Vision availability is optional and explicitly configured; the application will not silently move to a paid model/tier. Free availability is not a medical reliability guarantee.
- **Maps URLs:** search/directions links need no API key. See [Google Maps URLs](https://developers.google.com/maps/documentation/urls/get-started). Medibot does not verify clinic services, opening times, appointments or treatment availability.
- **Speech:** uses installed/device voices. A suitable Hindi voice is not guaranteed. Some device speech engines use a network service; the app discloses this in Privacy.

## Troubleshooting

- Empty/failed backend: run from `backend/`, check package installation and the corpus file. The first missing-corpus startup needs access to MedlinePlus. The included snapshot avoids that network dependency on ordinary restarts.
- Browser says service unreachable: check Render `/health`, allow time for wake-up, then check `VITE_API_BASE_URL`, exact CORS origin, HTTPS and Render logs. Rebuild Pages after frontend environment changes.
- No Hindi conversation: configure a text model/key and give consent. Source-reading mode is English. Hindi report education and unsupported guidance work without an AI key.
- No photo analysis: check both the key and vision-model variable, model access in your free account, and consent. An invalid model/key or exhausted quota produces an explicit unavailable/error state.
- PDF extracts no rows: scanned PDFs and unusual tables are not guessed. Enter the printed rows manually, with the report open alongside them.
- PWA shows an old version: use the update prompt (refresh clears the session), or refresh the page. For development debugging, unregister the worker in browser devtools and reload. Vite development mode does not install the production worker.

There is no V2 dependency and no need to find or upload a previous codebase.
