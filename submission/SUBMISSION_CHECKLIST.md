# NagrikSaathi submission checklist

## Release links

| Item | Status |
| --- | --- |
| GitHub repository | [srini526/nagrikSathi](https://github.com/srini526/nagrikSathi) |
| Live frontend | Pending verified Vercel deployment |
| Live backend | Pending verified Render deployment |

## Materials

- [x] [Project description](PROJECT_DESCRIPTION.md)
- [x] [Two-to-three-minute demo script](DEMO_SCRIPT.md)
- [x] [Technical architecture](TECHNICAL_ARCHITECTURE.md)
- [x] [Project README](../README.md)
- [x] [Local production-build screenshots](../README.md#screenshots)
- [ ] Hosted screenshots from the verified public app, including the voice reply and mobile checklist
- [ ] Demo video recording and upload

## Hosted verification

- [ ] Confirm public HTTPS health, scheme listing, voice status, session creation, and chat on Render.
- [ ] Verify the Vercel build, fonts, and all three bundled spoken guides. Check exact-origin JSON and audio preflights, deny unapproved origins, and confirm HTTPS and microphone permission.
- [ ] Check Render ingress handling and process-wide abuse limits. Confirm that arbitrary forwarded headers do not establish a different client identity.
- [ ] Run the Chrome synthetic-mic journey from consent, recognition, and transcript confirmation through Cloudflare-backed guidance and Sarvam playback. Complete eligibility, checklist, official source verification, and reset.
- [ ] Verify text fallback, degraded guidance, and expired-session or restart recovery. Record cold-start latency separately from warm STT, chat, TTS, and recording-to-playback timings.

## Manual checks and submission

- [ ] Record through a physical microphone with consent using a non-sensitive phrase.
- [ ] Listen to the Marathi or Hindi guide and generated reply and check intelligibility.
- [ ] Run the flow on a physical smartphone.
- [ ] Verify navigation, recording status, transcript review, and checklist interaction with a screen reader.
- [ ] Submit through the hackathon portal after explicit authorization.
