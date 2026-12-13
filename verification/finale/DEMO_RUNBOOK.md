# NagrikSaathi finale demonstration

## Start in the finale checkout

Run in PowerShell with Docker Desktop running. The project name and loopback port isolate this stack from another checkout.

```powershell
Set-Location 'C:/Users/kanga/.codex/worktrees/finale-v2/scalerXwhishper'
git status --short --branch
$env:FINALE_RECOMMENDATIONS = 'true'
$env:FINALE_EXPLANATIONS = 'true'
$env:FINALE_ACTIONS = 'true'
$env:FINALE_SHORT_SPEECH = 'true'
$env:FINALE_REPORT = 'true'
$env:VITE_FINALE_VOICE_LOOP = 'true'
$env:VITE_FINALE_VOICE_UI = 'true'
$env:VITE_FINALE_REPORT = 'true'
$finaleCompose = @('-p','nagriksaathi-finale-demo','-f','compose.yaml','-f','verification/finale/compose.ports.yaml')
foreach ($name in 'SARVAM_API_KEY','CLOUDFLARE_ACCOUNT_ID','CLOUDFLARE_API_TOKEN') {
    [Environment]::SetEnvironmentVariable($name, $null, 'Process')
}
$finaleEnv = '.env.example'
docker compose --env-file $finaleEnv @finaleCompose up --build --detach --wait
Invoke-RestMethod http://127.0.0.1:13139/api/health
Invoke-RestMethod http://127.0.0.1:13139/api/voice/status
```

Open [local NagrikSaathi](http://127.0.0.1:13139). Health should return `ok`. The example environment supports offline, deterministic text, the bundled audio guides, and the report. Speech recognition and synthesis report unavailable with this environment.

For an owner-run live session, replace `$finaleEnv` with the absolute path to an existing private environment file and repeat `docker compose up` and the health checks above. `SARVAM_API_KEY` enables Saaras v4 recognition and Bulbul v3 speech. `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` together enable Workers AI interpretation and retrieval. Cloudflare is optional for the scripted pension journey. Keep these values on the API and out of the demo screen, screenshots and logs. Both voice capabilities should report available before starting the live walkthrough.

## Marathi walkthrough

Use a fictional 68-year-old Maharashtra resident who has lived there 20 years, is on the BPL list and receives no other monthly government assistance.

1. Select **मराठी** from the language menu. Read the Sarvam consent, check it, and start continuous voice.
2. Ask **मला कोणती पेन्शन योजना मिळू शकते?** Review and confirm the transcript.
3. Answer each question as it is asked. Example replies are **माझं वय ६८ वर्षं आहे**, **मी महाराष्ट्रात राहतो**, **हो** for BPL, **नाही** for other monthly government assistance, and **२०** for years of residence. Confirm each transcript.
4. Show the ranked candidates. Shravan Bal and IGNOAPS can both be preliminary matches. Select IGNOAPS by name or, for the expected ordering, **दुसरी योजना दाखवा**. Ask **कारण सांगा**, then **माझी पात्रता दाखवा**. The app shows a preliminary result with rule evidence.
5. Say **कागदपत्रे दाखवा**. Show required and suggested documents and the official links. Say **माझा अहवाल तयार करा**. The report preview opens and continuous voice pauses.
6. Choose **छापा / PDF म्हणून जतन करा**, then confirm the print dialog. Choose browser **Save as PDF** or cancel. Return to the conversation and explicitly restart continuous voice if desired.
7. Say **नवीन संवाद सुरू करा**, confirm the transcript and then confirm the reset. The welcome screen should return.

## Recover during the demo

- For a recognition error or an inaccurate transcript, cancel or edit the transcript and retry. Use tap-to-talk if continuous voice stops. Use the text conversation if recognition remains unavailable.
- If spoken playback fails, use the visible grounded answer and official links. Retry playback if offered or keep the conversation in text.
- If the service is still connecting, wait for health or use **Retry**. The bundled spoken guides remain available.
- To stop the local stack, run `docker compose --env-file $finaleEnv @finaleCompose down`. For the stable submitted release, open the [submitted NagrikSaathi site](https://nagriksaathi-eta.vercel.app). See [ROLLBACK.md](ROLLBACK.md) for individual switches.
