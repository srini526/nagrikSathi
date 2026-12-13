# NagrikSaathi milestone plan

M0 through M6 passed their technical acceptance checks. The hackathon FAQ makes a credential-free `docker compose up` and a public repository mandatory. Public deployment is optional. The public or unlisted YouTube demo must be at most three minutes, and an investment-style idea deck is mandatory. M7 covers Compose and repository release preparation. Physical microphone, human listening, physical mobile and manual screen-reader verification remain pending.

| Milestone | Scope | Depends on | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| M0 | Project initialization | Local Git, Node.js, npm, uv and Python 3.12 | Git, project guidance, environment examples and run instructions exist. Backend health returns HTTP 200. The frontend reflects its live connection. Pytest, type checking and production build pass. | PASS |
| M1 | Scheme knowledge base, eligibility and checklists | M0 and official Maharashtra and central government sources | Three source-cited records validate at startup. Four scheme, eligibility and checklist endpoints work. Deterministic assessments handle missing facts, boundaries and source conflicts. Backend tests pass and M0 health remains available. | PASS |
| M2 | Scheme retrieval and text conversation | M1 and Cloudflare Workers AI access for live inference | LangGraph remembers applicant context, retrieves verified sources and reuses M1 services. Marathi, Hindi, English and mixed-language chat return speech-ready responses and degrade gracefully. | PASS locally and live |
| M3 | Browser voice pipeline | M2 and Sarvam Saaras and Bulbul access | Users can record speech, review or edit the transcript, submit it through the conversation API, and hear the reply. Marathi, Hindi, English and code-mixed speech work with a text fallback. | PASS locally and with live providers. Consented physical-mic and listening check pending. |
| M4 | Accessible, multilingual voice-first redesign | M3 | Deliver the responsive production interface, consented voice and text journeys, structured scheme and checklist views, and local and live-provider browser verification with inspected screenshots. | PASS |
| M5 | End-to-end integration and voice reliability | M4 | Multilingual journeys work with deterministic eligibility, isolated sessions, recoverable speech and accessible alternatives. | PASS for automated and synthetic browser acceptance. Manual checks pending. |
| M6 | Release readiness and regression verification | M5 | Tests, production browser journeys, accessibility, privacy checks and the Linux container pass. Record remaining manual and hosted checks. | PASS for local release verification. Ready for M7 review. |
| M7 | Hackathon Docker Compose compliance and release preparation | M6, Docker Engine and Compose. Provider keys are needed for the separate live check. | Plain `docker compose up` works from a clean copy without credentials. Verify local and live journeys, lifecycle, regression, repository hygiene and evaluator documentation. | PASS |
| M7.1 | Conversational intelligence, navigation and focused voice | M7 | Fix the reported Marathi conversation, preserve verified screening, and verify the updated multilingual text and voice experience in local, live-provider and credential-free Compose runs. | PASS for automated, live-provider and synthetic Chrome acceptance. Physical and manual accessibility checks remain open. |
| M7.2 | Conversation expiry and browser restoration privacy | M7.1 | Start from welcome on reload or reopen. Enforce inactivity expiry across browser suspension, stale replies, and server restart. Preserve preferences and valid logo navigation. | PASS locally and in production. Public release verified. |
| M8 | Hackathon submission | M7 and explicit approval | Prepare the investment-style idea deck and public or unlisted demo of at most three minutes, then submit through the hackathon portal with authorization. | Awaiting approval |

## M0 verification

- Verified on Windows with PowerShell 7.6.9, Git 2.47.0.windows.1, Node.js 22.19.0, npm 11.6.2, uv 0.13.1 and Python 3.12.15.
- `uv run --locked python -m pytest` passed with 1 test. `npm.cmd run typecheck` and `npm.cmd run build` passed.
- The local FastAPI server returned HTTP 200 and `{"status":"ok"}`. CORS allowed the configured frontend origin and omitted the allow-origin header for an unlisted origin.
- Chrome displayed **Backend connected.** after a successful live cross-origin request and **Backend unavailable.** when the health request was blocked in the browser.
- Git ignored the local environment files and sample private-key paths. Both environment examples and dependency lockfiles are visible to Git.

## M1 verification

- Verified the three Maharashtra SJSA scheme pages, the national NSAP guidance, relevant district guidance and Maharashtra orders dated 2019, 2021, 2023, 2025 and 2026 on 27 November 2026. The Ahilyanagar index labels one linked order as 2022, while the signed PDF is dated 5 July 2023. The catalog cites the signed date.
- The backend validates three JSON scheme records, including references, at startup. The eligibility engine uses deterministic rules and evidence. Checklists use the scheme, BPL route, beneficiary category and available district guidance.
- The catalog records the two published IGNOAPS age thresholds, the exact ₹21,000 Shravan Bal income discrepancy and the category-specific 2025 disability rate. It also records the 2026 disability delivery and UDID changes. The state portal redirected to MahaDBT. Public self-submission and direct NSAP portal access remain unverified.
- `uv run --locked python -m pytest` passed with 61 tests. Live HTTP checks passed for the four M1 endpoints, M0 health, OpenAPI and POST CORS preflight.
- M0 frontend type checking and production build passed. Chrome showed the existing landing page connected after a live HTTP 200 from the M1 backend.

## M2 verification

- Added conversation creation, chat and deletion. The LangGraph validates input, classifies intent and extracts applicant facts, retrieves scheme records, invokes M1 eligibility and checklist services when applicable, assembles speech and details from verified records, and validates the final response. Reset clears memory. Switching applicants clears the previous applicant’s facts.
- Verified LangChain FAISS ranking and disk reuse with mocked BGE-M3 responses. The cache fingerprint includes the validated knowledge base, document format and embedding model. Local exact-name and keyword matching covers provider or index failures. Model responses are limited to classification and approved wording choices.
- Ran three journeys against a local Uvicorn server. A six-turn Marathi conversation reached `potentially_eligible` and generated an IGNOAPS checklist. A three-turn Hinglish conversation selected IGNOAPS and received application guidance and a checklist in Hindi. A six-turn English conversation returned `requires_manual_verification` at age 62, accepted a correction to 68 and returned `potentially_eligible` after one follow-up. All used `degraded` mode. Health, scheme listing, OpenAPI and DELETE CORS preflight passed over HTTP.
- `uv run --locked --offline python -m pytest` passed on Windows with 83 tests, including all 61 pre-existing tests and 22 M2 tests. Frontend `npm.cmd run typecheck` and `npm.cmd run build` passed. `uv lock --check --offline` passed.
- Cloudflare smoke test on 27 November 2026 reported `BLOCKED`. The backend process and local environment file supplied no Cloudflare account ID or API token. No live embedding or text inference request was sent. The provider contracts and retry behavior were exercised with mocked HTTP responses.
- On 28 November 2026 the existing Cloudflare smoke test passed with credentials loaded from the ignored backend environment file. `@cf/openai/gpt-oss-120b` returned a validated Marathi scheme-discovery classification and `@cf/baai/bge-m3` returned two 1,024-dimensional embeddings.
- Live Uvicorn HTTP journeys completed in Marathi (6 turns), Hindi/Hinglish (3) and English (7). All 16 turns returned `ok` with live embedding retrieval. GPT-OSS was called on turns that needed wording selection. The 12-document FAISS index was persisted and restored. Marathi eligibility and checklist matched M1, Hindi covered application steps and a checklist, and English reproduced the age-62 source conflict and matched M1 after correcting age to 68. The English benefit matched the catalog and returned citations matched its official source records. Chat latency including the first index build ranged from 0.17 to 4.62 seconds.
- Sessions are temporary and process-local. Free-form conversation and personal-data detection are heuristic. The installed `langchain-community` release emits a deprecation notice, and the locked FAISS integration passed on Windows.

## M3 verification

- Added voice status, transcription and synthesis endpoints. FFmpeg validates and normalizes audio in memory. The default limit is 25 seconds and 2 MiB per upload. Sarvam calls use timeouts, bounded retries, rate and concurrency limits. Synthesis requires the latest reply reference for the same conversation and uses its validated speech field. The browser asks for consent, releases microphone tracks, and waits for a reviewed transcript before calling the existing chat endpoint.
- Live HTTP tests on 28 November 2026 used `saaras:v4` in `codemix` with automatic language detection and `bulbul:v3` with `priya` in Marathi, Hindi and Indian English. All five non-sensitive test inputs were synthesized fixtures. Both speech endpoints succeeded and all five chat turns returned `ok`. Sarvam detected `mr-IN` for Marathi and Marathi-English, `hi-IN` for Hindi and Hinglish, and `en-IN` for English.
- Marathi captured age 68. Marathi-English preserved the English phrase and annual income ₹20,000. The Hindi and Hinglish journeys correctly asked which scheme the citizen wanted to apply for. English returned the verified Indira Gandhi benefit. Re-transcribing the generated Marathi, Hindi and English replies recovered scheme names and the English ₹1,500 monthly amount. This was an automated intelligibility check.

