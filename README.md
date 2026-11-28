# NagrikSaathi

**Speak. Understand. Access.**

NagrikSaathi is a voice-first guide to Maharashtra pension schemes. It helps older adults, people who prefer speaking to typing, and caregivers find a scheme, check preliminary eligibility, prepare documents, and find the official application channel.

Pension information is spread across department pages, district guidance, and government resolutions. A person may have to work out which scheme applies, reconcile different rules, and read formal instructions on a small screen. NagrikSaathi turns that search into a conversation and shows the official sources behind the answer.

| Release link | Status |
| --- | --- |
| Live demo | [NagrikSaathi on Vercel](https://nagriksaathi-eta.vercel.app) |
| Backend API | [Render API health](https://nagriksaathi-api.onrender.com/api/health) · [OpenAPI reference](https://nagriksaathi-api.onrender.com/docs) |
| GitHub | [srini526/nagrikSathi](https://github.com/srini526/nagrikSathi) |

## What you can do

- Ask about pensions by voice or text in **Marathi, Hindi, or English**, including code-mixed questions. The selected language controls the interface and spoken reply.
- Listen to the bundled welcome guide, review or correct a transcript before sending it, and play, pause, or replay the latest answer.
- Get a preliminary assessment that asks for missing facts one at a time and flags source conflicts for manual verification.
- Mark documents as ready, print or save a checklist, and open official scheme and application guidance. Detailed evidence retains its source wording.
- Navigate by keyboard, enlarge text, and use a responsive layout with visible focus, large microphone controls, announced status changes, reduced-motion support, and text alternatives.

## Screenshots

Captured in Chrome on the public Vercel deployment. The mobile captures use a 390 × 844 viewport and the voice check uses a synthetic Marathi recording.

![Hosted Marathi welcome with microphone consent, spoken help, and shortcuts](verification/m7/desktop-welcome.png)

[Mobile welcome](verification/m7/mobile-marathi-welcome.png) · [Mobile voice playback](verification/m7/mobile-marathi-voice-reply.png) · [Mobile checklist](verification/m7/mobile-marathi-checklist.png)

## Supported schemes

| Scheme | Guidance covered | Official sources |
| --- | --- | --- |
| Shravan Bal Seva Rajya Nivruttivetan Yojana | Maharashtra old-age assistance, including BPL and household-income routes | [Maharashtra SJSA scheme page](https://sjsa.maharashtra.gov.in/en/scheme/shravan-bal-rajya-nivruttivetan-yojana/) |
| Indira Gandhi National Old Age Pension Scheme (IGNOAPS) | National BPL old-age pension and Maharashtra top-up and application guidance | [Maharashtra SJSA scheme page](https://sjsa.maharashtra.gov.in/en/scheme/indira-gandhi-national-old-age-pension-scheme/) · [National Social Assistance Programme guidelines](https://rural.gov.in/sites/default/files/NSAP_Guidelines_English.pdf) |
| Sanjay Gandhi Niradhar Anudan Yojana | Maharashtra assistance by beneficiary category, with route-specific documents | [Maharashtra SJSA scheme page](https://sjsa.maharashtra.gov.in/en/scheme/sanjay-gandhi-niradhar-anudan-yojana/) |

The [scheme catalog](backend/schemes/data/schemes.json) records official sources, check dates, and qualifications, including sources from district offices and Maharashtra government resolutions. For example, the national and Maharashtra IGNOAPS guidance publish different minimum ages. Applicants aged 60–64 who meet the BPL criterion are referred for manual verification.

## How it works

```mermaid
flowchart LR
    Browser["React and Vite browser app"] -->|"Audio or confirmed text over HTTPS"| API["FastAPI on Render"]
    API -->|"Validate and normalize audio"| FFmpeg["FFmpeg and FFprobe"]
    API <-->|"STT and TTS"| Sarvam["Sarvam Saaras v4 and Bulbul v3"]
    API --> Graph["LangGraph conversation"]
    Graph <-->|"Intent and approved wording"| LLM["Cloudflare GPT-OSS"]
    Graph --> Retriever["LangChain FAISS and local keyword retrieval"]
    Retriever <-->|"Embeddings"| BGE["Cloudflare BGE-M3"]
    Retriever --> Catalog["Verified public scheme catalog"]
    Graph --> Rules["Deterministic eligibility and checklists"]
    Rules --> Catalog
    Graph -->|"Grounded reply and sources"| API
```

**Stack.** React, TypeScript, Vite, locally bundled Noto Sans fonts, and browser MediaRecorder. FastAPI and Python 3.12 with uv, LangGraph, LangChain FAISS, Cloudflare Workers AI, Sarvam, and FFmpeg. The release targets Vercel for the frontend and a Linux Docker service on Render.

**Voice.** Choose a language and play the spoken guide. Consent to Sarvam processing, start and finish a recording, then review the returned transcript. After confirmation, the browser sends the reviewed text to chat. The app displays the grounded response and requests speech for that reply. If playback needs a user gesture, select **Play reply**. The text composer remains available during voice failures.

**Rules and retrieval.** The backend validates the catalog on startup. LangGraph classifies intent, retrieves relevant records, and invokes deterministic eligibility and checklist rules. Rules and catalog evidence supply eligibility, benefits, documents, and citations. GPT-OSS helps classify requests and choose approved wording. BGE-M3 embeddings power FAISS retrieval, backed by local exact-name and keyword matching during provider failures. The index holds public scheme information and can rebuild on demand.

**Privacy and safety.** Recordings are sent to Sarvam after consent and processed in memory. Keep Aadhaar numbers, OTPs, bank details, and other private information out of recordings. Detected private identifiers and credentials in transcripts and typed messages are screened before chat provider processing. Temporary sessions retain bounded applicant facts, intent history, and the latest repeatable reply. Speech synthesis is tied to that reply, and cached audio is bounded. The API uses request limits, provider timeouts, and an explicit origin allowlist. Credentials stay in the backend environment and access logs are disabled in Docker.

See the [technical architecture](submission/TECHNICAL_ARCHITECTURE.md) for endpoint contracts and the voice sequence.

## Run locally

Install Node.js 22.12+ (or 20.19+ on Node 20), npm, uv, Python 3.12, and FFmpeg and FFprobe on the backend PATH for audio validation. From the repository root, start the backend in PowerShell.

```powershell
Set-Location backend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv sync --locked
uv run --locked --env-file .env uvicorn main:app --host 127.0.0.1 --port 8000 --no-access-log
```

In a second PowerShell terminal at the repository root:

```powershell
Set-Location frontend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd ci
npm.cmd run dev
```

Select **Find pension schemes** to try text discovery. The API health response is `{"status":"ok"}`. Use `npm` in place of `npm.cmd` on Linux, and create the two local `.env` files from their examples using your shell. [Local app](http://127.0.0.1:5173/) · [Health](http://127.0.0.1:8000/api/health) · [FastAPI reference](http://127.0.0.1:8000/docs)

### Environment

| Setting | Where and why |
| --- | --- |
| `VITE_API_URL` | Public API base URL compiled into the frontend build. Rebuild after changes. |
| `CORS_ORIGINS` | Backend's comma-separated list of approved frontend origins. The example allows loopback development and preview. |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Backend-only credentials for live Workers AI. Local scheme guidance remains available with these unset. |
| `SARVAM_API_KEY` | Backend-only credential for live recognition and synthesis. |
| `LLM_MODEL`, `EMBEDDING_MODEL` | Backend model defaults are `@cf/openai/gpt-oss-120b` and `@cf/baai/bge-m3`. |
| `SARVAM_STT_MODEL`, `SARVAM_STT_MODE`, `SARVAM_TTS_MODEL`, `SARVAM_TTS_SPEAKER` | Backend speech defaults are `saaras:v4`, `codemix`, `bulbul:v3`, and `priya`. |
| `CHAT_SESSION_TTL_SECONDS`, `CHAT_SESSION_CAPACITY`, `CHAT_HISTORY_LIMIT` | Idle timeout, session capacity, and intent-history limits default to 1,800 seconds, 128 sessions, and eight intents. |
| `PORT`, `CHAT_INDEX_DIR`, `FORWARDED_ALLOW_IPS` | Runtime port and cache settings. Configure trusted proxy peers only after confirming the platform's ingress behavior. |

See the backend example for upload limits, provider deadlines, and retrieval settings. [Backend example](backend/.env.example) · [Frontend example](frontend/.env.example)

### Docker

From the repository root, build and run the backend without provider credentials.

```powershell
docker build --platform linux/amd64 -t nagriksaathi-backend ./backend
docker run --rm -e PORT=10017 -e CORS_ORIGINS=http://127.0.0.1:4173 -p 127.0.0.1:8001:10017 nagriksaathi-backend
```

Check [Docker health](http://127.0.0.1:8001/api/health) from another terminal. The image installs the locked Python runtime dependencies, FFmpeg, and FFprobe. It starts as UID 10001, binds to `0.0.0.0:$PORT`, and defaults to port 10000.

### Deploy to Render and Vercel

1. Push the checked release to the intended GitHub repository and grant Render and Vercel access to it.
2. In Render, link a Docker web service to the release branch. Set root directory `backend`, Dockerfile `./Dockerfile`, build context `.`, and health path `/api/health`. Use one instance and the image's default command. Add provider credentials through Render runtime environment settings. The FAISS index can rebuild on ephemeral storage, so the service needs no persistent disk. Verify public HTTPS health before configuring Vercel. [Render Docker](https://render.com/docs/docker) · [Root directory and relative paths](https://render.com/docs/monorepo-support#root-relative-settings) · [Health checks](https://render.com/docs/health-checks)
3. In Vercel, import the repository into the intended project with root `frontend`, Vite preset, install `npm ci`, build `npm run build`, and output `dist`. The verified Hobby deployment built with Node.js 26.x, which the package's engine range supports. Set production `VITE_API_URL` to the verified HTTPS Render base URL. [Vercel Vite guide](https://vercel.com/docs/frameworks/frontend/vite)
4. Set Render `CORS_ORIGINS` to the exact deployed Vercel frontend origin. Leave forwarded headers untrusted until the proxy peers and header behavior are verified. Per-process request budgets and concurrency limits remain in force. Verify the browser's cross-origin HTTPS requests, recording permission, and blocked origins before the public demo. [Render ingress guidance](https://render.com/articles/how-to-proxy-analytics-through-your-own-domain)

## Verification

| Check | Recorded result |
| --- | --- |
| Backend regression and dependency lock | 121 pytest tests passed with FFmpeg, and the uv lock and locked sync passed |
| Frontend regression and build | 12 Vitest tests, TypeScript checking, clean npm install, and Vite build passed |
| Live providers on loopback | Cloudflare inference and embeddings, Sarvam recognition and synthesis, multilingual chat, and the synthetic Chrome voice journey passed |
| Accessibility and layout | Five automated views reported zero tagged WCAG 2.1 A/AA violations. Keyboard and responsive layout checks passed. |
| Linux/amd64 container | Non-root startup, FFmpeg and FFprobe, local CORS and text fallback, and session loss after restart passed. M6 also verified FAISS rebuild. |
| Render API | HTTPS health, schemes, voice status, session creation, chat, and reset passed. Approved and unapproved origin preflights behaved as configured. The session budget held under varied forwarding headers. |
| Hosted browser and live providers | Chrome captured Marathi speech using a synthetic microphone. FFmpeg, live Sarvam STT/TTS, Cloudflare-backed chat, assessment, checklist, official citation, and reset passed. The app also recovered from a missing session and offered text during a simulated voice failure. |

In the warm hosted Marathi run, STT took **2.16 s**, chat **5.24 s**, and TTS **5.53 s**. Recording through playback took **17.37 s**, including the clip and transcript review. A Render Free cold start took **37.74 s** to return healthy after idle. The next health request took **0.18 s**. [Milestone record](PLAN.md)

To repeat the regression, run `uv lock --check` and `uv run --locked python -m pytest` from `backend/`. From `frontend/`, run `npm.cmd ci`, `npm.cmd test`, `npm.cmd run typecheck`, and `npm.cmd run build`.

## Current limits and future work

Coverage is limited to three schemes in Maharashtra. Detailed official evidence may be in English. Privacy screening is heuristic. Sessions, checklist progress, and cached replies are temporary. Hosting and provider latency can affect the voice flow. Render's Free service can spin down while idle. Physical microphone, human listening, smartphone, and screen-reader checks remain pending. [Render Free service behavior](https://render.com/docs/free#spinning-down-on-idle)

Future work includes testing with older Marathi and Hindi speakers and assistive-technology users, improving pronunciation and dialect handling based on their feedback, translating more verified evidence, and establishing a maintenance process for source changes.

**Independent assistance.** NagrikSaathi provides preliminary guidance. It is independent of the government, does not submit applications, and cannot guarantee eligibility or approval. The receiving government office confirms the requirements and makes the final decision.

[Project description](submission/PROJECT_DESCRIPTION.md) · [Demo script](submission/DEMO_SCRIPT.md) · [Release and submission checklist](submission/SUBMISSION_CHECKLIST.md)
