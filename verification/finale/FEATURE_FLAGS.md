# Finale feature configuration

All flags default to `false`. The Compose build arguments feed the frontend build. The API reads its flags at process startup.

| Capability | API runtime | Frontend build |
| --- | --- | --- |
| Guided multi-scheme recommendations | `FINALE_RECOMMENDATIONS=true` | |
| Deterministic eligibility explanations | `FINALE_EXPLANATIONS=true` | |
| Validated conversation actions | `FINALE_ACTIONS=true` | |
| Continuous voice | Speech capabilities require configured Sarvam | `VITE_FINALE_VOICE_LOOP=true` |
| Short spoken responses | `FINALE_SHORT_SPEECH=true` | |
| Focused voice interface | `FINALE_ACTIONS=true` exposes applicant progress and shortcuts | `VITE_FINALE_VOICE_UI=true` |
| Assistance report | `FINALE_REPORT=true`. `FINALE_ACTIONS=true` enables the preview command. | `VITE_FINALE_REPORT=true` |

Compose uses a same-origin API proxy. The independently built frontend also accepts a public `VITE_API_URL` for a separate API with matching CORS origins. Keep provider credentials in the backend environment. The backend's report switch controls the read endpoint, while the frontend switch controls the interface. Rollback commands for both layers are in [ROLLBACK.md](ROLLBACK.md).