| Live API input | STT | Chat | TTS | Total |
| --- | ---: | ---: | ---: | ---: |
| Marathi | 0.81 s | 0.89 s | 4.09 s | 5.80 s |
| Hindi | 0.41 s | 0.16 s | 3.50 s | 4.07 s |
| Hinglish | 0.35 s | 0.22 s | 3.57 s | 4.14 s |
| Marathi-English | 0.35 s | 0.23 s | 3.92 s | 4.50 s |
| English | 0.45 s | 1.69 s | 3.62 s | 5.76 s |

- The API totals measure upload through receipt of the spoken WAV and exclude recording and user review. A production Chrome run captured a synthetic Hinglish microphone sample as WebM/Opus. The app checked consent, released the track, displayed the editable transcript and sent it only after confirmation. It played the Hindi reply, stopped playback, and replayed from the same audio object after one synthesis request. The browser recorded 1.13 s STT, 0.42 s chat and 3.91 s TTS, with 9.39 s from recording start to playback.
- A manual check still requires someone to grant physical microphone access, record a non-sensitive phrase and listen to the spoken reply. Chrome used a synthetic microphone and automatically granted the browser permission prompt. No actual user recording was collected.
- On Windows, `uv run --locked --offline python -m pytest` passed all 108 tests, including the original 83 and 25 voice cases. Five Vitest lifecycle tests passed, along with TypeScript checking and the production build. FFmpeg decoded WAV, WebM/Opus, Ogg/Opus and fragmented MP4/AAC across the automated tests and browser run.
- `uv lock --check --offline` and a clean `npm ci` passed. Git ignored both local environment files and exposed the examples. The configured backend credentials were absent from the production JavaScript bundle.

## M4 verification

- Replaced the prototype layout with a forest-green, voice-first interface. The app uses Lucide icons, locally bundled Noto Sans fonts and native controls. English, Marathi and Hindi cover navigation, instructions, status messages, errors, microphone consent and accessibility labels. The language selection controls the reply even when input mixes languages. Bundled spoken instructions are available in all three languages.
- Scheme cards use the existing conversation and scheme APIs. They show source dates, verified benefits, eligibility labels, missing information and application steps. Detailed evidence retains the catalog’s English wording with a language notice in Marathi and Hindi. The checklist distinguishes required and suggested documents, tracks readiness in conversation memory, and provides browser printing and official links.
- On 28 November 2026, production Chrome captured a synthetic Hinglish phrase as WebM/Opus. It stopped the guide before recording, released the microphone track before review, and waited for confirmation of the corrected transcript before sending chat. Live Sarvam STT took 1.47 s, provider-backed Cloudflare chat took 1.73 s, and live Sarvam TTS took 3.66 s. Recording start through decoded Hindi playback took 12.07 s. The stop control paused audio, and replay reused the cached WAV after one synthesis request.
- Continued in English to an IGNOAPS preliminary assessment. The app showed missing information and then **May be eligible** after the relevant answers. A personalized checklist advanced from 0 to 1 of 5 required items, retained that progress after collapsing and reopening, produced a checklist-only Chrome print PDF, and opened a government source in a new tab. The reset sent a successful DELETE and cleared visible conversation and checklist state. The discovery suggestion fetched real scheme cards, and expanding a card showed verified benefits and application steps.
- Chrome denied microphone access in a separate browser context and still completed the text fallback. In a separate backend with both providers disabled, Marathi discovery returned real local guidance, marked the reply as degraded and indicated that voice recording was unavailable.
- Checked desktop at 1440 × 900, tablet at 768 × 1024, and mobile at 390 × 844 and 320 × 740. Checked Devanagari rendering, keyboard focus, settings and Escape, larger text, reduced motion, transcript review focus and 48 CSS pixel primary targets. Axe reported zero tagged WCAG 2.1 A/AA violations on the desktop and mobile welcome screens, the mobile voice reply, and the desktop eligibility and checklist flow.
- All 108 backend tests passed. A clean `npm ci`, all 10 Vitest tests, TypeScript checking, the production build and the offline uv lock check passed. Vitest ran the 5 existing lifecycle tests and 5 new UI tests. Git ignored the local environment files, and configured provider credentials were absent from the production HTML and JavaScript.
- Captured and visually inspected the production screenshots. [Desktop welcome](verification/m4/desktop-welcome.png) · [Desktop eligibility](verification/m4/desktop-eligibility.png) · [Mobile welcome](verification/m4/mobile-welcome.png) · [Mobile voice reply](verification/m4/mobile-voice-reply.png) · [Mobile checklist](verification/m4/mobile-checklist.png)
- Physical microphone recording and human listening are pending. The automated browser used a generated speech fixture and detected decoded playback. Screen reader behavior was not manually verified. No deployment was performed.

## M5 and M6 release verification

Verification on 28 November 2026 used a locally served production Vite build in Chrome, the FastAPI backend, short synthetic microphone inputs, and a separate backend with mocked speech for failure and isolation cases.

### Findings and fixes

| Severity | Finding and fix |
| --- | --- |
| High | Chat and session creation lacked rate and concurrency limits. Added per-client and process-wide budgets, a 16 KiB cap and an upload deadline for JSON request bodies. |
| High | A negated Maharashtra residence or an uncertain BPL answer could retain or record a positive fact. Clear the affected facts and ask the applicant to clarify before reassessing. |
| Medium | Session deletion waited behind an active turn. Delete the session immediately and discard work against it once it finishes. |
| Medium | A delayed audio control could interrupt a new request. Bind cancellation to the active synthesis and ignore results after reset. |
| Medium | A failed startup voice probe left microphone controls unavailable until reload. Added a retry and localized recording, text and suggested-action guidance after two transcription failures. Browser request deadlines cover reading response bodies. |
| Medium | Cloudflare retried rate-limited or timed-out requests. Stop those retries and skip query embeddings when a scheme and topic already identify one catalog entry. |
| Medium | Linux packaging and FFmpeg were absent. Added a pinned Python and uv Docker build with locked runtime dependencies, a non-root user, FFmpeg and FFprobe, and explicit source copies that exclude local bytecode and credentials. |
| Low | Starlette was used through FastAPI's dependency tree. Declared the existing runtime dependency directly. Recognize common Marathi forms of monthly income. |

### Regression and privacy

- Windows backend passed 121 pytest tests with FFmpeg and zero skips. The offline uv lock check resolved 68 packages. The LangChain community dependency reports a deprecation warning during FAISS import.
- A clean `npm ci`, all 12 Vitest tests, TypeScript checking and the Vite production build passed.
- The tests verified the three schemes' eligibility boundaries, source conflicts, benefit coordination, unknown schemes and out-of-state guidance. They checked sensitive transcript and message rejection, sanitized error responses, conversation expiry, request budgets, audio validation and synthesis authorization. Provider simulations covered authentication errors, 429, timeouts, invalid responses and service failures.
- Git ignores real environment files and local verification artifacts. A value comparison against the three configured secrets found none in Git-visible files or production JavaScript, HTML and CSS. Application recordings and replay data stay temporary. Sarvam receives audio after consent for recognition. Disable access logging so the DELETE path does not emit conversation identifiers.
- The application accepts unauthenticated requests. The limits are process-local. Confirm trusted ingress client addresses on Render before launch so users behind the proxy receive distinct per-client budgets.

### Production browser journeys

