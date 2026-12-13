from enum import StrEnum
from typing import Annotated, Literal, TypedDict

from langchain_core.documents import Document
from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from schemes.models import Applicant, Assessment, Benefit, Checklist, Evidence, InputField, Limitation, Source

Language = Literal['en', 'hi', 'mr']
InputLanguage = Language | Literal['unsupported']
DetectedLanguage = InputLanguage | Literal['mixed', 'ambiguous']
ConversationID = Annotated[str, Field(pattern=r'^[A-Za-z0-9_-]{32}$')]
SchemeID = Literal['shravan_bal', 'ignoaps', 'sanjay_gandhi']


class Intent(StrEnum):
    GREETING = 'greeting'
    DISCOVERY = 'scheme_discovery'
    INFORMATION = 'scheme_information'
    CRITERIA = 'eligibility_criteria'
    ELIGIBILITY = 'eligibility_assessment'
    COMPARE = 'scheme_comparison'
    DOCUMENTS = 'required_documents'
    APPLICATION = 'application_procedure'
    BENEFITS = 'benefit_information'
    CHECKLIST = 'checklist_generation'
    LANGUAGE = 'language_switching'
    FOLLOW_UP = 'follow_up'
    REPEAT = 'repeat_previous_response'
    RESET = 'reset_conversation'
    CONFIRM_RESET = 'confirm_reset_conversation'
    REPORT = 'prepare_report'
    UNSUPPORTED = 'unsupported_request'


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class OpenRecommendations(Contract):
    type: Literal['open_recommendations']


class OpenAssessment(Contract):
    type: Literal['open_assessment']
    scheme_id: SchemeID


class OpenChecklist(Contract):
    type: Literal['open_checklist']
    scheme_id: SchemeID


class OpenApplicationGuidance(Contract):
    type: Literal['open_application_guidance']
    scheme_id: SchemeID


class OpenReport(Contract):
    type: Literal['open_report']


class OpenApplicantSummary(Contract):
    type: Literal['open_applicant_summary']
    confirmed_fields: tuple[InputField, ...] = Field(min_length=1, max_length=9)


class ReplayResponse(Contract):
    type: Literal['replay_response']


class ChangeLanguage(Contract):
    type: Literal['change_language']
    language: Language


class NavigateHome(Contract):
    type: Literal['navigate_home']


class RequestResetConfirmation(Contract):
    type: Literal['request_reset_confirmation']


UiAction = Annotated[
    OpenRecommendations | OpenAssessment | OpenChecklist | OpenApplicationGuidance | OpenApplicantSummary
    | OpenReport | ReplayResponse | ChangeLanguage | NavigateHome | RequestResetConfirmation,
    Field(discriminator='type'),
]


class ChatRequest(Contract):
    conversation_id: ConversationID
    message: Annotated[str, Field(min_length=1, max_length=1200)]
    language: Language | None = Field(default=None, description='Dashboard language, used as the final reply fallback.')
    confirm_reset: bool | None = None


class ConversationCreated(Contract):
    conversation_id: ConversationID
    expires_in_seconds: int


class SchemeCard(Contract):
    id: str
    name: str
    description: str
    verified_on: str
    limitations: tuple[Limitation, ...]
    eligibility_criteria: tuple[Evidence, ...]


class SelectedScheme(Contract):
    id: SchemeID
    name: str


class ApplicantProgress(Contract):
    confirmed_fields: tuple[InputField, ...] = ()
    missing_fields: tuple[InputField, ...] = ()
    scheme: SelectedScheme | None = None


