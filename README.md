# NagrikSaathi

**Speak. Understand. Access.**

NagrikSaathi is a voice-first guide to Maharashtra pension schemes. It helps older adults, people who prefer speaking to typing, and caregivers find a scheme, check preliminary eligibility, prepare documents, and find the official application channel.

Pension information is spread across department pages, district guidance, and government resolutions. A person may have to work out which scheme applies, reconcile different rules, and read formal instructions on a small screen. NagrikSaathi turns that search into a conversation and shows the official sources behind the answer.

## Quick start

Install Docker Desktop or Docker Engine with the Docker Compose plugin. Start Docker in Linux container mode, then run this from the repository root.

```sh
docker compose up
```

Open [NagrikSaathi at localhost:3000](http://localhost:3000). The first run downloads the base images and locked dependencies. Compose waits for FastAPI health before starting Nginx. The [health endpoint](http://localhost:3000/api/health) should return `{"status":"ok"}`.

No `.env` file or API keys are needed. Select English, Marathi, or Hindi, then choose **Find pension schemes** or type a question. Local guidance includes all three verified schemes, preliminary eligibility, document checklists, official links, and bundled spoken guides. The app shows when it is using local scheme information and when recording and spoken replies are unavailable.

### Enable live AI and voice

Create an optional root `.env` using [.env.example](.env.example). Set `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` for Workers AI, and `SARVAM_API_KEY` for speech recognition and synthesis. Each provider can be enabled independently. The example documents models, timeouts, upload limits, session settings, CORS, and the separate deployment options. Keep real values in the ignored `.env` or your private shell environment. Run `docker compose up` again to apply changes.

### Stop the application

Press `Ctrl+C` in the Compose terminal to stop both services. To remove the stopped containers and project network, run `docker compose down`. Conversations and checklist progress are temporary.

Refreshing or reopening the site starts at the welcome screen with a fresh conversation. A cached page also returns to welcome. A conversation left open expires after 30 minutes without a completed chat turn by default. The browser checks elapsed time and validates the session when you return to the tab. Playback and connection checks do not renew it. On expiry, the site clears the conversation, checklist, draft, transcript and audio. Language and larger-text preferences are saved separately. The logo preserves a valid conversation for **Resume conversation**. **New conversation** clears it immediately.

## Optional public deployment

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

M7.1 local Chrome captures include the desktop language menu and the Marathi voice view at a mobile viewport. The mobile run used synthetic microphone input. [Desktop welcome](verification/m7.1/desktop-welcome.png) · [Language menu](verification/m7.1/desktop-language-menu.png) · [Mobile listening](verification/m7.1/mobile-listening.png) · [Mobile reply](verification/m7.1/mobile-voice-reply.png)

Captured in Chrome at `http://localhost:3000`. [Credential-free welcome](verification/m7-compose/offline-english-welcome.png) · [Credential-free Marathi checklist](verification/m7-compose/offline-marathi-checklist.png) · [Live Marathi transcript review](verification/m7-compose/live-marathi-transcript.png) · [Live Marathi playback](verification/m7-compose/live-marathi-reply.png)

Earlier public Vercel captures include a 390 × 844 viewport and a synthetic Marathi microphone recording.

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
    Browser["React and Vite browser app"] -->|"Same-origin /api/ in Compose"| Nginx["Nginx on localhost:3000"]
    Nginx --> API["FastAPI and Python 3.12"]
    Browser -->|"Vercel build uses HTTPS Render URL"| API
    API -->|"Validate and normalize audio"| FFmpeg["FFmpeg and FFprobe"]
    API <-->|"STT and TTS"| Sarvam["Sarvam Saaras v4 and Bulbul v3"]
    API --> Graph["LangGraph conversation"]
    Graph <-->|"Contextual intent and verified fact references"| LLM["Cloudflare GPT-OSS"]
    Graph --> Retriever["LangChain FAISS and local keyword retrieval"]
    Retriever <-->|"Embeddings"| BGE["Cloudflare BGE-M3"]
    Retriever --> Catalog["Verified public scheme catalog"]
    Graph --> Rules["Deterministic eligibility and checklists"]
    Rules --> Catalog
    Graph -->|"Grounded reply and sources"| API
```

**Stack.** React, TypeScript, Vite, locally bundled Noto Sans fonts, and browser MediaRecorder. FastAPI and Python 3.12 with uv, LangGraph, LangChain FAISS, Cloudflare Workers AI, Sarvam, and FFmpeg. Compose builds the static frontend with Node and serves it through Nginx. The backend runs in its existing non-root Linux image with one worker and an internal port of 10000.

**Voice.** Choose a reply language and optionally listen to the bundled guide. Consent to Sarvam processing, then tap the microphone to enter the focused voice conversation. Tap again to finish and review the transcript before sending. Settings offer an optional five-second review for a small allowlist of simple questions about the confirmed scheme. The focused view shows the latest reply, playback controls and links to text and scheme evidence. The logo opens the welcome screen and stops recording or playback. **Resume conversation** returns to the same session. **New conversation** clears it.

**Rules and retrieval.** LangGraph separates published criteria from personal screening, identifies multilingual scheme names, and keeps the active scheme for follow-ups. Applicant facts and the verified catalog drive deterministic assessments, checklists and citations. GPT-OSS interprets ambiguous requests from bounded context and can assemble spoken answers from approved fact references. A fuzzy or semantic scheme match needs confirmation. BGE-M3 and FAISS can rank unresolved candidates. Known schemes and ordinary local guidance use catalog lookups. The index holds public scheme information and can rebuild on demand.

**Privacy and safety.** Recordings are sent to Sarvam after consent and processed in memory. Keep Aadhaar numbers, OTPs, bank details, and other private information out of recordings. Detected private identifiers and credentials in transcripts and typed messages are screened before chat provider processing. Temporary sessions keep structured applicant facts, recent screened exchanges with user numerals masked, and the latest assessment, checklist and repeatable reply. The default history is five exchanges within 2,400 characters, controlled by `CHAT_HISTORY_LIMIT` and `CHAT_CONTEXT_CHAR_BUDGET`. Speech synthesis is tied to the latest reply, and cached audio is bounded. The API uses request limits, provider timeouts, and an explicit origin allowlist. Compose passes credentials only to the backend at runtime. Nginx streams API audio and both containers disable access logs.

See the [technical architecture](submission/TECHNICAL_ARCHITECTURE.md) for endpoint contracts and the voice sequence.

## Local development without Docker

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

The local development settings are in [backend/.env.example](backend/.env.example) and [frontend/.env.example](frontend/.env.example). `VITE_API_URL` is a public build-time setting. `CORS_ORIGINS` controls direct cross-origin API requests.

## Deploy to Render and Vercel

1. Push the checked release to the intended GitHub repository and grant Render and Vercel access to it.
2. In Render, link a Docker web service to the release branch. Set root directory `backend`, Dockerfile `./Dockerfile`, build context `.`, and health path `/api/health`. Use one instance and the image's default command. Add provider credentials through Render runtime environment settings. The FAISS index can rebuild on ephemeral storage, so the service needs no persistent disk. Verify public HTTPS health before configuring Vercel. [Render Docker](https://render.com/docs/docker) · [Root directory and relative paths](https://render.com/docs/monorepo-support#root-relative-settings) · [Health checks](https://render.com/docs/health-checks)
3. In Vercel, import the repository into the intended project with root `frontend`, Vite preset, install `npm ci`, build `npm run build`, and output `dist`. The verified Hobby deployment built with Node.js 26.x, which the package's engine range supports. Set production `VITE_API_URL` to the verified HTTPS Render base URL. [Vercel Vite guide](https://vercel.com/docs/frameworks/frontend/vite)
4. Set Render `CORS_ORIGINS` to the exact deployed Vercel frontend origin. Leave forwarded headers untrusted until the proxy peers and header behavior are verified. Per-process request budgets and concurrency limits remain in force. Verify the browser's cross-origin HTTPS requests, recording permission, and blocked origins before the public demo. [Render ingress guidance](https://render.com/articles/how-to-proxy-analytics-through-your-own-domain)

## Verification

The final M7.2 application release passed a fresh public-clone `docker compose up` without credentials, including the English, Hindi and Marathi welcome screens, local preliminary eligibility, reset and session expiry. All 146 backend and 29 frontend tests passed, along with TypeScript checking and production builds. Vercel and Render served the verified application release, and a bounded production Marathi chat and reset passed. [Application release commit](https://github.com/srini526/nagrikSathi/commit/48830012dcb85bf4287151feb1afa495f591cae3) · [Final verification record](PLAN.md#final-release-verification)

The table below describes the M7 release baseline. The M7.1 record includes the before-and-after Marathi transcripts and provider timings. [M7.1 verification record](PLAN.md#m71-conversational-intelligence-navigation-and-voice-verification)

| Check | Recorded result |
| --- | --- |
| Backend regression and dependency lock | 123 pytest tests passed with FFmpeg, including missing and placeholder credentials. uv lock and locked sync checks passed. |
| Frontend regression and build | 18 Vitest tests passed, including same-origin startup and the disabled-speech state. Clean `npm ci`, TypeScript, and the Vercel-target Vite build passed. |
| Clean Docker Compose | Plain `docker compose up` built both services without `.env`, provider credentials, or a host index. Chrome verified same-origin API calls, local scheme guidance and guides in all three languages, preliminary eligibility, checklist and official links. Restart and shutdown passed. [Container status](verification/m7-compose/container-status.txt) |
| Live providers in Docker Compose | Chrome granted microphone access on localhost with a synthetic Marathi clip. Live Sarvam transcription, transcript review, Cloudflare-grounded chat, FAISS rebuild, and live Sarvam playback passed. |
| Credential exposure | The current provider values were absent from Git-visible files, reachable Git objects, compiled frontend assets, Docker image metadata and history, and the Compose service logs. |
| Accessibility and layout | Five automated views reported zero tagged WCAG 2.1 A/AA violations. Keyboard and responsive layout checks passed. |
| Linux/amd64 container | Non-root startup, FFmpeg and FFprobe, local CORS and text fallback, and session loss after restart passed. M6 also verified FAISS rebuild. |
| Render API | HTTPS health, schemes, voice status, session creation, chat, and reset passed. Approved and unapproved origin preflights behaved as configured. The session budget held under varied forwarding headers. |
| Hosted browser and live providers | Chrome captured Marathi speech using a synthetic microphone. FFmpeg, live Sarvam STT/TTS, Cloudflare-backed chat, assessment, checklist, official citation, and reset passed. The app also recovered from a missing session and offered text during a simulated voice failure. |

In the warm hosted Marathi run, STT took **2.16 s**, chat **5.24 s**, and TTS **5.53 s**. Recording through playback took **17.37 s**, including the clip and transcript review. A Render Free cold start took **37.74 s** to return healthy after idle. The next health request took **0.18 s**. [Milestone record](PLAN.md)

To repeat the regression, run `uv lock --check` and `uv run --locked python -m pytest` from `backend/`. From `frontend/`, run `npm.cmd ci`, `npm.cmd test`, `npm.cmd run typecheck`, and `npm.cmd run build`.

## Current limits and future work

Coverage is limited to three schemes in Maharashtra. Detailed official evidence may be in English. Privacy screening is heuristic. Sessions, checklist progress, and cached replies are temporary. Hosting and provider latency can affect the voice flow. Render's Free service can spin down while idle. Physical microphone, human listening, smartphone, and screen-reader checks remain pending. The backend suite reports a deprecation warning from the existing `langchain-community` FAISS integration. [Render Free service behavior](https://render.com/docs/free#spinning-down-on-idle)

Future work includes testing with older Marathi and Hindi speakers and assistive-technology users, improving pronunciation and dialect handling based on their feedback, translating more verified evidence, and establishing a maintenance process for source changes.

**Independent assistance.** NagrikSaathi provides preliminary guidance. It is independent of the government, does not submit applications, and cannot guarantee eligibility or approval. The receiving government office confirms the requirements and makes the final decision.

[Project description](submission/PROJECT_DESCRIPTION.md) · [Demo script](submission/DEMO_SCRIPT.md) · [Release and submission checklist](submission/SUBMISSION_CHECKLIST.md)