| Journey | Observed result |
| --- | --- |
| Marathi senior citizen | The bundled Marathi welcome played. Sarvam identified Marathi and returned the pension phrase with a code-mixed word. Reviewed and confirmed the transcript, answered the age, BPL, residency and existing-benefit questions, then received a preliminary IGNOAPS result. Verified the checklist controls, print PDF and official SJSA link on a follow-up run that reused the same answers through text to avoid repeating paid speech calls. |
| Hindi/Hinglish | Captured a code-mixed question, confirmed the reviewed transcript, played a Hindi reply, completed the IGNOAPS prompts and requested official application steps. |
| IGNOAPS source conflict | Age 62 with BPL returned manual verification and displayed the conflict in the UI. Correcting to 68 prompted the existing-benefit question, then returned a preliminary match. Both results matched the M1 endpoint. |
| Marathi-English numbers | Live recognition returned age 68 and ₹2,000. The reviewed input retained both numbers. The assistant requested the income period and assessed the applicant only after annual income was confirmed. |
| Conversation isolation | Two tabs retained separate applicant facts, scheme cards, checklist progress and audio. Reset deleted one conversation while a reply was pending. Its late reply did not populate the new conversation, and the other tab retained its state. |

### Browser performance

These are individual loopback browser observations with live providers. The total starts at recording and includes the recorded clip and transcript review. The first Marathi turn used discovery and the Hindi turn used the selected scheme's deterministic follow-up.

| Voice turn | STT | Chat | TTS | Confirm to visible reply | Confirm to playback | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Marathi | 1.79 s | 1.56 s | 4.67 s | 1.63 s | 6.31 s | 12.44 s |
| Hinglish with Hindi reply | 1.09 s | 0.01 s | 2.79 s | 0.11 s | 2.91 s | 9.07 s |

Text appeared before audio in both runs. Stop and replay reused the downloaded WAV after one synthesis request per reply. Browser recovery checks also covered denied permission, cancel and reset, track cleanup, two transcription network failures, chat interruption during transcript review, and simulated autoplay restriction. The next action recovered without a reload.

### Accessibility and layout

- Axe found zero WCAG 2.1 A/AA tagged violations across five inspected states. These included the Marathi welcome and transcript review at 320 CSS pixels, the Hindi audio reply at 390 pixels, desktop eligibility and checklist, and the failure recovery view.
- Chrome checked mobile, tablet and desktop widths down to 320 CSS pixels, including touch emulation with larger Marathi text. Keyboard-only navigation activated the skip link and reached the spoken welcome control with visible focus. Reduced motion, 48 CSS pixel microphone targets, textual eligibility labels and checklist-only printing passed. The inspected desktop and narrow Marathi screenshots showed readable Devanagari with no horizontal overflow, clipping or overlap in the audited views.

### Linux image and deployment preparation

- Built the locked Linux/amd64 image and started it credential-free as UID 10001. Python 3.12.15, FAISS 1.16.0, and FFmpeg and FFprobe 5.1.9 loaded. The health endpoint was ready on the overridden port 10017. CORS allowed the configured origin and withheld headers for an unlisted one. Idle startup used about 77 MiB in local Docker.
- Linux normalized a generated WAV, served all three schemes with Cloudflare disabled, rebuilt and restored a 12-document FAISS index using mocked embeddings, and returned 404 for the old session after a container restart. The cache started empty. The final image excluded local bytecode, environment files and key files. Logs contained no submitted sample text or conversation identifier.
- Built the frontend with an HTTPS example `VITE_API_URL` and verified the URL and three local guide assets in the output. [README.md](README.md) records Vercel and Render settings. Hosted ingress, public TLS, service memory under real traffic and public smoke tests belong to M7.

### Files changed

- Created `backend/Dockerfile`, `backend/.dockerignore`, `backend/request_limits.py` and `backend/tests/test_request_limits.py`.
- Updated `backend/main.py`, `backend/chat/interpret.py`, `backend/chat/providers.py`, `backend/chat/retrieval.py`, `backend/chat/sessions.py`, `backend/tests/test_chat_api.py`, `backend/tests/test_chat_provider.py`, `backend/pyproject.toml`, `backend/uv.lock` and `backend/.env.example`.
- Updated `frontend/src/use-conversation.ts`, `frontend/src/voice-panel.tsx`, `frontend/src/main.tsx`, `frontend/src/language.ts`, `frontend/src/interface.test.tsx` and `frontend/.env.example`.
- Updated `.gitignore`, `AGENTS.md`, `PLAN.md` and `README.md`. The local browser harness, synthetic inputs, screenshots and print export are under the ignored `.release-check/` directory.

### Remaining checks

- Consented physical microphone recording, human listening and manual screen-reader verification are pending. Test a real mobile browser as part of the device check.
- Confirm Render's trusted ingress client addresses and verify deployed HTTPS microphone access after M7 approval. No source deployment, remote configuration or hosting changes were performed in M5 or M6.

## Earlier hosted release and submission materials

