# Local rollback

Use the same `$finaleEnv` and `$finaleCompose` settings from the [demo runbook](DEMO_RUNBOOK.md). In the shell that starts Compose, set the relevant variable to `false`.

| Capability | Switch to disable |
| --- | --- |
| Guided recommendations | `FINALE_RECOMMENDATIONS` |
| Explanations in chat | `FINALE_EXPLANATIONS` |
| Validated conversation actions | `FINALE_ACTIONS` |
| Short speech | `FINALE_SHORT_SPEECH` |
| Continuous voice | `VITE_FINALE_VOICE_LOOP` |
| Focused voice redesign | `VITE_FINALE_VOICE_UI` |
| Report preview and export | `FINALE_REPORT` and `VITE_FINALE_REPORT` |

For an API-only change, restart the API with its new environment. Recreation clears the in-memory sessions.

```powershell
docker compose --env-file $finaleEnv @finaleCompose up --detach --wait --force-recreate backend
```

For a frontend switch, rebuild the frontend and hard-refresh the browser. For report rollback, set both report switches to `false` and run the full-stack rebuild.

```powershell
docker compose --env-file $finaleEnv @finaleCompose up --build --detach --wait
```

For full fallback, set all eight switches to `false` and rebuild, or stop the local stack and use the stable submitted release. The stable hosted application was published at `48830012dcb85bf4287151feb1afa495f591cae3`. [Submitted site](https://nagriksaathi-eta.vercel.app)
