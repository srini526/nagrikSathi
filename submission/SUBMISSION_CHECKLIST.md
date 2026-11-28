# NagrikSaathi submission checklist

## Release links

| Item | Status |
| --- | --- |
| GitHub repository | [srini526/nagrikSathi](https://github.com/srini526/nagrikSathi) |
| Live frontend | Pending verified Vercel deployment |
| Live backend | [Render API health](https://nagriksaathi-api.onrender.com/api/health) · Text fallback verified |

## Materials

- [x] [Project description](PROJECT_DESCRIPTION.md)
- [x] [Two-to-three-minute demo script](DEMO_SCRIPT.md)
- [x] [Technical architecture](TECHNICAL_ARCHITECTURE.md)
- [x] [Project README](../README.md)
- [x] [Local production-build screenshots](../README.md#screenshots)
- [ ] Hosted screenshots from the verified public app, including the voice reply and mobile checklist
- [ ] Demo video recording and upload

## Hosted verification

- [x] Confirm public HTTPS health, scheme listing, voice status, session creation, and credential-free text chat on Render.
- [ ] Configure the Render root directory, application health path, and runtime provider credentials in the existing service.
- [ ] Verify the Vercel build, fonts, and all three bundled spoken guides. Check exact-origin JSON and audio preflights, deny unapproved origins, and confirm HTTPS and microphone permission.
- [x] Check that an unapproved origin is denied and varying forwarded headers cannot evade the hosted session budget.
- [ ] Verify process-wide ceilings remain available under the final ingress configuration.
- [ ] Run the Chrome synthetic-mic journey from consent, recognition, and transcript confirmation through Cloudflare-backed guidance and Sarvam playback. Complete eligibility, checklist, official source verification, and reset.
- [ ] Verify text fallback, degraded guidance, and expired-session or restart recovery. Record cold-start latency separately from warm STT, chat, TTS, and recording-to-playback timings.

## Manual checks and submission

- [ ] Record through a physical microphone with consent using a non-sensitive phrase.
- [ ] Listen to the Marathi or Hindi guide and generated reply and check intelligibility.
- [ ] Run the flow on a physical smartphone.
- [ ] Verify navigation, recording status, transcript review, and checklist interaction with a screen reader.
- [ ] Submit through the hackathon portal after explicit authorization.