- Confirmed the intended GitHub repository and Render workspace with the project owner. The public GitHub repository was empty before release. The Render workspace and Vercel team had no matching project services. [GitHub repository](https://github.com/srini526/nagrikSathi)
- Reran the Windows backend suite with FFmpeg. All 121 tests passed with one LangChain community deprecation warning. Offline uv lock validation resolved 68 packages and the locked sync passed.
- A clean npm install from the existing cache, all 12 Vitest tests, TypeScript checking and the production Vite build passed. The bundle contains all three spoken guides and 11 bundled font files.
- Compared all release candidate files and generated HTML, JavaScript and CSS against the three configured provider values. No matches were found. Git excluded real environment files, private-key samples, dependency and cache directories, temporary audio, generated FAISS data, and local browser logs and exports.
- The README and four submission guides cover the implemented scope, preliminary eligibility, demo and deployment steps. M4 screenshots record the local build, and M7 screenshots record the public deployment. [Submission checklist](submission/SUBMISSION_CHECKLIST.md)
- Published release commit `5c961954216f84726b2a57b0b188cfc140908694` to `main`. Confirmed the remote ref and tracked Dockerfile, Docker ignore file, environment examples and both dependency locks. Credential-pattern and generated-file exclusion checks passed.
- Parsed both flowcharts and the sequence diagram with Mermaid, and validated the local documentation links.
- Rebuilt the local Linux/amd64 image. Non-root UID 10001, FFmpeg, FFprobe, FAISS, JSON and audio CORS preflights, three-scheme fallback, and session invalidation after container restart passed. Container application logs omitted the synthetic request and conversation ID.

### Hosted deployment and API

- Render's Free service `nagriksaathi-api` is live in Singapore. The service uses root `backend`, context `.`, Dockerfile `./Dockerfile`, one instance and one worker, and HTTP health at `/api/health`. The locked image starts on `0.0.0.0:10000` and installs FFmpeg. Provider credentials are configured in Render. [Public API health](https://nagriksaathi-api.onrender.com/api/health) · [Render service](https://dashboard.render.com/web/srv-dc57fac9v7es739fur6g)
- The signed-in Vercel dashboard import resolved the connector's project-creation denial. The Hobby production deployment uses root `frontend`, Vite, Node.js 26.x, `npm ci`, `npm run build`, and `dist`. The public build embeds the Render HTTPS URL. The hosted HTML, JavaScript, CSS, 11 font files, and three spoken guides loaded successfully. Comparisons against the three configured provider values found no matches in hosted or local release HTML, JavaScript, and CSS. [Public frontend](https://nagriksaathi-eta.vercel.app) · [Vercel deployment](https://vercel.com/srinivas-kanagare-js-projects/nagriksaathi/4dtr6tbNr1azeGUUCMRAXWWRCEbd)
- Health, scheme listing, and voice status returned HTTP 200. Session creation returned 201, chat returned 200, and reset returned 204. A deleted session returned 404. Before provider setup, a six-turn Marathi API journey completed the same assessment and checklist in degraded text mode.
- A controlled redeploy took 48.77 s and invalidated the existing test session with HTTP 404. A fresh session returned the grounded IGNOAPS checklist in 5.222 s with status `ok`. The explicit documents request exercised Cloudflare GPT-OSS wording after the new instance initialized FAISS with BGE-M3. [Render redeploy](https://dashboard.render.com/web/srv-dc57fac9v7es739fur6g/deploys/dep-dc5a6hd6e07s73a17gng)
- JSON chat, raw audio upload, and synthesis preflights returned 200 for the exact Vercel origin. An unapproved origin received 400 with no allow-origin header. With `FORWARDED_ALLOW_IPS` empty, a nine-request run with varied forwarded headers still reached the session budget and received 429 with `Retry-After`. Existing automated tests exercise the process-wide ceilings. Reviewed application logs showed no conversation paths or startup errors.

### Hosted Chrome journey and performance

- In Chrome at 390 × 844, selected Marathi and started the bundled welcome guide. Recording required consent and granted browser permission under a synthetic microphone fixture. FFmpeg normalized Chrome's WebM recording for Sarvam, which identified Marathi. Edited and confirmed the transcript before chat. Cloudflare-backed retrieval returned a grounded result and Sarvam synthesis returned a WAV that began playing.
- Continued with text through preliminary IGNOAPS eligibility, marked one checklist item ready, and opened the official Maharashtra scheme page. Forced the active hosted conversation to become missing by deleting that test session. The browser received 404, created a new session, retried successfully, and reset with HTTP 204. A simulated transcription outage left the text composer available. The run had no uncaught browser exceptions or mixed-content messages.
- The Marathi welcome and checklist returned zero tagged WCAG 2.1 A/AA violations in this hosted run. Visually inspected the desktop-width welcome, mobile welcome, live voice playback, and checklist screenshots. [Public screenshots](README.md#screenshots)

| Hosted measurement | Result |
| --- | ---: |
| Warm Marathi STT | 2.164 s |
| Warm Cloudflare-backed chat | 5.242 s |
| Warm Marathi TTS | 5.526 s |
| Transcript confirmation to visible reply | 5.440 s |
| Transcript confirmation to playback | 10.968 s |
| Recording start to audible playback event | 17.371 s |
| Warm HTTPS health | 0.544 s |
| Warm credential-free fallback chat during initial deployment | 0.345 s |
| First successful HTTPS health request during initial rollout | 17.850 s |
| First healthy response after Render Free idle spin-down | 37.735 s |
| Immediate warm health response following the cold start | 0.175 s |

The recording total includes the clip and transcript review. The initial rollout measurement includes deployment startup. An earlier idle observation returned in 0.457 s with its test session still active, so it counted as an awake-service observation. After a longer gap, Render logs showed a new Uvicorn startup during the 37.735 s cold-start request.

### Remaining manual checks

- Complete physical microphone, human listening, smartphone and manual screen-reader checks. The hosted run used synthetic audio and an emulated viewport.
- Demo video recording and portal submission await separate authorization.

## Frontend cold-start resilience

- The frontend requests `/api/health` on load and retries failed checks with backoff from one to eight seconds within a 90-second window. It waits for a successful response with `status: "ok"` before checking voice capabilities or enabling server submissions.
- The welcome screen, language selector, bundled spoken instructions, and draft entry remain available while connecting. After a timeout, the localized retry button starts a new check. Reconnecting to the network or returning to the tab also retries without opening a duplicate check.
- The frontend suite passed 17 tests, including five startup regressions. TypeScript and the Vite production build passed. All 121 backend tests passed.
- Local Chrome verification exercised the built frontend at 320 CSS pixels with simulated API responses. Warm connection, a 40-second delayed health response, Hindi guide playback during startup, gated text submission, timeout, and manual recovery passed. The frontend update awaits deployment.

## M7 Docker Compose and release verification

- Compose v5.5.1 and Docker Engine 29.8.0 built both Linux containers on Windows. The isolated evaluator copy contained only Git-visible files and had no `.env`, provider variables, `node_modules`, Python virtual environment, or prebuilt FAISS index. Plain `docker compose up` made the backend healthy before Nginx served the frontend on `http://localhost:3000`. The backend ran as UID 10001 with FFmpeg and FFprobe. [Container status](verification/m7-compose/container-status.txt)
- Chrome used only same-origin `/api/` requests. English, Hindi, and Marathi scheme discovery returned three verified schemes using local guidance. All three bundled spoken guides began playing. A Marathi conversation reached `potentially_eligible` for IGNOAPS and generated a checklist. The UI marked a document ready and displayed official source links. Recording and spoken replies were shown as unavailable, and the browser sent no voice requests. [Welcome](verification/m7-compose/offline-english-welcome.png) · [Checklist](verification/m7-compose/offline-marathi-checklist.png)
- Restarted both isolated containers. The same-origin health route recovered and a previous session returned HTTP 404. The session ID was absent from service logs. `docker compose down` removed the test services and project network.
- A separate live project used the existing private backend environment file directly. Chrome granted microphone permission on localhost with a synthetic Marathi audio fixture. Sarvam returned a transcript, the browser waited for confirmation, and the confirmed question returned a grounded IGNOAPS checklist with official citations and API status `ok`. FAISS rebuilt from an empty image. Sarvam returned a WAV and Chrome emitted a playback event. [Transcript review](verification/m7-compose/live-marathi-transcript.png) · [Playback](verification/m7-compose/live-marathi-reply.png)
- After removing the live containers, a second clean copy started with plain `docker compose up` using the pinned frontend base image digests. The credential-free Chrome journey passed again with both provider credentials disabled and an empty FAISS cache. The final test project shut down cleanly.
- 123 pytest and 18 Vitest tests passed. uv lock and locked sync checks, clean `npm ci`, TypeScript checking, and the separate Vercel-target Vite production build passed. The existing LangChain FAISS integration emitted one deprecation warning. New regressions covered missing and example credentials, local retrieval without FAISS or provider calls, unavailable STT/TTS, and the same-origin UI path.
- Compared the three existing provider values with Git-visible files, reachable Git objects, both production frontend builds, Docker image configuration and history, and isolated service logs. No configured value matched. Common credential patterns and private filenames were also checked in source and history. The frontend container received none of the three provider environment variables.
- The intended GitHub `origin` is public. The existing Vercel page and Render health returned HTTP 200. Render returned the exact approved Vercel CORS origin. The local release changes await publication. [GitHub](https://github.com/srini526/nagrikSathi) · [Vercel](https://nagriksaathi-eta.vercel.app) · [Render health](https://nagriksaathi-api.onrender.com/api/health)
- The physical microphone, human listening, smartphone, and manual screen-reader checks remain open. The investment-style deck, demo video, and portal submission are outside M7.

## M7.1 conversational intelligence, navigation and voice verification

### Confirmed causes

- The local router treated “eligibility criteria” as a personal assessment. The reported Marathi forms of Shravan Bal missed exact alias matching. The graph displayed retrieved records without resolving one and generic discovery could clear a current scheme. The semantic prompt saw masked text and recent intent labels. The response generator selected between two versions of one template.
- The browser initialized its language from the browser locale and sent the chosen language on each chat request. The baseline reproduced the repeated scheme prompt with Marathi selected. That run returned Marathi, so it did not reproduce the earlier first-turn English answer. The local graph gave the request language precedence over an explicit spoken switch. An explicit switch now updates the browser language, subsequent replies and the speech synthesis locale.

### Conversation and UI changes

- Kept one LangGraph workflow and the existing deterministic eligibility and checklist services. Stored the active applicant's validated facts, beneficiary category and district, current scheme and goal, pending question and ambiguities, recently offered candidates, and latest assessment, checklist and repeatable response. History defaults to five screened exchanges within 2,400 characters. User numbers are masked in exchange history and household income is marked as confirmed in model context. Applicant changes clear prior applicant context and browser checklist ticks. Existing expiry, deletion, rate limits, and privacy screening apply.
- Exact normalized names cover common Marathi, Hindi, English and transliterated spellings. Conservative fuzzy and semantic hints require confirmation. Candidate assessment uses the verified rules, and a second unresolved scheme attempt can fall back to applicant questions. Personal questions retain the active scheme. Published criteria, benefits, documents, application guidance and comparisons have distinct routes.
- Simple commands and pending answers use deterministic processing. Complex interpretation can use one GPT-OSS request with bounded context and validated fields. A separate composition request may order approved fact references. Required references, order, uniqueness and provenance are checked in code. Invalid output falls back to localized verified text. Known schemes and ordinary discovery avoid embedding requests.
- The keyboard-operable brand opens the welcome screen. Resume restores the same voice or text conversation. Navigation releases microphone tracks, cancels transcript review and stops audio. Submitted chat can finish in the background. The language menu supports keyboard and touch and keeps the existing processing lock. Focused voice mode shares the session with text and shows microphone level, turn status, the latest reply, replay and links to the detailed view. Manual review remains the default. Optional five-second submission is limited to server-approved low-risk questions about a confirmed scheme and can be stopped by editing or cancelling. Spoken reset requests require confirmation.

### Regression and browser acceptance

- 143 pytest tests passed, including the previous 123 checks and 20 new regressions. All 21 Vitest tests passed, including the previous 18 checks. The uv lock check, clean npm install, TypeScript check, local Vite build and Vercel-target production build passed. The existing LangChain FAISS integration emitted one deprecation warning.
- In desktop Chrome, the language menu passed Space and Enter activation, arrow and Home navigation, Escape, and outside dismissal. The logo returned to welcome by keyboard, and Resume restored the same thread. In mobile-emulated Chrome, touch selection worked. Both audited views reported zero tagged WCAG 2.1 A/AA violations.
- A synthetic Marathi microphone input passed live Sarvam transcription, manual review, grounded Marathi checklist chat, and live WAV playback. Browser timings were 1.480 s for transcription, 0.091 s for the submitted chat request and 4.834 s from the chat response until the synthesis response. The observed audio level responded to the recording. Going home while recording released the track without uploading. Going home during playback stopped audio. Replay could be interrupted by the microphone. The focused voice and text views used one conversation ID. [Desktop welcome](verification/m7.1/desktop-welcome.png) · [Desktop language menu](verification/m7.1/desktop-language-menu.png) · [Mobile listening](verification/m7.1/mobile-listening.png) · [Mobile voice reply](verification/m7.1/mobile-voice-reply.png)
- Plain `docker compose up` served both healthy containers at localhost:3000 from an isolated evaluator copy with no `.env`, provider variables, installed dependencies on the host, or prebuilt index. Chrome verified same-origin requests, all three bundled guides, Marathi Shravan Bal criteria and preliminary eligibility, a checklist, and official citations. The backend ran as UID 10001 with FFmpeg and FFprobe and an empty FAISS directory. Recording and TTS stayed unavailable in this run.
- Physical microphone, human listening, smartphone and manual screen-reader checks remain open. Potential ambiguity in pronunciation and privacy screening is still heuristic. Detailed official evidence retains English where a verified translation is unavailable. M7.1 is local for review.

### Before and after in Marathi

The baseline used the original local code with the Marathi language field. The final transcript used the same four inputs and live Cloudflare. The replies below are the API's speech text.

| Exact user input | Before | After |
| --- | --- | --- |
| मला pension-ची गरज आहे. माझी eligibility criteria काय असेल? | महाराष्ट्रात श्रावणबाळ सेवा राज्य निवृत्तीवेतन योजना, इंदिरा गांधी राष्ट्रीय वृद्धापकाळ निवृत्तीवेतन योजना, संजय गांधी निराधार अनुदान योजना यांची माहिती उपलब्ध आहे. तुम्हाला कोणती पेन्शन योजना तपासायची आहे? | आणखी एका माहितीवरून योग्य पर्याय शोधता येईल. अर्जदाराचे पूर्ण वय किती वर्षे आहे? |
| श्रवण बाळ सेवा State Pension Scheme-ची Eligibility Criteria काय आहे? | महाराष्ट्रात श्रावणबाळ सेवा राज्य निवृत्तीवेतन योजना, इंदिरा गांधी राष्ट्रीय वृद्धापकाळ निवृत्तीवेतन योजना, संजय गांधी निराधार अनुदान योजना यांची माहिती उपलब्ध आहे. तुम्हाला कोणती पेन्शन योजना तपासायची आहे? | श्रावणबाळ सेवा राज्य निवृत्तीवेतन योजना या योजनेसाठी वय किमान 65 वर्षे आणि महाराष्ट्रातील रहिवास साधारणपणे किमान 15 वर्षे असावा. कुटुंब दारिद्र्यरेषेखालील कुटुंबांच्या बीपीएल यादीत असावे किंवा वार्षिक उत्पन्नाची अट पूर्ण करावी. राज्याच्या माहितीनुसार उत्पन्न 21,000 रुपयांपेक्षा कमी असावे. बरोबर 21,000 रुपये असल्यास अधिकृत स्रोत वेगवेगळे असल्याने तहसीलदारांकडे खात्री करा. पात्र दिव्यांग गटांसाठी प्रकाशित मर्यादा 50,000 रुपयांपर्यंत आहे. विधवांसाठी रहिवासातील सूट आणि इतर मासिक सरकारी मदतीबद्दल कार्यालयात विचारा. |
| मला महाराष्ट्रात श्रवणबाळसेवा राज्य निरुद्योग योजनेवरची माहिती पाहिजे. | मी महाराष्ट्रातील पेन्शन योजना, प्राथमिक पात्रता, कागदपत्रे आणि अर्ज याबद्दल मदत करू शकतो. | आपण पात्रतेच्या अटी पाहिल्या. आता किती रक्कम मिळते आणि अर्ज कुठे द्यायचा ते पाहू. श्रावणबाळ सेवा राज्य निवृत्तीवेतन योजना या योजनेत पात्र लाभार्थ्यांसाठी केवळ राज्य योजनेची सामान्य रक्कम दरमहा 1500 रुपये आहे. विहित अर्ज तलाठी कार्यालयात किंवा तहसीलदारांच्या विशेष सहाय्य शाखेत मागा. अर्ज दिल्यावर पावती घ्या. |
| मी पेन्शन योजनेसाठी पात्र आहे का? | महाराष्ट्रात श्रावणबाळ सेवा राज्य निवृत्तीवेतन योजना, इंदिरा गांधी राष्ट्रीय वृद्धापकाळ निवृत्तीवेतन योजना, संजय गांधी निराधार अनुदान योजना यांची माहिती उपलब्ध आहे. तुम्हाला कोणती पेन्शन योजना तपासायची आहे? | श्रावणबाळ सेवा राज्य निवृत्तीवेतन योजना या योजनेची तपासणी पुढे नेण्यासाठी अजून एक माहिती हवी आहे. अर्जदार सध्या कोणत्या राज्यात राहतात? |

### Live Cloudflare requests and latency

Measured on 28 November 2026 through the local FastAPI test client against live Workers AI. All 15 turns returned `ok`. Six GPT-OSS HTTP requests returned 200, with zero embedding requests. The longest turn used one interpretation request and one composition request. The BGE-M3 and FAISS integration is covered by the embedding contract and index persistence tests.

| Journey or turn | Actual GPT-OSS requests | GPT-OSS time | Endpoint time |
| --- | ---: | ---: | ---: |
| Marathi 1, general personal eligibility | 1 interpretation | 2.445 s | 2.462 s |
| Marathi 2, Shravan Bal criteria | 1 composition | 2.275 s | 2.283 s |
| Marathi 3, benefit and application overview | 1 composition | 1.102 s | 1.112 s |
| Marathi 4, personal eligibility follow-up | 0 | 0 s | 0.007 s |
| Hindi/Hinglish, application, criteria and checklist, 4 turns | 1 composition | 1.887 s | 0.006–1.897 s per turn |
| English, IGNOAPS eligibility, corrected age and benefit, 7 turns | 1 interpretation and 1 composition | 1.932 s + 1.477 s | 0.006–3.418 s per turn |

## M7.2 session lifecycle and privacy verification

- On 29 November 2026, code inspection confirmed that the original frontend started with empty React state and held the session ID only in memory. An existing document could retain its rendered conversation across suspension or restoration because the frontend had no elapsed-time check and only handled stale sessions after a new chat request. On the backend, speech synthesis renewed the same timestamp as chat, and idle records were removed lazily. The original user's exact browser restore mechanism could not be established.
- The frontend uses the TTL returned at session creation and a wall-clock deadline. Focus, visibility and page restoration trigger checks. A cached page returns to welcome. Expiry and server session loss clear the draft, transcript, conversation, checklists and audio, abort pending operations, and display a localized notice. An explicit reset uses the same cleanup. The logo still preserves a valid conversation. Browser storage holds only the selected language and larger-text preference.
- The backend schedules idle eviction, removes cached audio on eviction or reset, and checks expiry across asynchronous operations. The status endpoint and speech synthesis do not renew the conversation. A stale submitted question is discarded on session loss, so only the user's next explicit submission creates a new session.
- All 146 backend tests and 29 frontend tests passed, including the earlier M7.1 suite. TypeScript checking and the Vite production build passed. The backend reported the existing LangChain FAISS deprecation warning.
- Plain `docker compose up` started an isolated evaluator copy without provider credentials, a local environment file or a prebuilt index. Chrome verified fresh startup, reload, independent tabs, an actual back-forward cache restore, a suspended-tab return with a simulated 24-hour clock jump, logo resume, explicit reset, and closing and reopening the browser with the same profile.
- The Compose API reported the default 1,800-second TTL and returned verified Shravan Bal guidance in credential-free mode. After a real backend restart, health recovered and the exact old conversation ID returned HTTP 404. A new conversation received a different ID.

## Final release verification

- On 29 November 2026, published application commit `48830012dcb85bf4287151feb1afa495f591cae3` on public `main`. Anonymous GitHub API access and a clone with credential helpers disabled both resolved that exact commit. Reviewed the M7.2 diff and compared the Git-visible files and production build with the three configured provider values. The tracked audio consists of the three bundled guides. The earlier transcript screenshot is from a synthetic microphone fixture. The release tree contains no real environment files, temporary recordings or private transcripts. [Public release commit](https://github.com/srini526/nagrikSathi/commit/48830012dcb85bf4287151feb1afa495f591cae3)
- Ran plain `docker compose up` in a separate public clone with no `.env`, provider credentials, host dependencies, frontend build or FAISS index. Nginx served the frontend and same-origin API on port 3000. Chrome passed English, Hindi and Marathi welcome screens and localized voice-unavailable messages. Local guidance returned official sources and deterministic preliminary eligibility. Reset returned HTTP 204 and the old session returned 404. Chrome passed reload, browser close and reopen, independent tabs, actual back-forward cache restoration, and a simulated 24-hour return. The API advertised the default 1,800-second TTL. A separate isolated three-second configuration verified real server expiry. The test services were removed afterward.
- All 146 backend tests and 29 frontend tests passed. The uv lock check, TypeScript check, local Vite build and production-target build passed. The existing LangChain dependency deprecation warning remains.
- Vercel reported GitHub deployment success for the application commit. The JavaScript served by the production domain matched a local build for the same production API byte for byte. Render's latest-commit deployment reached `live` on the same SHA after a manual trigger in the existing service. [Vercel deployment](https://vercel.com/srinivas-kanagare-js-projects/nagriksaathi/XF8XpoVy1qFEjUhJBTB6hxjRnCRQ) · [Render deployment](https://dashboard.render.com/web/srv-dc57fac9v7es739fur6g/deploys/dep-dc60rpd6e07s73ce8npg)
- A bounded production Chrome smoke test checked HTTPS frontend and API health, the Marathi welcome, one synthetic Marathi eligibility-criteria question, the grounded Shravan Bal answer and citations, exact-origin CORS, session status with `no-store`, and reset. The status and reset endpoints returned 204, and the deleted session returned 404. Sarvam reported transcription and synthesis available. This smoke test used text only.
- The investment-style idea deck, public or unlisted demo video of no more than three minutes, and authorized hackathon portal submission remain open. Physical microphone, human listening, physical smartphone and manual screen-reader checks also remain open.

## F0 finale baseline · 11 December 2026

**PASS with a Windows timing caveat.** Created the isolated `finale-v2` worktree from the verified M7.2 application `48830012dcb85bf4287151feb1afa495f591cae3`. Submitted main remained at `727c7c341ea27840d2835344ca993483b3446d9d` with its existing local files untouched. Production was unchanged.

- Linux pytest passed 146/146 with the existing LangChain warning. One Windows run passed 146/146 and three passed 145/146 due to equal timestamps at `tests/test_chat_api.py:292`. A separate real two-second session renewal and expiry check passed. The uv lock, clean frontend install, 29/29 Vitest tests, TypeScript and both Vite builds passed.
- Credential-free Compose passed startup, local discovery, preliminary eligibility, cited checklist, guide downloads, disabled voice and reset. The isolated stack was removed. Three live synthetic warm API turns took 3.389–6.607 seconds, median 3.807 seconds, excluding recording, review and playback.
- No F0 blocker. Physical microphone, human listening, phone and manual screen-reader checks remain open. See [FINALE_PLAN.md](FINALE_PLAN.md) for measurements, risks, dependencies, flags, acceptance gates and rollback. F1–F9 await approval.

## F1 · Guided pension discovery · PASS · 11 December 2026

Set `FINALE_RECOMMENDATIONS=true` in the backend environment or before starting Compose to try F1. The switch defaults to false for M7.2 compatibility. No catalog, provider or dependency changes.

- The existing graph calls `assess` for every catalog scheme on generic screening, independently of semantic rank and top-k. Explicit comparisons stay scoped. Order uses status, fewer unresolved fields, more matched evidence and then ID. Follow-ups favor shared unknown fields, with one question per turn. The graph no longer commits to IGNOAPS on a BPL answer in guided mode.
- The four Marathi, Hindi, English and mixed journeys used age 68, Maharashtra, BPL, no other monthly assistance and 20 years of residence. Shravan Bal and IGNOAPS were preliminary alternatives. Sanjay Gandhi did not meet the age rule. Names, spoken positions and localized card buttons select a scheme. Corrections supersede old evidence and checklist progress. Applicant changes clear prior visible turns. The existing chat API adds a default-false `screening_changed` signal.
- A focused test initially exposed a yes/no reply to a state question losing the guided flow. It now leaves state unknown. Final results were 16/16 focused Windows tests, 162/162 Linux tests with the existing LangChain warning, 31/31 Vitest tests, TypeScript and same-origin Vite build passed. Provider errors were simulated. No live calls, push or deployment.
- Remaining limits include heuristic fact extraction and spoken positions for the three current cards. Revert to the original discovery path by disabling the switch and restarting the API.

## F2 · Explainable eligibility · PASS · 11 December 2026

F1 commit `4c46ef694e9de50f5857e8df5d14ab5a97e2279a` passed before F2 began. Both switches default to false. To run the accepted features in PowerShell from the finale worktree, use the following commands.

```powershell
$env:FINALE_RECOMMENDATIONS = 'true'
$env:FINALE_EXPLANATIONS = 'true'
docker compose up --build
```

- `backend/schemes/eligibility.py` attaches an optional criterion trace to the same evaluation that produces the result. `explanations.py` formats localized statements. Each item has a scheme and catalog path ID, applicant field, alternative route where relevant, original requirement, source IDs, localized explanation and one of five criterion statuses. IDs remain stable across answers and languages for a given catalog structure. Recheck IDs and localized review wording when changing rule trees.
- The chat and direct eligibility endpoints share this additive `Assessment.criteria` field. The chat graph recognizes requests to explain a result. Templates use only confirmed outcomes and catalog conditions. The frontend groups facts, separates unused routes, links each rule to its evidence and retains the previous rendering for responses without details. Original evidence stays in English. The app handles the original API, applicant changes, corrections, checklist and application guidance.
- An IGNOAPS screening at 68 with Maharashtra residence, BPL listing and no other assistance returned a preliminary match. The Marathi why question explained the matched conditions. Correcting age to 62 led to manual verification of the national and Maharashtra age difference. A disability case at 39 percent originally described unrelated alternative categories. The trace now identifies the applicable 40 percent requirement. Regression tests cover this and the alternative income route.
- Focused checks passed 20 backend and 17 interface tests. The final full runs passed 182/182 on Linux and 182/182 on Windows. An earlier Windows run had 179/180 pass with the known equal-timestamp failure at `tests/test_chat_api.py:292`. It was neither skipped nor modified. The existing LangChain deprecation warning remains. Across 3,780 synthetic scheme and applicant combinations, the unchanged M7.2 evaluator and the explained result agreed on all original non-source fields, and all original sources were retained. Checked missing fields, criterion outcomes and references.
- All 37 Vitest tests, TypeScript and Vite builds for same-origin and Render-target URLs passed. Credential-free Compose and headless Chrome verified Marathi at 320 px, Hindi at 390 px and English at 1280 px. Discovery, selecting a card, expanding evidence by keyboard, horizontal fit and the Marathi correction passed. Axe found zero tagged WCAG 2.1 A/AA violations in the three sampled result views. No live provider calls or costs. No new dependencies, push or deployment.
- Rollback passed with both switches disabled and the API recreated. Verified original discovery and IGNOAPS progression, 1,800-second TTL, guides, disabled speech, checklist, reset and stale ID rejection. Removed the isolated stack. No new blocking failure. Real-device, human listening and manual screen-reader checks remain open. Stop here. F3 voice-controlled application actions is the next proposed milestone and requires separate approval.

## F3 · Voice-controlled application actions · PASS · 13 December 2026

Set `FINALE_ACTIONS=true` on the API. For the finale journey, enable `FINALE_RECOMMENDATIONS` and `FINALE_EXPLANATIONS` as well. All three default off. Turn off `FINALE_ACTIONS` and restart the API to roll back F3.

- The existing conversation graph authorizes nine typed actions against the latest session and applicable evidence. Reviewed commands can open recommendations, eligibility, checklists, official application guidance and the confirmed applicant summary. The summary displays confirmed field names without values. Name and position selection uses the displayed recommendations. Ambiguous commands and missing evidence receive guidance. Welcome navigation preserves resume. Reset requires a separate confirmation. Replay reuses the latest authorized reply and does not add a turn or rerun its UI action.
- The Linux and Windows suites each passed 200/200, including 18 F3 tests. Vitest passed 46/46, including action validation, stale navigation, replay and reset integration. TypeScript and both Vite production builds passed. The existing LangChain deprecation warning remains. The known Windows timestamp test passed in this run.
- The Marathi, Hindi, English and mixed-language reviewed-transcript fixtures passed offline. Provider failure was exercised with a fixture. Live provider calls and spend were zero. Physical microphone, human listening, a real smartphone and manual screen-reader checks remain open. No deployment or push.

## F4 · Continuous voice conversation · PASS · 13 December 2026

F3 passed and was committed separately at `3675ead6614851953b410ac187ee9ea8d39b1d01`. Set `VITE_FINALE_VOICE_LOOP=true` at frontend build time to enable F4. For the complete local finale journey, enable `FINALE_RECOMMENDATIONS`, `FINALE_EXPLANATIONS` and `FINALE_ACTIONS` on the API. All switches default off.

- Continuous voice starts from a user gesture after microphone consent. It reuses MediaRecorder, FFmpeg, Sarvam and the existing conversation graph. The client uses calibrated browser audio levels and half-duplex turn-taking. Defaults are 500 ms calibration, about 300 ms minimum speech with a shorter path for clearly voiced answers, 1,200 ms end silence, 15 seconds without speech and a five-minute run. The microphone is released before an assistant speaks and can restart after playback completes or the citizen presses Interrupt while the loop is active. End, navigation, hidden tabs, BFCache, reset, expiry, permission loss and errors stop the loop.
- Consequential facts use the existing editable transcript confirmation. Only a separately enabled, server-allowlisted, low-risk question for a confirmed scheme qualifies for the cancellable five-second review. Continuous requests make one upstream transport attempt. Failures offer explicit retry, tap-to-talk or text. A bounded set of User Timing entries carries timings only.
- Linux pytest passed 202/202 in the network-disabled runtime. Vitest passed 70/70, including 24 continuous voice cases. TypeScript and the same-origin and Render-target Vite production builds passed. The credential-free Compose run verified all three bundled guides, three schemes, a preliminary IGNOAPS match, five required documents, government sources, a 1,800-second TTL and reset followed by a stale-session 404. Tested both flag states. The controlled browser completed two Marathi turns, including the five-second allowlisted review, with the mic released for playback. The synthetic frontend suite also exercised three consecutive turns, interruption, private rejection, restored tabs, permission changes and stop during every phase.
- **Windows timestamp check.** The separate Windows backend run passed 202/202. The known equal-timestamp test at `backend/tests/test_chat_api.py:292` passed in this run and was untouched. The existing LangChain deprecation warning remains.
- **Live Marathi browser smoke.** One bounded two-turn run with existing synthetic audio used two Sarvam STT calls, two local chat turns and two Sarvam TTS calls. Both turns used manual transcript confirmation. The first opened IGNOAPS eligibility and the second opened its checklist. The browser finished each reply, reacquired the microphone in the active loop, then released it when End was pressed. Workers AI was disabled for this sample. Two capture windows totaled about 8.94 seconds, and the two reply texts totaled 384 Unicode characters. Estimated Sarvam usage was ₹1.23 at public pay-as-you-go rates. Account billing was unavailable. [Sarvam API pricing](https://docs.sarvam.ai/api/getting-started/pricing)
- Real microphone, real smartphone, human listening quality and manual screen-reader verification remain open. The voice detector thresholds were verified with synthetic inputs. The local test stacks were removed. No push, deployment or production change.

| Live Marathi browser stage | Eligibility | Checklist |
| --- | ---: | ---: |
| End-of-speech detection | 1.203 s | 1.202 s |
| STT | 1.054 s | 0.440 s |
| Chat | 0.022 s | 0.020 s |
| TTS | 4.222 s | 4.860 s |
| Playback start | 0.023 s | 0.023 s |
| Last detected speech to playback | **6.740 s** | **6.968 s** |

The total includes silence detection and transcript review. F0 measured the API path from STT submission to WAV receipt. Its 3.807-second median came from a different three-turn sample.

Roll back F4 by setting `VITE_FINALE_VOICE_LOOP=false` and rebuilding the frontend. Roll back F3 independently by disabling `FINALE_ACTIONS` and restarting the API. F5 latency measurement is next for explicit approval.

## F5 · Voice latency · PASS · 13 December 2026

`FINALE_SHORT_SPEECH` defaults off. It selects concise localized prompts for ordinary incomplete eligibility and document turns and skips an optional wording-model call for reliably resolved scheme information. Verified display text, checklist content, application conditions and citation links remain available. Repeated audio is reused while the session, reply, language and voice configuration match. Applicant switching, reset and expiry invalidate the old reply. A cache hit or provider failure does not extend the conversation inactivity deadline.

- The browser measures speech ending, transcription, confirmation, chat, synthesis, transfer and playback. It records interaction time and system time separately. Manual confirmation is excluded from system time. The automatic review interval remains part of system time. Numeric server timings capture retrieval, model requests and synthesis. Chat and synthesis sub-stages are contained in their parent stages. Replay distinguishes local and server cache use. The instrumentation records timings only.
- The 800 and 1,000 ms silence settings interrupted a synthetic slower speaker with a 1.05-second mid-utterance pause. The 1,200 ms setting retained both phrases against the same steady background. Production silence, minimum speech, recorder limits and lifecycle defaults stay at the verified F4 values.
- The final offline gate passed 208 Linux backend and 74 frontend tests. TypeScript and both production builds passed. Fixtures verify render-before-synthesis, review accounting, replay reuse, source and eligibility parity, provider failure and flag-off behavior.

### Approved paired API sample

The same clips, provider configuration and fresh session sequence were used in each variant. Marathi turns used live recognition. The code-mixed clip used a fixed reviewed follow-up to exercise Workers AI classification in both variants. Each variant ran once on the same process. Timed from STT submission to full WAV receipt. The values exclude silence, transcript review and browser playback.

| Workload | Baseline TTS | Short TTS | Baseline total | Short total |
| --- | ---: | ---: | ---: | ---: |
| Marathi eligibility | 2.551 s | 1.385 s | 3.147 s | 1.702 s |
| Marathi checklist | 3.997 s | 1.506 s | 4.284 s | 1.910 s |
| Code-mixed follow-up | 4.607 s | 1.722 s | 8.326 s | 4.944 s |
| Median of three | 3.997 s | 1.506 s | **4.284 s** | **1.910 s** |

The API median fell 55.4% in this order-dependent small sample. The two Marathi chat turns used deterministic processing. The mixed follow-up measured 3.423 s and 2.641 s within Workers AI. The earlier F4 browser sample measured last speech to playback with Workers AI disabled. The two benchmarks cover different intervals and workloads.

The approved run made six Sarvam STT, six Sarvam TTS and two Workers AI classification requests. Sarvam usage was about ₹2.75 at pay-as-you-go rates for 853 spoken characters and 23.11 seconds of fixture audio. The Workers AI estimate stayed below US$0.01 under the request caps. Actual debits were unavailable. [Sarvam pricing](https://docs.sarvam.ai/api/getting-started/pricing) · [Workers AI model pricing](https://developers.cloudflare.com/workers-ai/models/gpt-oss-120b/)

Roll back concise speech and deterministic known-scheme wording by setting `FINALE_SHORT_SPEECH=false` and restarting the API. Physical microphone, smartphone and human checks remain open. F6 is the next approved milestone.

## F6 · Focused voice interface · PASS · 13 December 2026

F5 was accepted separately at `420738eef953ec42bd9400c42791058402f1ed7a`. Set `VITE_FINALE_VOICE_UI=true` at frontend build time for the refined interface. It defaults off and rolls back independently. Enable F3 actions for the applicant overview and F4 for continuous voice.

- The focused view shows a large microphone control, distinct listening and speaking states, the selected language and scheme, the latest reply and controls for interruption, replay, ending and switching to text. The level meter and orb react to captured microphone levels. The inactive and speaking states have no microphone animation. Transcript review and consent use the existing workflow.
- The applicant overview contains field labels for confirmed and missing information. The snapshot follows the active applicant and scheme. Corrections and applicant changes refresh it. The five shortcuts use the validated F3 action flow. Scheme cards show a preliminary status, next step, expandable explanations and original official evidence.
- The complete Linux and Windows backend suites each passed 210/210. The existing Windows timestamp test passed and remained untouched. The focused frontend run passed 54/54, and the full frontend suite passed 78/78. TypeScript and both Vite production builds passed.
- Credential-free Compose passed with default flags. The Chrome smoke verified the three audio guides, three scheme cards and official evidence. With the finale flags enabled, Chrome passed all 12 combinations of Marathi, Hindi and English at 360, 390, 768 and 1366 px. The sampled views fit horizontally and had zero WCAG 2.0 or 2.1 A/AA axe violations. Checked keyboard focus, 48 px quick-action targets, reduced motion, all five quick actions, applicant switching and reset.
- Two controlled Marathi browser runs used synthetic microphone inputs. The desktop run verified interruption and the mobile run verified listening after playback. Both confirmed transcripts, opened eligibility and checklists, stopped at End and replayed. F6 made zero paid provider calls. The local test containers and networks were removed.
- [Desktop speaking screenshot](verification/f6/voice-desktop.png) and [mobile listening screenshot](verification/f6/voice-mobile.png) show the controlled browser runs. Physical microphones, real smartphones, human listening quality and manual screen-reader verification remain open.

Set `VITE_FINALE_VOICE_UI=false` and rebuild the frontend to roll back F6. F5 speech rollback is independent. Both milestones are local to `finale-v2`. The submitted main branch and production release were preserved. Stop after F6 pending separate approval for F7.

## F7 · Citizen assistance report · PASS · 13 December 2026

- Enable the API's FINALE_REPORT and the frontend build's VITE_FINALE_REPORT. FINALE_ACTIONS enables reviewed report commands. All switches default off. Existing checklist-only printing remains available.
- The preview reads the active session without renewing it. It runs the verified eligibility and checklist services over current confirmed inputs and displays the selected scheme, preliminary decision, evidence, documents, steps, dated official sources and government-approval disclaimer. It blocks ambiguous applicant or scheme selection and keeps unknown facts unknown. Income values, identifiers, free-form profile text and transcripts are excluded from the document.
- The reviewed Marathi, Hindi, English and mixed-language commands open the preview. Continuous voice stops before the preview. Printing requires a second confirmation and a fresh state check. The browser offers A4 printing and Save as PDF. The application has no separate PDF download route.
- The focused report and action suites passed 30/30 on Windows and Linux, including 12 new cases. Vitest passed 78/78 and TypeScript passed. Headless Chrome passed six localized viewport checks at 320 and 1366 CSS pixels with zero WCAG 2.0 or 2.1 A/AA axe violations in those states. Inspected nine A4 output pages across three fictional examples. A controlled Marathi STT fixture opened the report from continuous voice, released the mic and printed only after confirmation. No paid calls were used. Native dialog interaction on a physical device, listening and manual screen-reader checks remain open.

## F9 · Isolated finale release verification · PASS · 13 December 2026

- The F7 application commit is f2ddf11b920b3bec9cbb3d0a4b440c5b4109c964. Full pytest passed 222/222 on Windows and 222/222 on network-disabled Linux. Vitest passed 78/78. Lock verification, clean npm install, TypeScript and both production builds passed. The existing LangChain FAISS deprecation warning remains.
- Credential-free Compose passed with all flags off and with all accepted flags on, using separate local project names and loopback ports. The default browser smoke decoded three bundled guides and verified preliminary eligibility, official links and checklist printing. The enabled Marathi browser flow used controlled STT/WAV fixtures, real state and direct eligibility parity, including confirmation, interruption, report and reset. All 12 microphone tracks were released, with zero overlaps. A separate live local three-second session expired and the report endpoint returned 404.
- [Finale release verification](verification/finale/RELEASE_VERIFICATION.md) records commands, results, evidence, pitch metrics and the release commit lookup. [Demo runbook](verification/finale/DEMO_RUNBOOK.md), [owner manual QA](verification/finale/MANUAL_QA.md), [feature flags](verification/finale/FEATURE_FLAGS.md) and [rollback](verification/finale/ROLLBACK.md) are ready. Native dialog interaction, physical microphone, human listening, smartphone and manual screen-reader checks remain open.
- F8 is deferred. The local main ref stayed at 727c7c341ea27840d2835344ca993483b3446d9d. No merge, push, deployment, production change or paid provider call. Freeze after the F9 verification commit.

## Automatic conversational language adaptation · 13 December 2026

- Based on the merged finale release at `8ff476f`. The chat graph previously prioritized the dashboard selection, the browser omitted recognition metadata from reviewed turns, and ordinary replies could overwrite the dashboard preference. Existing F8 knowledge expansion and feature settings stay outside this fix.
- The graph now chooses the requested response language, then the current utterance's detected language, then the preceding conversational language, then the dashboard fallback. Marathi and Hindi are distinguished with lexical cues in native and Romanized text. Saaras still uses `saaras:v4`, `codemix` and automatic detection. Reviewed, unedited speech carries the provider's language code and confidence. The graph keeps ambiguous answers in context and explains the available languages when it identifies unsupported input.
- Display and speech use the same resolved language. Mixed replies retain supported English terms in grounded Marathi or Hindi copy. Bulbul uses the validated reply language, and audio cache keys include the reply language and voice configuration. Language changes preserve applicant state and continuous voice. Only an explicit dashboard command changes its preference. The printable report follows the reply or report-request language.
- The release gate passed 267 pytest and 80 Vitest tests, the uv lock check, TypeScript and both Vite builds. The API matrix covered all nine dashboard and conversation language pairs for each entry mode. Tests also covered both mixtures, Romanized input, unsupported and ambiguous turns, explicit language requests, Cloudflare fallback, evidence parity and replay authorization. Chrome passed one mixed-language journey through text, manual and continuous voice, verified eligibility, checklist and report printing. Four synthetic microphone streams closed with zero overlaps and three WAV replies played.
- Live Sarvam passed four synthetic samples in one session. The Marathi, English, Hinglish and Marathi-English turns used `mr-IN`, `en-IN`, `hi-IN` and `mr-IN` for Bulbul respectively. Recognition used four requests and synthesis used four. Physical microphone and human listening checks remain open. [Saaras reference](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe) · [Bulbul reference](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul)
- A credential-free Compose build served the frontend and API on a temporary loopback port. With voice unavailable, the Marathi text turn returned three verified scheme cards in degraded mode despite the English dashboard fallback.

## Natural conversation hotfix · 13 December 2026 · Grounding gate failed

- The local candidate lets Workers AI GPT-OSS-120B write display and speech replies from the screened turn, recent exchanges, confirmed applicant facts, catalog records and deterministic results. The API still owns screening, the next screening question, evidence, checklists and UI actions. Provider failures and rejected wording use the local templates. `Server-Timing` marks accepted composition separately from an LLM call alone.
- The full backend suite passed 273 tests, including 127 in the focused run. Frontend type checking, the Vite production build and 80 Vitest tests passed. Live Marathi, Hindi and English journeys distinguished minimum age, preliminary screening, applicant answers, documents, amounts and application guidance for IGNOAPS.
- The final live follow-up used a 12-second per-request test timeout. All 12 turns routed as expected. Seven used generated wording and five fell back. Submission wording in all three languages correctly named only the verified receiving offices. All three generated payment answers had a material qualification error in display or speech that the model review accepted, including misstatement of the 60–64 route and omission of official sanction for the revised disability amount.
- The grounding failure blocked the initial release. The user subsequently requested the push to `main`. Before the push, Render and the production Vercel project were on `172bdae`. Both public endpoints returned HTTP 200, and Render returned the approved Vercel CORS origin. [Render baseline deployment](https://dashboard.render.com/web/srv-dc57fac9v7es739fur6g/deploys/dep-dcf5e8nb9u1s738f7dtg) · [Vercel baseline deployment](https://vercel.com/srinivas-kanagare-js-projects/nagriksaathi/2jMoBoC8ABfTaFeR7NTPHiJe7kM2)
