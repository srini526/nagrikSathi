# NagrikSaathi

## Objective

Build a voice-first assistant that helps people discover Maharashtra pension schemes, understand preliminary eligibility and required documents, and find official application information. Prioritize senior citizens and people with limited digital literacy. Support Marathi, Hindi, English and code-mixed conversations.

## Architecture

- `frontend/` holds the React, Vite and TypeScript client. Compose serves the Vite build through Nginx on `http://localhost:3000` and proxies same-origin `/api/` requests to FastAPI. Vercel builds use the public `VITE_API_URL` for the separate Render backend. Add Tailwind CSS and shadcn/ui only when the interface needs them.
- `backend/` holds the Python 3.12 and FastAPI service managed by uv. M0 provides health, M1 provides verified scheme records, eligibility and checklists, M2 provides the text conversation API, and M3 provides speech.
- M2 uses a single LangGraph workflow, Cloudflare Workers AI GPT-OSS and BGE-M3, and a LangChain FAISS index. M1 services determine eligibility and checklist results. The graph assembles facts and citations from the validated catalog and can use local retrieval when provider access fails.
- M2 passed local and live Cloudflare verification. M3 uses Sarvam Saaras v4 for recognition and Bulbul v3 for spoken replies. FFmpeg validates recording formats and duration in memory. The browser sends a reviewed transcript through the M2 API.
- M4 combines the responsive voice-first redesign, localized controls and accessibility work. Keep UI copy in `frontend/src/language.ts`. Use the dashboard selection as the final fallback for conversation replies. Display structured evidence from the backend with its original wording and official links. Checklist progress stays in memory for the conversation.
- M5 passed automated and synthetic browser checks. M6 passed local release verification. M7 passed credential-free Compose and release preparation. M7.1 covers conversational progression, resuming a conversation from the welcome screen, and focused voice mode. Track release and manual acceptance in `PLAN.md`. The investment-style idea deck, demo video recording, and portal submission await separate authorization.
- `backend/Dockerfile` provides the Linux runtime and installs FFmpeg and FFprobe. Keep the production API on one worker and one instance while sessions and rate budgets are process-local.
- The production Vercel frontend and Render backend are live. Use the existing projects and repository in `PLAN.md`. The hosted Marathi voice journey passed with synthetic audio. The physical-device and human checks remain open.
- Plain `docker compose up` must build and start the full application without `.env`, provider credentials, or a prebuilt index. Preserve deterministic scheme guidance, eligibility, checklist results, official links, and bundled spoken guides in credential-free mode.

## Engineering guidelines

- Keep changes small and favor simple solutions that fit the two-day hackathon.
- Preserve existing behavior, use Windows PowerShell-compatible commands on Windows, and avoid overwriting user files.
- Add dependencies only when required. Keep `uv.lock` and `package-lock.json` in Git for reproducible installs.
- Verify backend behavior with pytest and frontend type checking and builds. Add Vitest when there is frontend behavior that needs automated coverage.
- Use verified official government sources for scheme information. Present eligibility as preliminary and direct citizens to official channels for application requirements and decisions.

## Security and privacy

- Keep credentials server-side in environment variables. Never expose them in source, commits, logs, client bundles, or `VITE_*` variables.
- Document supported settings in the root `.env.example`. Keep real environment files and private keys out of Git and both Docker build contexts.
- Keep CORS origins explicit and environment-configurable. Use loopback defaults for local development and approved frontend origins for deployment.
- Ask for microphone consent and disclose external Sarvam processing before recording. Avoid persisting recordings, transcripts, or identity and financial details. Screen detected private identifiers and credentials in transcripts and typed messages before sending text to Cloudflare.
- Keep conversation memory temporary, isolated and bounded. Retain the active applicant's needed screening facts, recent screened exchanges with user numerals masked, the current scheme and goal, pending questions and ambiguities, and the latest assessment, checklist and repeatable reply. Clear applicant-specific state on a subject change. Authorize speech synthesis against the conversation’s latest assistant reply. Keep replay audio in bounded process and browser memory. The local FAISS cache contains only public catalog data.
- Keep transcript review manual by default. Faster review requires explicit opt-in, a confirmed scheme and a server-approved low-risk question. Give the user time to cancel or edit before submission. Start the microphone only from a user action and confirm voice-requested resets.
- Bound provider-facing requests and concurrent work. Use verified proxy peers for forwarded client addresses and disable access logs that would include conversation IDs.

## Milestone workflow

1. Read `PLAN.md`, inspect the workspace, and confirm the approved milestone.
2. Plan, implement, and verify only that milestone.
3. Record the actual results and blockers in `PLAN.md` and report progress.
4. Stop and wait for explicit approval before starting the next milestone.
