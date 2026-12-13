# NagrikSaathi 2.0 · Finale plan

**F0 PASS · 11 December 2026 · Scaler × Wispr Flow finale on Sunday, 13 December.** The baseline is reproducible in the Linux runtime. One Windows test is timing-sensitive. F1 through F7 passed independently. F8 is deferred and F9 passed.

## Baseline and verification

- The submitted application is M7.2 at `48830012dcb85bf4287151feb1afa495f591cae3`. The [release record](https://github.com/srini526/nagrikSathi/blob/727c7c341ea27840d2835344ca993483b3446d9d/PLAN.md#final-release-verification) identifies this SHA for Vercel and Render. Local and remote `main` were `727c7c341ea27840d2835344ca993483b3446d9d`. Only `README.md` and `PLAN.md` differ between those commits.
- Created `finale-v2` in a separate worktree from the application SHA. Left main's existing modified `.gitignore` and `PLAN.md` and untracked submission materials in place. No push, hosting change, release, application edit or dependency change.
- **Backend.** A clean Git archive passed `uv lock --check --offline` (68 packages). The unchanged pytest suite passed **146/146** in the network-disabled Linux Compose image with read-only tests and locked Python test tools, zero skips, 8.22 s. The existing FAISS integration emitted one LangChain community deprecation warning.
- **Windows caveat.** Sandbox runs stalled creating an asyncio socket pair. Of four completed host runs on Python 3.12.15, one passed 146/146 and three passed 145/146. Only `tests/test_chat_api.py:292` failed. It requires a strictly later `touched_at` even when creation and renewal share a 15.625 ms monotonic clock tick. A separate real two-second TTL check confirmed that status probes did not renew, chat extended the session past its original deadline and inactivity then cleared it. No tests were edited or skipped.
- **Frontend.** Clean offline `npm ci` with Node 22.19.0, Vitest **29/29** in three files, TypeScript and both Vite builds passed. Built once for same-origin Compose and once for the existing Render API URL. Neither build was published.
- **Compose.** Docker Engine 29.8.0 and Compose 5.5.1 ran `docker compose up --build --detach --wait --wait-timeout 100` under an isolated project name from the clean worktree. No real env files, provider values, host dependencies or prebuilt index were present. Docker reused cached layers. Verified UID 10001, FFmpeg and FFprobe, empty index, HTTP UI and health on localhost:3000, three audio guide downloads, disabled STT/TTS, three local candidates, preliminary IGNOAPS match, checklist with government sources, 1,800-second TTL and reset (204 then 404). Removed the test containers and network.
- **Open checks.** No F0 blocker. Physical microphone, listening quality, a real smartphone and manual screen-reader verification remain open. Production status comes from the release record. F0 did not exercise the hosted services.

### Warm voice sample

Local FastAPI TestClient with existing synthetic WAV inputs, live Sarvam and configured Workers AI. One complete warm-up excluded (8.907 s). Each sample used a fresh conversation on the same warm process and HTTP client. Timed from STT submission to full valid WAV receipt, excluding session creation, recording, human review and playback. All chat responses were `ok`. Only the measured discovery turn needed Workers AI. All observed provider calls returned 200. Test sessions were deleted.

| Input and route | STT | Chat | TTS | API total |
| --- | ---: | ---: | ---: | ---: |
| Marathi discovery | 1.151 s | 1.520 s | 3.936 s | 6.607 s |
| Hinglish IGNOAPS eligibility | 1.225 s | 0.008 s | 2.575 s | 3.807 s |
| Marathi-English age and income clarification | 2.068 s | 0.011 s | 1.309 s | 3.389 s |
| Median of three | 1.225 s | 0.011 s | 2.575 s | **3.807 s** |

Totals use unrounded measurements. TTS was the longest stage in two turns. Three samples are a comparison point for F5, with no claim about hosted percentiles or device performance.

## Where to extend M7.2

- **Conversation and facts.** Keep the single LangGraph in `backend/chat/graph.py`. It screens input, classifies and extracts, retrieves, assesses, optionally builds a checklist, assembles a grounded reply and validates it. `interpret.py` handles corrections, ambiguous income periods, subject changes and commands. Only validated local facts update `Applicant`. GPT-OSS can interpret intent and order approved references. BGE-M3 and FAISS rank uncertain matches with a local fallback. A retrieval score cannot establish eligibility.
- **Assessment and evidence.** `backend/schemes/models.py` has eight optional applicant fields, including strict BPL and benefit flags. District and pending income live in chat context. `eligibility.py` evaluates nested all/any and review rules. Reuse its five outcomes, missing fields, matched and unmet evidence, reasons, related schemes and disclaimer. `checklists.py` filters by district, category and route. Preserve manual review for the catalog's IGNOAPS age 60–64 conflict and exact ₹21,000 Shravan Bal income boundary.
- **Candidates and contracts.** The graph already emits `candidate_assessments` for unselected discovery, assessment and comparison. `frontend/src/scheme-information.tsx` maps them by scheme ID to cards. A BPL discovery follow-up can select IGNOAPS early. Local fallback slices to `CHAT_RETRIEVAL_TOP_K` (default four). Neither path guarantees a complete five-scheme comparison. `contracts.ts` omits per-assessment sources and next question present in Python. Top-level source assembly adds the selected assessment and checklist, without explicitly merging every candidate's references. Check evidence per candidate before showing explanations or exporting.
- **Voice and lifecycle.** `frontend/src/use-conversation.ts` owns consent, review, aborts, navigation, chat, playback and expiry. `media.ts` negotiates MediaRecorder formats, monitors levels, releases tracks and revokes audio URLs. `backend/voice/audio.py` checks signatures and uses FFmpeg in memory (25 seconds and 2 MiB by default). `voice/api.py` and `provider.py` wrap Saaras v4 and Bulbul v3. Chat exposes `X-Voice-Response-Id`. Only the latest reply for the same session can be synthesized. Keep the eight-entry server replay cache and one current browser reply bounded.
- **Isolation.** `chat/sessions.py` serializes turns and checks expiry around asynchronous work. Status and TTS do not renew the default 1,800-second TTL. Keep one worker and instance, 128 sessions, five masked exchanges within 2,400 characters by default, and explicit reset and restore cleanup. The UI can show up to 24 turns across applicant changes even when checklist progress resets. Never reconstruct a current applicant or report from an unfiltered turn list.

## Proposed delivery order

F1 and F2 have separate acceptance gates and commits. F3 through F6 passed in order. F7 and F9 were approved on 13 December. F8 is deferred. Timeboxes are planning caps in IST for the 13 December finale. Reserve the final three hours before the demonstration for F9 and rehearsal. If time runs short, drop stretch work before cutting verification.

| Window | Priority and budget | Decision at cutoff |
| --- | --- | --- |
| Fri 11 Dec, after approval | Core F1 90 min, F2 75 min | Keep the three verified schemes. Retain existing discovery if ranking or evidence is incomplete. |
| Sat 12 Dec, first block | Core F3 75 min, F4 90 min, F5 60 min | Disable unsafe automation. Keep tap-to-talk, manual review and text. Measure before retaining optimizations. |
| Sat 12 Dec, second block | F6 60 min, F7 60 min, stretch F8 up to 120 min | Prefer legibility and a safe local download. Defer F8 if either official record is incomplete. Freeze the tested scope. |
| Before the finale | Mandatory F9 180 min | Test enabled and disabled paths. Use the verified M7.2 fallback if a release gate fails. |

## Milestone gates and expected files

Paths below use `B` for `backend/` and `U` for `frontend/src/`. F1 and F2 are available behind default-off flags. Later flags are proposed and should default off. Use backend settings for server behavior and public build switches only for UI behavior. Document future settings in `.env.example` and pass backend settings explicitly in `compose.yaml`. Keep optional response fields backward compatible. An absent field or unavailable capability must leave the M7.2 controls usable. No new service, paid infrastructure or provider change is planned.

| Milestone and dependencies | Proposed switch and likely files | Acceptance before enabling |
| --- | --- | --- |
| **F1 · Multi-scheme recommendation** — F0 | `FINALE_RECOMMENDATIONS`. B/chat/{graph,models,retrieval,wording}.py, U/{contracts.ts,scheme-information.tsx,language.ts} | Evaluate each in-scope scheme once using `assess` before ranking. Show deterministic ordering and ties, separate manual review from potential matches, ask one useful missing fact and honor explicit selection. Cover no match, corrections, subject changes and provider-off parity. Preserve the original IGNOAPS path with the switch off. |
| **F2 · Explainable eligibility** — F1 | `FINALE_EXPLANATIONS`. B/schemes/{eligibility,models}.py, B/chat/{graph,wording}.py, U/{contracts.ts,scheme-information.tsx,language.ts} | Every status agrees with the direct eligibility endpoint. Explain matched, unmet, unknown and conflicting rules using cited evidence. Preserve exact source wording and official links. Localize summaries, disclose preliminary status, and test both boundary conflicts. Avoid parsing English reason prefixes to determine new outcomes. |
| **F3 · Voice-controlled application actions** — F0, F1 for candidate selection | `FINALE_ACTIONS`. B/chat/{interpret,models,graph}.py, U/{contracts.ts,use-conversation.ts,main.tsx,scheme-information.tsx,language.ts} | Allowlist reviewed commands for choosing a scheme, showing documents or application steps, and navigating in-app. Clarify ambiguous targets. Confirm resets and require explicit user action for external navigation. Test Marathi, Hindi, English, mixed speech, negation and repeats. No filing, arbitrary URLs or model-executed actions. |
| **F4 · Continuous voice conversation** — F3 | `VITE_FINALE_VOICE_LOOP`. U/{use-conversation.ts,media.ts,voice-panel.tsx,main.tsx,language.ts} | Explicit consent and a user gesture start a bounded session. Test three consecutive turns without capturing playback. Reacquire the microphone only during an active run after playback or an explicit interruption. Stop on cancel, backgrounding, navigation, expiry, reset or error. Manual review stays default. Only separate opt-in, a confirmed scheme and server-approved low-risk text permit the cancellable five-second review. Unsupported devices retain tap-to-talk and text. |
| **F5 · Latency** — F0 sample and F4 flow | `FINALE_SHORT_SPEECH`. B/chat/{graph,wording}.py, B/voice/{api,provider}.py, U/{use-conversation.ts,media.ts} | Repeat the F0 mix under comparable conditions. Report stage times and separate browser confirmation-to-playback. Target 15% lower median API time over repeated samples. Keep visible text immediate, full evidence, necessary qualifications, latest-reply authorization and cancellation. Disable the change if gains are unclear or provider calls increase. |
| **F6 · Voice interface** — F3–F5 states | `VITE_FINALE_VOICE_UI`. U/{main.tsx,voice-panel.tsx,language.ts,style.css} | Verify all phases, fallback and recovery in three languages at 320 px, mobile and desktop. Check keyboard, focus, announced status, reduced motion, larger text, Devanagari wrapping, 48 px primary targets and no serious accessibility regressions. |
| **F7 · Citizen report** — F2, current checklist | `FINALE_REPORT` and `VITE_FINALE_REPORT`. U/{scheme-information.tsx,contracts.ts,main.tsx,use-conversation.ts,language.ts,style.css} | Reuse checklist progress and print styling. Provide explicitly confirmed browser printing or Save as PDF with the current scheme, preliminary result, pending facts, documents, steps, source dates and official links. Verify readable multilingual output and print. Exclude raw conversation, identifiers and financial values. Invalidate stale exports on correction, applicant switch, reset and expiry. Keep checklist-only print. |
| **F8 · Two verified schemes** — F1 and F2 | `FINALE_EXTRA_SCHEMES`. B/schemes/{data/schemes.json,knowledge.py,models.py,checklists.py}, B/chat/{models,retrieval,wording,graph}.py, U/language.ts | Verify two records against dated official sources, including criteria, payment coordination, documents and application channels. Update `SchemeID`, aliases, localized criteria and document names. Test boundaries, citations, all five candidates offline, index invalidation and direct API parity. Filter disabled records before lookup and indexing. Retain exactly three schemes when off. |
| **F9 · Regression and demonstration** — all retained features | No new flag. B/tests/, U/*.test.*, compose.yaml, README.md, PLAN.md and demonstration checklist | Pass the original 146 backend and 29 frontend tests plus new cases, lock, type and both build checks. Repeat clean credential-free Compose, live synthetic voice if available, expiry, restore, independent applicants, stale TTS rejection, accessibility, privacy scans and timed rehearsal. Record device and human checks separately. Any release or deployment needs explicit authorization. |

## Risk controls and rollback

1. **Security and privacy.** Keep provider secrets server-side. Screen transcripts and typed input before Cloudflare, use synthetic fixtures and record timings only. Preserve body, concurrency and rate limits, explicit CORS, trusted-proxy restrictions and disabled access logs. Keep report data in memory until explicit download. Treat transcript text as untrusted.
2. **Compatibility and cost.** Test the old API with the new UI and the reverse. Keep the same-origin Compose path and separate Vercel build. Mobile codec, permission, autoplay and background restrictions can break a voice loop. Provider quota, timeouts and Render cold starts can dominate latency. Retain bundled guides and deterministic text. Track the existing LangChain community deprecation without a finale dependency migration.
3. **Verification.** Add focused cases in `backend/tests/test_chat_progression.py`, `test_chat_api.py`, `test_schemes.py`, `test_voice.py` and the existing interface, media and startup suites as applicable. Test flag-off parity at every step. Investigate the Windows clock-sensitive test separately with controlled time or an observed tick before changing that test. Preserve its expiry and restart assertions.
4. **Rollback.** Keep each milestone in a separate local commit. Disable dependent flags first, rebuild Vite for public switches and restart the local API for server switches. Restart clears process-local sessions. Recheck the three-scheme journey, consent, reset and expiry. If still unsafe, run a clean checkout of `48830012dcb85bf4287151feb1afa495f591cae3` with credential-free Compose. Preserve the development branch for diagnosis. Never reset submitted main, force-push, change hosting or deploy as part of F0.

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
- The reviewed Marathi, Hindi, English and mixed-language commands open the preview. Continuous voice stops before the preview. Printing requires a second confirmation and a fresh state check. The browser offers A4 printing and Save as PDF as its sole export method.
- The focused report and action suites passed 30/30 on Windows and Linux, including 12 new cases. Vitest passed 78/78 and TypeScript passed. Headless Chrome passed six localized viewport checks at 320 and 1366 CSS pixels with zero WCAG 2.0 or 2.1 A/AA axe violations in those states. Inspected nine A4 output pages across three fictional examples. A controlled Marathi STT fixture opened the report from continuous voice, released the mic and printed only after confirmation. No paid calls were used. Native dialog interaction on a physical device, listening and manual screen-reader checks remain open.

## F9 · Isolated finale release verification · PASS · 13 December 2026

- The F7 application commit is f2ddf11b920b3bec9cbb3d0a4b440c5b4109c964. Full pytest passed 222/222 on Windows and 222/222 on network-disabled Linux. Vitest passed 78/78. Lock verification, clean npm install, TypeScript and both production builds passed. The existing LangChain FAISS deprecation warning remains.
- Credential-free Compose passed with all flags off and with all accepted flags on, using separate local project names and loopback ports. The default browser smoke decoded three bundled guides and verified preliminary eligibility, official links and checklist printing. The enabled Marathi browser flow used controlled STT/WAV fixtures, real state and direct eligibility parity, including confirmation, interruption, report and reset. All 12 microphone tracks were released, with zero overlaps. A separate live local three-second session expired and the report endpoint returned 404.
- [Finale release verification](verification/finale/RELEASE_VERIFICATION.md) records commands, results, evidence, pitch metrics and the release commit lookup. [Demo runbook](verification/finale/DEMO_RUNBOOK.md), [owner manual QA](verification/finale/MANUAL_QA.md), [feature flags](verification/finale/FEATURE_FLAGS.md) and [rollback](verification/finale/ROLLBACK.md) are ready. Native dialog interaction, physical microphone, human listening, smartphone and manual screen-reader checks remain open.
- F8 is deferred. The local main ref stayed at 727c7c341ea27840d2835344ca993483b3446d9d. No merge, push, deployment, production change or paid provider call. Freeze after the F9 verification commit.


## F10 · Isolated finale deployment · PARTIAL · 13 December 2026

- Published the accepted SHA 871bbbc059616ce30835b575e0760e183c972f3e on public [finale-v2](https://github.com/srini526/nagrikSathi/tree/finale-v2). The same SHA is live on the [Hobby Vercel frontend](https://nagriksaathi-v2.vercel.app) and the [Free Render backend](https://nagriksaathi-api-v2.onrender.com/api/health).
- Public HTTPS, exact-origin CORS and the credential-free Marathi API journey passed. The case exercised recommendations, eligibility parity, explanations, checklist, report, session isolation and reset. Browser control stopped before the interactive hosted walkthrough. Hosted provider credentials and a separately approved live voice smoke remain open. Local V2 voice capability is configured on port 13139.
- V1 production deployments and main stayed unchanged. Vercel generated a V1 preview for the branch push. Actual confirmed spend was $0. F8 remains deferred. [Deployment record and rollback](verification/finale/DEPLOYMENT.md)
