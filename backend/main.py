import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from chat.api import router as chat_router
from chat.graph import ConversationGraph
from chat.providers import Settings, WorkersAI, WorkersEmbeddings
from chat.retrieval import SchemeRetriever
from chat.sessions import VOICE_RESPONSE_HEADER, Sessions
from request_limits import CHAT_BUDGETS, RequestBudget, RequestLimits
from schemes.api import router
from schemes.knowledge import load_knowledge_base
from voice.api import VoiceService, router as voice_router
from voice.provider import Sarvam, VoiceSettings

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:4173,http://127.0.0.1:4173"
)
allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
    if origin.strip()
]

@asynccontextmanager
async def lifespan(app: FastAPI):
    knowledge = load_knowledge_base()
    app.state.knowledge_base = knowledge
    settings = Settings()
    app.state.settings = settings
    app.state.request_budgets = {path: RequestBudget(*limits) for path, limits in CHAT_BUDGETS.items()}
    async with httpx.AsyncClient(follow_redirects=False) as client:
        provider = WorkersAI(settings, client)
        retrieval = SchemeRetriever(knowledge, settings, WorkersEmbeddings(provider))
        app.state.chat_graph = ConversationGraph(knowledge, retrieval, provider, settings)
        app.state.voice = VoiceService(Sarvam(VoiceSettings(), client))
        app.state.chat_sessions = Sessions(settings, app.state.voice.discard_audio)
        yield


app = FastAPI(title="NagrikSaathi", lifespan=lifespan)
app.add_middleware(RequestLimits)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
    expose_headers=[VOICE_RESPONSE_HEADER, "Server-Timing"],
)
app.include_router(router)
app.include_router(chat_router)
app.include_router(voice_router)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    # Validation errors can include the raw input or an arbitrary field name.
    issues = [
        {
            "loc": issue["loc"][:-1] if issue["type"] == "extra_forbidden" else issue["loc"],
            "msg": issue["msg"],
            "type": issue["type"],
        }
        for issue in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": issues})


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
