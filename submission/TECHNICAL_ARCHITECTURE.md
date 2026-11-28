# NagrikSaathi technical architecture

The release targets Vercel for the React, Vite, and TypeScript browser client and Render for the FastAPI Docker service. The browser uses the build-time `VITE_API_URL` and sends requests over HTTPS. The Render service uses the locked Python 3.12 runtime and the image's non-root, single-worker Uvicorn command. Use one instance and ephemeral storage for the public FAISS cache.

```mermaid
flowchart LR
    subgraph Client["Vercel frontend"]
        UI["React UI, MediaRecorder, and audio playback"]
    end
    subgraph Backend["Render Docker backend"]
        API["FastAPI and request limits"]
        Audio["FFmpeg and FFprobe"]
        Session["Bounded in-memory conversation store"]
        Graph["LangGraph workflow"]
        Retrieval["LangChain FAISS and local retrieval"]
        Rules["Deterministic eligibility and checklist services"]
        Catalog["Validated Maharashtra scheme catalog"]
    end
    Sarvam["Sarvam Saaras v4 and Bulbul v3"]
    LLM["Cloudflare Workers AI GPT-OSS"]
    BGE["Cloudflare Workers AI BGE-M3"]
    UI <-->|"HTTPS audio, JSON, and WAV"| API
    API -->|"Validate and normalize"| Audio
    API <-->|"Recognition and synthesis"| Sarvam
    API <--> Session
    API --> Graph
    Graph <-->|"Screened input and approved wording"| LLM
    Graph --> Retrieval
    Retrieval <-->|"Build index and embed queries"| BGE
    Retrieval --> Catalog
    Graph --> Rules
    Rules --> Catalog
    Graph -->|"Grounded response and citations"| API
```

## Voice conversation sequence

```mermaid
sequenceDiagram
    actor Citizen
    participant Browser
    participant API as FastAPI
    participant Sarvam
    participant Graph as LangGraph
    participant AI as Cloudflare Workers AI
    participant Catalog as Catalog and deterministic rules
    Citizen->>Browser: Choose language and consent to audio processing
    Browser-->>Citizen: Play bundled spoken instructions on request
    Citizen->>Browser: Start and finish recording
    Browser->>API: POST /api/voice/transcribe with raw audio
    API->>API: Validate format and duration and normalize with FFmpeg
    API->>Sarvam: Request Saaras v4 transcription
    Sarvam-->>API: Transcript and detected language
    API-->>Browser: Editable transcript
    Citizen->>Browser: Review and confirm transcript
    opt Session needed
        Browser->>API: POST /api/conversations
        API-->>Browser: Conversation ID and expiry
    end
    Browser->>API: POST /api/chat with confirmed text and chosen language
    API->>Graph: Validate message and load session context
    alt Provider access available
        Graph->>AI: Request classification, wording, or embeddings as needed
        AI-->>Graph: Validated provider output
    else Provider or index unavailable
        Graph->>Graph: Use local matching and reply templates
    end
    Graph->>Catalog: Retrieve evidence and apply rules as needed
    Catalog-->>Graph: Scheme facts, criteria, documents, and citations
    Graph-->>API: Display text, speech text, and structured evidence
    API-->>Browser: Grounded reply and X-Voice-Response-Id
    Browser-->>Citizen: Display reply and official sources
    Browser->>API: POST /api/voice/synthesize with conversation and reply IDs
    API->>API: Authorize against latest reply and check cache
    opt Audio cache miss
        API->>Sarvam: Request Bulbul v3 synthesis of approved speech text
        Sarvam-->>API: WAV audio
    end
    API-->>Browser: WAV audio for playback and replay
```

## APIs and data

| Endpoint | Behavior |
| --- | --- |
| `GET /api/health` | HTTP 200 when the service is ready, independent of provider availability |
| `GET /api/schemes` and `GET /api/schemes/{scheme_id}` | Catalog summaries, scheme rules, evidence, application steps, and source qualifications |
| `POST /api/eligibility/check` and `POST /api/checklist/generate` | Evaluate applicant facts or choose relevant documents using the scheme and available route and district information |
| `POST /api/conversations` | HTTP 201 with a generated conversation ID and idle expiry |
| `POST /api/chat` | JSON with intent, language, display and speech text, structured eligibility and checklist evidence, sources, and status. The latest reply ID is returned as a response header when available. |
| `DELETE /api/conversations/{conversation_id}` | HTTP 204 and deletion of the active session |
| `GET /api/voice/status` | Reports speech capabilities, accepted formats, and upload limits |
| `POST /api/voice/transcribe` | Accepts raw WebM, Ogg, MP4, or WAV with the matching content type. Returns transcript and available language metadata. |
| `POST /api/voice/synthesize` | Accepts a conversation ID and current reply ID. Returns WAV for the matching reply. |

The checked-in catalog supplies scheme facts and citations. The graph uses the same deterministic services as the eligibility and checklist endpoints. It asks for missing facts and returns manual verification for relevant published conflicts. FAISS indexes public catalog sections and reuses a fingerprinted index when the catalog and model match. A missing cache rebuilds on demand. Neither the index nor the model determines the eligibility result.

## Privacy and recovery

- Audio is processed in memory and sent to Sarvam after consent. The browser stops recording before review and sends chat only after confirmation. Raw audio may contain anything the user said, so the interface asks users to leave private details out of recordings.
- The backend screens detected private data before sending confirmed text to Cloudflare. Session state contains limited applicant facts, intent history, and the latest repeatable reply. Audio caches are bounded and synthesis is scoped to that reply.
- JSON and audio size, decoded duration, deadlines, and per-client and process-wide budgets limit provider work. The service uses server-side credentials and avoids access logging of conversation IDs.
- Known speech failures surface a retry or text fallback. Provider failures can return degraded local guidance with real citations. After session expiration or restart, the client opens a new session and retries the current message once. Previously entered facts may need to be provided again.
- Render terminates public TLS. Set the exact Vercel origin for CORS and verify trusted ingress peers before accepting forwarding headers. The REST API is unauthenticated. Rate and concurrency ceilings are enforced by the single backend process.

See the [README](../README.md#deploy-to-render-and-vercel) for hosting settings and the [submission checklist](SUBMISSION_CHECKLIST.md) for verified deployment status.
