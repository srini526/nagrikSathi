# NagrikSaathi submission checklist

## Release links

| Item | Status |
| --- | --- |
| GitHub repository | [srini526/nagrikSathi](https://github.com/srini526/nagrikSathi) |
| Live frontend | [NagrikSaathi on Vercel](https://nagriksaathi-eta.vercel.app) |
| Live backend | [Render API health](https://nagriksaathi-api.onrender.com/api/health) |

## Materials

- [x] [Project description](PROJECT_DESCRIPTION.md)
- [x] [Two-to-three-minute demo script](DEMO_SCRIPT.md)
- [x] [Technical architecture](TECHNICAL_ARCHITECTURE.md)
- [x] [Project README](../README.md)
- [x] [Hosted screenshots from the public app](../README.md#screenshots), including mobile playback and checklist
- [ ] Demo video recording and upload

## Hosted verification

- [x] Confirm public HTTPS health, scheme listing, voice status, session creation, and chat on Render.
- [x] Configure the Render root directory, application health path, and runtime provider credentials in the existing service.
- [x] Verify the Vercel build, fonts, and all three bundled spoken guides. Check exact-origin JSON and audio preflights, deny unapproved origins, and confirm HTTPS and synthetic microphone permission.
- [x] Check that an unapproved origin is denied and varying forwarded headers cannot evade the hosted session budget.
- [x] Verify the deployed service retains the process-wide guardrails and one worker on one instance. Automated tests cover the global budgets.
- [x] Run the Chrome synthetic-mic journey from consent, recognition, and transcript confirmation through Cloudflare-backed guidance and Sarvam playback. Complete eligibility, checklist, official source verification, and reset.
- [x] Verify text fallback, degraded guidance, client recovery from a missing hosted session, and session invalidation across a Render redeploy. Record warm STT, chat, TTS, and recording-to-playback timings.
- [x] Record the Render Free idle cold-start measurement separately.

## Manual checks and submission

- [ ] Record through a physical microphone with consent using a non-sensitive phrase.
- [ ] Listen to the Marathi or Hindi guide and generated reply and check intelligibility.
- [ ] Run the flow on a physical smartphone.
- [ ] Verify navigation, recording status, transcript review, and checklist interaction with a screen reader.
- [ ] Submit through the hackathon portal after explicit authorization.
