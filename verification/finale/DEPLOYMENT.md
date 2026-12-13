# F10 finale deployment

**PARTIAL · 13 December 2026.** The mandatory GitHub publication and both isolated public deployments passed. The hosted deterministic journey passed with provider credentials unset. Hosted speech and the full browser walkthrough remain open.

| Target | Release | Result |
| --- | --- | --- |
| [Public GitHub branch](https://github.com/srini526/nagrikSathi/tree/finale-v2) | 871bbbc059616ce30835b575e0760e183c972f3e | Anonymous branch page returned 200 and Git returned the exact SHA. |
| [V2 Vercel frontend](https://nagriksaathi-v2.vercel.app) | 871bbbc059616ce30835b575e0760e183c972f3e | Hobby production deployment succeeded. The GitHub status for this commit identifies the [V2 deployment](https://vercel.com/srinivas-kanagare-js-projects/nagriksaathi-v2/6u2r9hTmYU6Hu6EvSFVWQb1ZQ4Zt). Public HTTPS returned 200 and the bundle targets the V2 API. |
| [V2 Render API](https://nagriksaathi-api-v2.onrender.com/api/health) | 871bbbc059616ce30835b575e0760e183c972f3e | The [Render deployment](https://dashboard.render.com/web/srv-dcf4apetlv9c73cbsv3g/deploys/dep-dcf4aputlv9c73cbt070) is live, with public health returning 200 and status ok. |

## Configuration and isolation

- Render project `nagriksaathi-api-v2` uses one Free Docker instance in Singapore, the `finale-v2` branch, `backend/Dockerfile` with `backend` as its build context, the image's one-worker command and auto-deploy off. Render currently uses its default TCP readiness probe. The application's HTTPS health endpoint was verified separately.
- The enabled runtime switches are `FINALE_RECOMMENDATIONS`, `FINALE_EXPLANATIONS`, `FINALE_ACTIONS`, `FINALE_SHORT_SPEECH` and `FINALE_REPORT`, each set to `true`. `CORS_ORIGINS=https://nagriksaathi-v2.vercel.app`.
- Vercel project `nagriksaathi-v2` uses the Hobby team, `finale-v2` Git source, `frontend` root, Vite, `npm ci`, `npm run build` and `dist`. Its public settings are `VITE_API_URL=https://nagriksaathi-api-v2.onrender.com`, `VITE_FINALE_VOICE_LOOP=true`, `VITE_FINALE_VOICE_UI=true` and `VITE_FINALE_REPORT=true`.
- The V1 Render deployment stayed live at `48830012dcb85bf4287151feb1afa495f591cae3`. Vercel recorded a successful V1 preview for the new branch. V1 production remained on `main` at `727c7c341ea27840d2835344ca993483b3446d9d` and its public JavaScript SHA-256 matched before and after the push. The remote `main` ref stayed at that SHA. Both V1 configs were preserved.
- The preflight secret scan found no matches in 126 tracked paths and 160 branch-only blobs. No provider values went into Git or to Vercel.

## Hosted verification and cost

- Public frontend and backend HTTPS returned 200. The V2 frontend bundle points to V2 Render. CORS allowed the exact V2 frontend origin and rejected an unapproved origin.
- A fictional Marathi candidate completed recommendations, scheme selection, eligibility explanation, checklist and report through the hosted API. The explanation matched the direct deterministic assessment. The report response used no-store, another session could not see it, and reset returned 204 followed by a 404 for the old report.
- The Vercel dashboard showed the production deployment completed. Browser control was stopped before a post-deployment end-to-end browser walkthrough. The browser language switch, browser report interaction, physical microphone, listening, phone and manual screen-reader checks remain open. [Owner manual QA](MANUAL_QA.md)
- Render showed 84.95 of 750 Free instance hours, 4 MB of 5 GB bandwidth, and 0 of 500 pipeline minutes before creation. The Render Free service and Vercel Hobby project incurred $0 in confirmed charges during F10. F10 made zero paid provider requests.
- `SARVAM_API_KEY`, `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` remain unset on V2 Render. The connector exposes existing variable names only. The browser session was stopped before a secure transfer could be completed. The deployed voice status therefore advertises both speech capabilities as unavailable. The local backup has the existing private voice configuration.
- A separate approved live Marathi smoke would use one STT call for up to 10 seconds and one Bulbul v3 call for up to 350 characters, with Cloudflare disabled during the smoke. The estimated Sarvam pay-as-you-go charge is up to ₹1.14 before taxes. [Sarvam pricing](https://docs.sarvam.ai/api/getting-started/pricing)

## Credentialed local fallback

The existing isolated project serves [port 13139](http://127.0.0.1:13139/). The local API advertised both speech capabilities, and the refreshed browser showed the consent checkbox. The physical microphone and live voice quality remain owner checks. Use a private file that already contains the provider values and keep its contents out of the shell output, screenshots and Git.

```powershell
Set-Location 'C:/Users/kanga/.codex/worktrees/finale-v2/scalerXwhishper'
$flags = 'FINALE_RECOMMENDATIONS', 'FINALE_EXPLANATIONS', 'FINALE_ACTIONS',
         'FINALE_SHORT_SPEECH', 'FINALE_REPORT', 'VITE_FINALE_VOICE_LOOP',
         'VITE_FINALE_VOICE_UI', 'VITE_FINALE_REPORT'
$flags | ForEach-Object { Set-Item -LiteralPath "Env:$_" -Value 'true' }
'SARVAM_API_KEY', 'CLOUDFLARE_ACCOUNT_ID', 'CLOUDFLARE_API_TOKEN' |
    ForEach-Object { Remove-Item -LiteralPath "Env:$_" -ErrorAction SilentlyContinue }
$finalePrivateEnv = Read-Host 'Absolute path to the existing private backend environment file'
docker compose --env-file $finalePrivateEnv -p nagriksaathi-finale-demo -f compose.yaml -f verification/finale/compose.ports.yaml up --build --detach --wait
Invoke-RestMethod http://127.0.0.1:13139/api/health
Invoke-RestMethod http://127.0.0.1:13139/api/voice/status
```

Refresh the local demo after startup. Review consent before recording and confirm the transcript. Tap-to-talk and text remain available. The [credential-free runbook](DEMO_RUNBOOK.md) is preserved.

## Rollback

Direct the demo audience to the [stable V1 application](https://nagriksaathi-eta.vercel.app) or the local backup. Pause or roll back only V2 resources in their respective dashboards. Render auto-deploy is already off. For a feature rollback, disable its V2 flag and redeploy that service or rebuild the V2 site. Restore the accepted V2 configuration using [FEATURE_FLAGS.md](FEATURE_FLAGS.md) and [ROLLBACK.md](ROLLBACK.md). Keep the public branch available for judging.
