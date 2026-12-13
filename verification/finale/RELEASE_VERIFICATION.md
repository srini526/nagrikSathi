# Finale release verification

13 December 2026 · finale-v2 · Application commit `f2ddf11b920b3bec9cbb3d0a4b440c5b4109c964`

## Automated gate

| Gate | Command or check | Result |
| --- | --- | --- |
| Windows backend | In `backend/`, `uv run --locked --offline python -m pytest -q --tb=short` | 222 passed, one existing LangChain FAISS deprecation warning |
| Linux backend | `docker run --rm --network none --mount "type=bind,source=$((Resolve-Path backend).Path),target=/src,readonly" --workdir /src nagriksaathi-finale-qa:local python -m pytest -q --tb=short -p no:cacheprovider` | 222 passed, same warning |
| Dependency locks | `uv lock --check --offline`, `uv sync --locked --offline`, `npm.cmd ci --ignore-scripts --no-audit --no-fund --prefer-offline` | uv resolved 68 packages and checked 66 installed packages. npm installed 94 packages. Both committed locks matched F6. |
| Full frontend | `npm.cmd test` and `npm.cmd run typecheck` | 78 tests passed across six files. TypeScript passed. |
| Production builds | `npm.cmd run build` with `VITE_API_URL=/` and the three frontend flags off, then with the flags on and HTTPS test value `https://example.invalid` | Both passed. Compose also built and served the default and enabled same-origin builds. |
| Default credential-free Compose | `docker compose -p nagriksaathi-finale-default -f compose.yaml -f .release-check/finale-disabled-ports.yaml up --build --detach --wait` | Healthy on loopback port 13140 with no dotenv, provider credentials or prebuilt index. The test override changed only the published port. All five API runtime switches were false. |
| Enabled credential-free Compose | Same stack recipe as the [demo runbook](DEMO_RUNBOOK.md) with project `nagriksaathi-finale-q7` | Healthy on port 13139. All five API switches were true. Browser observed all three build-time features. |

The Linux test image used the finale Compose backend and pytest dependencies exported with `uv export --directory backend --only-dev --no-hashes --no-header --locked --offline`, installed with the pinned Dockerfile uv version and `uv pip install --no-deps`. The first offline Windows sync needed fresh locked wheels. After the locked package download, the offline sync and full test suite passed. F9 made zero paid provider calls.

## Browser checks

- **Flags off.** The default stack decoded all three bundled guides, returned the three original scheme cards, calculated preliminary IGNOAPS eligibility, showed official citations and printed the existing checklist. The report endpoint returned 403. Both speech capabilities reported unavailable.
- **Flags on.** Chrome selected Marathi, required consent, ran continuous voice with manual transcript review, interrupted playback once, asked contextual questions, ranked three schemes, selected IGNOAPS, answered a separate why question, opened the assessment and checklist, prepared a report, confirmed printing, returned to the conversation, and confirmed a voice reset. The eligible state was `potentially_eligible` and the explained assessment matched the direct eligibility endpoint. Reset returned 204 and the old ID returned 404.
- **Voice and recovery.** The journey observed 12 STT fixture requests, 10 WAV fixture requests and 12 acquired and released microphone tracks with zero overlaps. The microphone was released during playback and the report. The 1,200 ms silence threshold was unchanged. The frontend and API suites covered silence, cancellation, consent, provider timeout and network failure recovery, session expiry, privacy screening, applicant isolation, and manual voice and text fallbacks.
- **Report.** A separate live local API with a three-second TTL returned 409 while a fresh session needed scheme selection and 404 after eviction. The F7 gate covered complete and incomplete assessments, missing scheme selection, corrections, another applicant, reset, expiry, unsupported commands and the report flag off. Tests verified `no-store`, no TTL renewal, preliminary eligibility parity, official links and required versus suggested documents. The Chrome fixture checked print authorization and generated PDFs via the native print layout. Visual inspection covered nine A4 pages across fictional Marathi, Hindi and English examples. The Marathi PDF below uses a fictional applicant.
- **Automated accessibility.** F6 found zero WCAG 2.0/2.1 A/AA axe violations across 12 sampled locale and viewport combinations. F7 found zero across six report combinations in English, Hindi and Marathi at 320 and 1366 CSS pixels. Physical microphone, human listening, real smartphone, native dialog interaction and manual screen reader remain open. [Owner checklist](MANUAL_QA.md)

## Reproduce browser checks

From the finale worktree, start the stack from the [runbook](DEMO_RUNBOOK.md) on port 13139. Set `FINALE_PLAYWRIGHT` to a local Playwright installation, `FINALE_CHROME` to the local Chrome executable, and `FINALE_AXE` to the local axe-core script if they are not available to Node's standard resolution and Playwright's bundled Chromium. These are verification tools outside the application dependencies.

```powershell
node verification/finale/browser/voice-journey.cjs f9
node verification/finale/browser/report-print.cjs
```

Run the two enabled checks in separate stacks or at least one minute apart to stay within the API's ordinary local request budget. For the default smoke, stop the enabled stack, clear the eight finale switches and use the same port or an isolated alternative. Start Compose with no private environment file, then run the smoke against that address.

```powershell
$env:FINALE_URL = 'http://127.0.0.1:13139'
node verification/finale/browser/default-smoke.cjs
```

## Pitch metrics

- Baseline F0 had 146 backend and 29 frontend tests. The finale has 222 backend and 78 frontend tests, with the backend suite passing independently on Windows and Linux.
- The catalog covers three schemes: Shravan Bal, IGNOAPS and Sanjay Gandhi Niradhar. The interface supports Marathi, Hindi and English, plus code-mixed commands.
- The validated action contract covers 10 actions: recommendations, assessment, checklist, application guidance, applicant summary, report preview, replay, language change, return home and reset confirmation. Reviewed scheme selection uses the existing assessment flow.
- F5 measured a median of 4.284 seconds before and 1.910 seconds after, a reduction of about 55.4% across three paired workloads. The measured interval ran from STT submission to WAV receipt and excluded recording, transcript review and browser playback. Those measurements describe the three tested API workloads. Production-scale latency, statistical significance and human accessibility remain unverified.

## Evidence and freeze

- [Marathi welcome](marathi-welcome.png), [voice recommendations](marathi-voice-recommendations.png) and [voice checklist](marathi-voice-checklist.png)
- [Desktop report](report-desktop.png), [320 px report](report-mobile.png) and [fictional A4 report](fictional-citizen-report-mr.pdf)
- [Feature flags](FEATURE_FLAGS.md) and [independent rollback](ROLLBACK.md)

The F9 release candidate is the commit that adds this verification record. Retrieve its SHA with `git log -1 --format=%H -- verification/finale/RELEASE_VERIFICATION.md`. The application is fixed at the F7 SHA above. The local submitted main ref was `727c7c341ea27840d2835344ca993483b3446d9d` before and after the checks. The existing hosted release received no deployment or configuration changes. F8 is deferred.
