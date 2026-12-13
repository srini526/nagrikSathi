from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from langgraph.errors import GraphRecursionError

from .actions import is_report_request
from .language import LANGUAGE_CODE_PATTERN
from .report import CitizenReport, build_report
from .models import ChatRequest, ChatResponse, ConversationCreated, ConversationID, Intent, Language, ReplayResponse
from .providers import continuous_voice
from .sessions import VOICE_RESPONSE_HEADER, SessionExpired, SessionNotFound, SessionsBusy

from .timing import collect_timings, server_timing

router = APIRouter(prefix='/api')
SESSION_ERRORS = {404: {'description': 'Unknown, deleted or evicted conversation'}, 410: {'description': 'Expired conversation'}}
NO_STORE = {'Cache-Control': 'no-store'}


@router.post('/conversations', status_code=201, responses={503: {'description': 'All conversation slots are in use'}})
async def create_conversation(request: Request, response: Response) -> ConversationCreated:
    sessions = request.app.state.chat_sessions
    response.headers['Cache-Control'] = 'no-store'
    try:
        return ConversationCreated(conversation_id=sessions.create(), expires_in_seconds=sessions.ttl)
    except SessionsBusy:
        raise HTTPException(503, 'All conversation slots are in use. Try again shortly.') from None


async def continuous_request(continuous: bool = False):
    token = continuous_voice.set(continuous)
    try:
        yield
    finally:
        continuous_voice.reset(token)


@router.post('/chat', dependencies=[Depends(continuous_request)],
             responses={**SESSION_ERRORS, 503: {'description': 'Conversation processing unavailable'}})
async def chat(
    body: ChatRequest, request: Request, response: Response,
    speech_language_code: Annotated[str | None, Query(pattern=LANGUAGE_CODE_PATTERN)] = None,
    speech_language_probability: Annotated[float | None, Query(ge=0, le=1)] = None,
) -> ChatResponse:
    response.headers['Cache-Control'] = 'no-store'
    try:
        settings = request.app.state.settings
        report_request = settings.finale_actions and settings.finale_report and is_report_request(body.message)
        async with request.app.state.chat_sessions.use(body.conversation_id, touch=not report_request) as session:
            with collect_timings() as timings:
                context, reply = await request.app.state.chat_graph.turn(
                    body, session.context, speech_language_code=speech_language_code,
                    speech_language_probability=speech_language_probability,
                )
            if timings:
                response.headers['Server-Timing'] = server_timing(timings)
            request.app.state.chat_sessions.require(body.conversation_id)
            previous = session.voice_reply
            if (settings.finale_actions and reply.intent == Intent.REPEAT and previous
                    and previous.language == reply.language):
                if session.context['language'] != context['language']:
                    session.context = session.context | {'language': context['language']}
                response.headers[VOICE_RESPONSE_HEADER] = previous.id
                return reply.model_copy(update={
                    'display_text': previous.text, 'speech_text': previous.text, 'language': previous.language,
                    'ui_actions': (ReplayResponse(type='replay_response'),),
                })
            if reply.intent == Intent.REPORT or any(action.type == 'navigate_home' for action in reply.ui_actions):
                if session.context['language'] != context['language']:
                    session.context = session.context | {'language': context['language']}
                return reply
            session.context = context
            if response_id := session.set_voice_reply(reply):
                response.headers[VOICE_RESPONSE_HEADER] = response_id
            if previous and previous != session.voice_reply:
                request.app.state.voice.discard_audio(previous.id)
            return reply
    except SessionExpired:
        raise HTTPException(410, 'Conversation expired. Start a new conversation.', headers=NO_STORE) from None
    except SessionNotFound:
        raise HTTPException(404, 'Conversation not found. Start a new conversation.', headers=NO_STORE) from None
    except (GraphRecursionError, ValueError):
        raise HTTPException(503, 'Conversation processing is temporarily unavailable.') from None


@router.get('/conversations/{conversation_id}/report', responses=SESSION_ERRORS)
async def citizen_report(conversation_id: ConversationID, language: Language, request: Request,
                         response: Response) -> CitizenReport:
    if not request.app.state.settings.finale_report:
        raise HTTPException(403, 'Report preview is disabled.', headers=NO_STORE)
    try:
        async with request.app.state.chat_sessions.use(conversation_id, touch=False) as session:
            report = build_report(request.app.state.knowledge_base, session.context, language)
            if report is None:
                raise HTTPException(409, 'Select a scheme for the current applicant.', headers=NO_STORE)
            response.headers.update(NO_STORE)
            return report
    except SessionExpired:
        raise HTTPException(410, 'Conversation expired.', headers=NO_STORE) from None
    except SessionNotFound:
        raise HTTPException(404, 'Conversation not found.', headers=NO_STORE) from None


@router.get('/conversations/{conversation_id}', status_code=204, responses=SESSION_ERRORS)
async def conversation_status(conversation_id: ConversationID, request: Request) -> Response:
    try:
        request.app.state.chat_sessions.require(conversation_id)
    except SessionExpired:
        raise HTTPException(410, 'Conversation expired.', headers=NO_STORE) from None
    except SessionNotFound:
        raise HTTPException(404, 'Conversation not found.', headers=NO_STORE) from None
    return Response(status_code=204, headers=NO_STORE)


@router.delete('/conversations/{conversation_id}', status_code=204, responses=SESSION_ERRORS)
async def delete_conversation(conversation_id: ConversationID, request: Request) -> Response:
    try:
        await request.app.state.chat_sessions.delete(conversation_id)
    except SessionExpired:
        raise HTTPException(410, 'Conversation expired.') from None
    except SessionNotFound:
        raise HTTPException(404, 'Conversation not found.') from None
    return Response(status_code=204, headers={'Cache-Control': 'no-store'})