class ChatResponse(Contract):
    conversation_id: ConversationID
    intent: Intent
    language: Language
    input_language: InputLanguage | None = Field(default=None, exclude_if=lambda value: value is None)
    code_mixed: bool = Field(default=False, exclude_if=lambda value: not value)
    display_text: str = Field(min_length=1)
    speech_text: str = Field(min_length=1, pattern=r'^[^\[\]`*_#<>\r\n]+$')
    scheme_ids: tuple[str, ...] = ()
    active_scheme_id: SchemeID | None = None
    applicant_changed: bool = False
    screening_changed: bool = False
    scheme_cards: tuple[SchemeCard, ...] = ()
    eligibility: Assessment | None = None
    candidate_assessments: tuple[Assessment, ...] = ()
    checklist: Checklist | None = None
    benefits: tuple[Benefit, ...] = ()
    application_steps: tuple[Evidence, ...] = ()
    sources: tuple[Source, ...] = ()
    suggested_next_question: str | None = None
    needs_clarification: bool = False
    status: Literal['ok', 'degraded', 'unsupported', 'rejected'] = 'ok'

    applicant_progress: ApplicantProgress | None = Field(default=None, exclude_if=lambda progress: progress is None)
    provider_failed: Literal[True] | None = Field(default=None, exclude_if=lambda failed: failed is None)
    ui_actions: tuple[UiAction, ...] = Field(default=(), max_length=1, exclude_if=lambda actions: not actions)

    @model_validator(mode='after')
    def validate_response(self) -> 'ChatResponse':
        if any(term in self.speech_text.casefold() for term in ('http:', 'https:', 'www.', '://')):
            raise ValueError('Speech must not contain URLs')
        if self.scheme_ids != tuple(card.id for card in self.scheme_cards):
            raise ValueError('Scheme IDs must match scheme cards')
        if self.needs_clarification != (self.suggested_next_question is not None):
            raise ValueError('Clarification must include a question')
        if any(result and result.scheme_id not in self.scheme_ids
               for result in (self.eligibility, self.checklist, *self.candidate_assessments)):
            raise ValueError('Assessments and checklists must reference a displayed scheme')
        for action in self.ui_actions:
            if isinstance(action, (OpenAssessment, OpenChecklist, OpenApplicationGuidance)):
                if action.scheme_id != self.active_scheme_id or action.scheme_id not in self.scheme_ids:
                    raise ValueError('Action requires the active displayed scheme')
            if isinstance(action, OpenAssessment) and (not self.eligibility or self.eligibility.scheme_id != action.scheme_id):
                raise ValueError('Action requires a current assessment')
            if isinstance(action, OpenChecklist) and (not self.checklist or self.checklist.scheme_id != action.scheme_id):
                raise ValueError('Action requires a current checklist')
            if isinstance(action, OpenApplicationGuidance) and not self.application_steps:
                raise ValueError('Action requires application guidance')
            if isinstance(action, OpenReport) and self.intent != Intent.REPORT:
                raise ValueError('Report action requires a report request')
            if isinstance(action, OpenRecommendations) and not self.candidate_assessments:
                raise ValueError('Action requires current recommendations')
            if isinstance(action, ChangeLanguage) and action.language != self.language:
                raise ValueError('Action language must match reply')
            if self.status in {'unsupported', 'rejected'}:
                raise ValueError('An unsupported or rejected response cannot authorize an action')
        return self


class Classification(Contract):
    intent: Intent
    detected_language: DetectedLanguage | None = None
    code_mixed: bool = False
    scheme_id: SchemeID | None = None
    continuity: Literal['continue', 'switch', 'new', 'unclear'] = 'unclear'
    eligibility_goal: Literal['criteria', 'personal'] | None = None
    fact_candidates: dict[InputField, JsonValue] = Field(default_factory=dict, max_length=9)
    ambiguity: InputField | Literal['scheme', 'applicant', 'income_period'] | None = None
    reply_language: Language | None = None


class Composition(Contract):
    display_text: str = Field(min_length=1, max_length=650)
    speech_text: str = Field(min_length=1, max_length=420, pattern=r'^[^\[\]`*_#<>\r\n]+$')


class CompositionReview(Contract):
    approved: bool = Field(strict=True)


class Exchange(TypedDict):
    user: str
    assistant: str


class Context(TypedDict):
    language: Language | None
    subject: str
    applicant: Applicant
    district: str | None
    scheme_id: str | None
    pending: InputField | Literal['income_period', 'income_amount', 'applicant', 'scheme'] | None
    pending_income: float | None
    last_intent: Intent | None
    previous_response: ChatResponse | None
    previous_disability_topic: bool
    previous_criteria_overview: bool
    history: tuple[Exchange, ...]
    candidates: tuple[str, ...]
    ambiguities: tuple[str, ...]
    last_assessment: Assessment | None
    last_checklist: Checklist | None
    last_question: str | None
    repeated_question: int


class Turn(TypedDict, total=False):
    conversation_id: ConversationID
    message: str
    ui_language: Language | None
    speech_language_code: str | None
    speech_language_probability: float | None
    confirm_reset: bool | None
    context: Context
    language: Language
    detected_language: InputLanguage | None
    code_mixed: bool
    ambiguous_language: bool
    response_language_requested: bool
    dashboard_language_requested: bool
    unsupported_language: bool
    intent: Intent
    action: Intent
    selected_scheme: str | None
    applicant: Applicant
    missing_information: tuple[InputField, ...]
    documents: tuple[Document, ...]
    assessment: Assessment | None
    candidate_assessments: tuple[Assessment, ...]
    checklist: Checklist | None
    sources: tuple[Source, ...]
    response: ChatResponse
    error: Literal['sensitive_input', 'provider_unavailable', 'retrieval_fallback', 'invalid_provider_output'] | None
    clarify: str | None
    facts_changed: bool
    applicant_changed: bool
    screening_changed: bool
    named_schemes: tuple[str, ...]
    uncertain_schemes: tuple[str, ...]
    details_requested: bool
    replay: bool
    ui_command: Literal['home', 'summary', 'missing_position', 'ambiguous', 'report']
