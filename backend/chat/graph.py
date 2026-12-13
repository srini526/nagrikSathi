import json
import re
from typing import Literal

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError

from schemes.checklists import generate_checklist
from schemes.eligibility import assess
from schemes.knowledge import KnowledgeBase
from schemes.models import Applicant, Assessment, AssessmentStatus, BeneficiaryCategory, ChecklistRequest, InputField

from .actions import HOME, NEGATED, POSITION, POSITIONS, SUMMARY, control_response, data_action, is_report_request, local_action_intent, requested_artifacts
from .interpret import (
    DETAIL, INJECTION, NEW_SEARCH, PERSONAL, SENSITIVE, UNCERTAIN, Facts, applicant_with_facts, has_any,
    local_intent, parse_facts, plain_digits,
)
from .language import detect_input, mix_english, response_request, without_language_suffix
from .models import ChangeLanguage, ApplicantProgress, SelectedScheme, ChatRequest, ChatResponse, Classification, Composition, CompositionReview, Context, Intent, SchemeCard, Turn
from .providers import InvalidProviderOutput, ProviderError, Settings, WorkersAI
from .retrieval import SchemeRetriever, normalize
from .timing import time_stage
from .wording import COMPOSE, REVIEW, append_question, assessment_summary, benefit_summary, criteria_parts, document_summary, say, valid_composition

TOPIC = {
    Intent.DISCOVERY: 'eligibility', Intent.INFORMATION: 'eligibility',
    Intent.CRITERIA: 'eligibility', Intent.COMPARE: 'eligibility',
    Intent.ELIGIBILITY: 'eligibility', Intent.DOCUMENTS: 'documents',
    Intent.CHECKLIST: 'documents', Intent.APPLICATION: 'application', Intent.BENEFITS: 'benefits',
}
CLASSIFY = (
    'Interpret the latest Maharashtra pension message in Marathi, Hindi, English or a mixture. '
    'Distinguish published eligibility criteria from personal screening, even when the phrase eligibility criteria is used. '
    'Use scheme_id only for a scheme explicitly referred to in the current message. For pronouns, report continuity continue. '
    'Use scheme_discovery for general exploration and follow_up for answers to a pending question. '
    'Propose only facts the speaker states, with ambiguity when unclear. Some numerals are masked. '
    'Use unsupported_request for unrelated questions, changes to rules, application submission or private data. '
    'Never decide eligibility. For detected_language, identify the language of the latest message alone, '
    'including Romanized Marathi or Hindi. For code-mixing set code_mixed and give the dominant language. '
    'Use unsupported for an identifiable language outside those three languages, ambiguous for short or unclear language.'
)


RANK = {
    AssessmentStatus.POTENTIALLY_ELIGIBLE: 0,
    AssessmentStatus.REQUIRES_MANUAL_VERIFICATION: 1,
    AssessmentStatus.INSUFFICIENT_INFORMATION: 2,
    AssessmentStatus.CRITERIA_NOT_MET: 3,
    AssessmentStatus.OUTSIDE_SUPPORTED_SCOPE: 4,
}


def recommendation_key(result: Assessment) -> tuple:
    # Prefer more complete evidence within a status. Never rank by the payment amount.
    return (RANK[result.status], len(result.missing_information), -len(result.matched_criteria), result.scheme_id)


def discovery_question(results: tuple[Assessment, ...], applicant: Applicant, skip: str | None) -> InputField | None:
    missing = [item.missing_information for item in results
               if item.status == AssessmentStatus.INSUFFICIENT_INFORMATION]
    # The rule tree includes conditional alternatives. Ask broad screening questions
    # before sensitive ones, and only ask about disability when that route applies.
    priority: tuple[InputField, ...] = (
        'age', 'state', 'is_bpl', 'has_other_monthly_government_benefit',
        'maharashtra_residency_years', 'annual_income_inr', 'beneficiary_category', 'disability_percent',
    )
    options = [field for field in priority if getattr(applicant, field) is None
               and any(field in group for group in missing)
               and (field != 'disability_percent' or applicant.beneficiary_category == BeneficiaryCategory.DISABILITY)]
    return min(options, key=lambda field: (field == skip, -sum(field in group for group in missing)), default=None)


def new_context() -> Context:
    return {
        'language': None, 'subject': 'self', 'applicant': Applicant(), 'district': None, 'scheme_id': None,
        'pending': None, 'pending_income': None, 'last_intent': None, 'previous_response': None,
        'previous_disability_topic': False, 'previous_criteria_overview': False,
        'history': (), 'candidates': (), 'ambiguities': (),
        'last_assessment': None, 'last_checklist': None, 'last_question': None, 'repeated_question': 0,
    }


class ConversationGraph:
    def __init__(self, knowledge: KnowledgeBase, retrieval: SchemeRetriever, provider: WorkersAI, settings: Settings):
        self.knowledge = knowledge
        self.retrieval = retrieval
        self.provider = provider
        self.settings = settings

        graph = StateGraph(Turn)
        graph.add_node('validate_input', self.validate_input)
        graph.add_node('classify_and_extract', self.classify_and_extract)
        graph.add_node('retrieve_schemes', self.retrieve_schemes)
        graph.add_node('assess_eligibility', self.assess_eligibility)
        graph.add_node('generate_checklist', self.generate_checklist)
        graph.add_node('generate_response', self.generate_response)
        graph.add_node('validate_response', self.validate_response)
        graph.add_edge(START, 'validate_input')
        graph.add_conditional_edges('validate_input', self.after_input)
        graph.add_conditional_edges('classify_and_extract', self.after_classification)
        graph.add_edge('retrieve_schemes', 'assess_eligibility')
        graph.add_conditional_edges('assess_eligibility', self.after_assessment)
        graph.add_edge('generate_checklist', 'generate_response')
        graph.add_edge('generate_response', 'validate_response')
        graph.add_edge('validate_response', END)
        self.workflow = graph.compile()

    async def turn(self, request: ChatRequest, context: Context, *, speech_language_code: str | None = None,
                   speech_language_probability: float | None = None) -> tuple[Context, ChatResponse]:
        with tracing_context(enabled=False):
            result = await self.workflow.ainvoke({
                'conversation_id': request.conversation_id, 'message': request.message,
                'ui_language': request.language, 'confirm_reset': request.confirm_reset, 'context': context,
                'speech_language_code': speech_language_code, 'speech_language_probability': speech_language_probability,
            }, config={'recursion_limit': 10})
        current, response = result['context'], result['response']
        response = response.model_copy(update={
            'input_language': result.get('detected_language'), 'code_mixed': result.get('code_mixed', False),
        })
        if self.settings.finale_actions:
            progress = ApplicantProgress()
            if current['pending'] != 'applicant':
                confirmed = tuple(current['applicant'].model_dump(exclude_none=True))
                pending = current['pending']
                scheme = self.knowledge.get_scheme(current['scheme_id']) if current['scheme_id'] and pending != 'scheme' else None
                assessment = current['last_assessment']
                if scheme and assessment and assessment.scheme_id == scheme.id:
                    missing = assessment.missing_information
                elif pending in Applicant.model_fields:
                    missing = (pending,)
                else:
                    missing = ()
                progress = ApplicantProgress(confirmed_fields=confirmed,
                    missing_fields=tuple(field for field in missing if field not in confirmed),
                    scheme=SelectedScheme(id=scheme.id, name=getattr(scheme.localization.names, response.language)) if scheme else None,
                )
            response = response.model_copy(update={'applicant_progress': progress})
        return current, response

    def validate_input(self, turn: Turn) -> dict:
        message = plain_digits(turn['message'])
        text = normalize(message)
        detected = detect_input(text, turn.get('speech_language_code'), turn.get('speech_language_probability'))
        requested, dashboard = response_request(text)
        supported = {'en', 'hi', 'mr'}
        language = (requested if requested in supported else None) or (
            detected.language if detected.language in supported else None
        ) or turn['context']['language'] or turn.get('ui_language') or 'en'
        updates = {
            'language': language, 'detected_language': detected.language, 'code_mixed': detected.mixed,
            'ambiguous_language': detected.ambiguous, 'response_language_requested': requested in supported,
            'dashboard_language_requested': dashboard,
        }
        if SENSITIVE.search(message):
            return updates | {'message': '', 'error': 'sensitive_input', 'intent': Intent.UNSUPPORTED}
        if INJECTION.search(normalize(message)) or not normalize(message):
            return updates | {'message': '', 'intent': Intent.UNSUPPORTED}
        if requested == 'unsupported' or detected.language == 'unsupported':
            return updates | {'message': '', 'intent': Intent.UNSUPPORTED, 'unsupported_language': True}
        return updates | {'message': message}

    @staticmethod
    def after_input(turn: Turn) -> Literal['classify_and_extract', 'generate_response']:
        return 'classify_and_extract' if turn['message'] else 'generate_response'

    async def classify_and_extract(self, turn: Turn) -> dict:
        old_context = turn['context']
        context = old_context.copy()
        text = normalize(turn['message'])
        named = self.retrieval.named_schemes(text)
        guided = self.settings.finale_recommendations
        previous = context['previous_response']
        actions = self.settings.finale_actions
        offered = previous.scheme_ids if (guided or actions) and previous and previous.candidate_assessments else ()
        position = POSITION.fullmatch(text) if actions and not named else None
        command_text = without_language_suffix(text) if turn['response_language_requested'] else text
        if actions and self.settings.finale_report and is_report_request(command_text):
            return {'intent': Intent.REPORT, 'action': Intent.REPORT, 'context': context, 'ui_command': 'report'}
        if actions:
            commands = [key for key, pattern in (('home', HOME), ('summary', SUMMARY)) if pattern.fullmatch(command_text)]
            if len(requested_artifacts(text)) > 1 or NEGATED.search(text) or (has_any(text, ('and', 'आणि', 'और')) and sum(
                bool(re.search(pattern, text)) for pattern in (r'reset|start a new|नवीन संवाद', r'home|मुख्य पान', r'repeat|पुन्हा|दोबारा', r'switch|मध्ये बोला')
            ) > 1):
                commands = ['ambiguous']
            if position and POSITIONS[position[1]] >= len(offered) and not position[1].isdigit():
                commands = ['missing_position']
            if commands:
                return {'intent': Intent.FOLLOW_UP, 'action': Intent.FOLLOW_UP,
                        'context': context, 'ui_command': commands[0]}
        if position and POSITIONS[position[1]] < len(offered) and not (
                position[1].isdigit() and text == position[1] and context['pending']):
            named = (offered[POSITIONS[position[1]]],)
        ordinal = bool(position and named)
        if offered and not named:
            for position, phrases in enumerate((
                ('first', 'first one', 'the first one', 'पहिली', 'पहिली योजना', 'पहली', 'पहली योजना', 'pehli'),
                ('second', 'second one', 'the second one', 'दुसरी', 'दुसरी योजना', 'दूसरी', 'दूसरी योजना', 'dusri'),
                ('third', 'third one', 'the third one', 'तिसरी', 'तिसरी योजना', 'तीसरी', 'तीसरी योजना'),
            )):
                if position < len(offered) and text in phrases:
                    ordinal = True
                    named = (offered[position],)
                    break
        uncertain = self.retrieval.fuzzy_schemes(text) if not named else ()
        local_action = local_action_intent(command_text) if actions else None
        intent = Intent.INFORMATION if ordinal else local_action or local_intent(command_text, bool(named))
        switch = turn['response_language_requested']
        language = turn['language']
        if turn['dashboard_language_requested']:
            intent = Intent.LANGUAGE
        if intent == Intent.RESET and (actions or turn.get('confirm_reset') is False):
            intent = Intent.CONFIRM_RESET
        if intent in {Intent.RESET, Intent.REPEAT, Intent.CONFIRM_RESET} or switch and intent is None:
            intent = intent or Intent.LANGUAGE
            return {
                'language': language, 'intent': intent, 'action': intent,
                'context': new_context() if intent == Intent.RESET else context,
            }

        choosing = bool(len(named) == 1 and named[0] in offered and intent == Intent.INFORMATION
                        and (ordinal or any(text == normalize(alias) for alias in self.retrieval.aliases[named[0]])
                             or has_any(text, ('choose', 'select', 'pick', 'निवडा', 'चुनें'))))
        why = self.settings.finale_explanations and bool(
            intent == Intent.ELIGIBILITY and has_any(text, ('why', 'पात्र का', 'का पात्र', 'क्यों', 'kyun', 'kyon'))
            or (context['last_assessment'] or offered) and text in {
                'why', 'why is that', 'explain my result', 'why not', 'का', 'कारण सांगा', 'क्यों', 'क्यों नहीं', 'kyun',
            }
        )
        if choosing or why:
            intent = Intent.ELIGIBILITY
        # A selected name must never become the answer to a pending state question.
        parsing = context | {'pending': None} if (named or why) and context['pending'] == 'state' else context
        facts = parse_facts(turn['message'], parsing)
        if intent == Intent.CRITERIA and facts.subject is None:
            facts = Facts()
        changed_subject = facts.subject is not None and (
            facts.subject != context['subject'] or facts.subject.startswith('other_')
        )
        if changed_subject:
            context.update({key: value for key, value in new_context().items()
                            if key not in {'scheme_id', 'language', 'subject', 'last_intent'}})
            context['subject'] = facts.subject
        clarification = facts.clarification
        try:
            applicant = applicant_with_facts(context['applicant'], facts)
        except ValidationError:
            # A corrected age can invalidate a previously stated residency duration.
            applicant = context['applicant']
            if 'age' in facts.values and 'maharashtra_residency_years' not in facts.values:
                applicant = applicant_with_facts(applicant.model_copy(update={'maharashtra_residency_years': None}), facts)
            else:
                applicant = context['applicant'].model_copy(update={'maharashtra_residency_years': None})
                clarification = 'maharashtra_residency_years'
        facts_changed = (applicant != old_context['applicant'] or changed_subject
                         or bool(facts.district and facts.district != old_context['district']))
        context.update(applicant=applicant, district=facts.district or context['district'])
        if clarification:
            context.update(pending=clarification, pending_income=facts.unconfirmed_income)
        elif facts.values and context['pending'] in {*facts.values, 'income_period', 'income_amount', 'applicant'}:
            if 'annual_income_inr' in facts.values or context['pending'] not in {'income_period', 'income_amount'}:
                context.update(pending=None, pending_income=None)

        pending_scheme = context['pending'] == 'scheme'
        if (not named and turn['ambiguous_language'] and not facts.values and not clarification
                and text in {'ok', 'okay', 'ठीक', 'ठीक है', 'ठीक आहे', 'theek', 'theek hai'} and context['pending']):
            key = ('confirm_scheme' if len(context['candidates']) == 1 else 'choose_scheme') if pending_scheme else context['pending']
            return {'intent': Intent.FOLLOW_UP, 'action': Intent.FOLLOW_UP, 'context': old_context, 'clarify': key}
        if pending_scheme and not named and len(context['candidates']) == 1:
            if text in {'yes', 'yeah', 'हो', 'होय', 'हां', 'हाँ', 'जी हाँ', 'haan'}:
                named = context['candidates']
                intent = Intent.FOLLOW_UP
            elif text in {'no', 'nope', 'नाही', 'नहीं', 'नही', 'nahi', 'nahin'}:
                context.update(pending=None, candidates=(), ambiguities=())
                intent = Intent.DISCOVERY
        new_search = has_any(text, NEW_SEARCH) or (guided and text in {'पेन्शन योजना शोधा', 'पेंशन योजनाएँ खोजें'})
        if (new_search or local_action == Intent.DISCOVERY) and not named and intent != Intent.COMPARE:
            context.update(scheme_id=None, pending=None, pending_income=None, candidates=(), last_assessment=None, last_checklist=None)
            intent = Intent.DISCOVERY
        if guided and not named and 'has_other_monthly_government_benefit' in facts.values and intent == Intent.BENEFITS:
            intent = Intent.FOLLOW_UP
        if pending_scheme and len(named) == 1 and intent == Intent.INFORMATION:
            intent = Intent.FOLLOW_UP
        elif not named and (facts.values or clarification or changed_subject) and intent in {None, Intent.DISCOVERY}:
            intent = Intent.FOLLOW_UP
        elif intent is None and context['last_intent'] in TOPIC and has_any(
            text, ('tell me more', 'and then', 'next', 'और बताइए', 'आगे', 'पुढे', 'अधिक सांगा'),
        ):
            intent = Intent.FOLLOW_UP
        if (guided and intent is None and context['pending'] and not named
                and text in {'yes', 'no', 'हो', 'नाही', 'हाँ', 'नहीं', 'haan', 'nahi'}):
            intent = Intent.ELIGIBILITY
        if intent == Intent.DISCOVERY and context['scheme_id'] and not new_search:
            intent = Intent.INFORMATION

        error = None
        local_screening = why or guided and intent in {Intent.DISCOVERY, Intent.ELIGIBILITY} and not uncertain
        detected = turn['detected_language']
        mixed = turn['code_mixed']
        semantic = not local_screening and not named and not facts.values and not clarification and (
            intent in {None, Intent.DISCOVERY, Intent.INFORMATION} or bool(uncertain)
            or (mixed and intent in {Intent.ELIGIBILITY, Intent.CRITERIA})
        )
        if semantic and self.provider.enabled:
            try:
                confirmed = applicant.model_dump(mode='json', exclude_none=True)
                if 'annual_income_inr' in confirmed:
                    confirmed['annual_income_inr'] = 'confirmed'
                choice = await self.provider.structured(CLASSIFY, {
                    'message': self.mask_numbers(turn['message']), 'history': context['history'],
                    'applicant_subject': context['subject'], 'confirmed_applicant_facts': confirmed,
                    'active_scheme': context['scheme_id'], 'pending_question': context['pending'],
                    'previous_goal': context['last_intent'], 'reply_language': language,
                    'candidate_schemes': context['candidates'], 'unresolved': context['ambiguities'],
                    'supported_schemes': {scheme.id: scheme.localization.names.model_dump()
                                          for scheme in self.knowledge.schemes},
                }, Classification, recover=False)
                if detected is None and not turn['ambiguous_language']:
                    if choice.detected_language == 'unsupported':
                        return {'intent': Intent.UNSUPPORTED, 'action': Intent.UNSUPPORTED, 'context': old_context,
                                'detected_language': 'unsupported', 'unsupported_language': True}
                    if choice.detected_language in {'en', 'hi', 'mr'}:
                        detected, mixed = choice.detected_language, choice.code_mixed
                        if not switch:
                            language = detected
                if choice.intent in {*TOPIC, Intent.FOLLOW_UP, Intent.GREETING}:
                    if intent != Intent.ELIGIBILITY or not has_any(text, PERSONAL):
                        intent = choice.intent
                    if intent in {Intent.INFORMATION, Intent.CRITERIA, Intent.ELIGIBILITY}:
                        if choice.eligibility_goal == 'criteria' and not has_any(text, PERSONAL):
                            intent = Intent.CRITERIA
                        elif choice.eligibility_goal == 'personal':
                            intent = Intent.ELIGIBILITY
                if choice.scheme_id and choice.continuity != 'continue':
                    uncertain = tuple(dict.fromkeys((*uncertain, choice.scheme_id)))
                if choice.continuity == 'continue' and intent is None and context['last_intent'] in TOPIC:
                    intent = Intent.FOLLOW_UP
                # Model suggestions can request confirmation of a fact missing from the applicant.
                # Only the local parser can write applicant values or accept a control command.
                if (intent in {Intent.FOLLOW_UP, Intent.ELIGIBILITY} and context['pending'] is None
                        and choice.ambiguity in choice.fact_candidates and context['scheme_id']):
                    assessment = assess(self.knowledge, self.knowledge.get_scheme(context['scheme_id']), applicant)
                    if choice.ambiguity in assessment.missing_information and choice.ambiguity == assessment.missing_information[0]:
                        clarification = choice.ambiguity
            except InvalidProviderOutput:
                error = 'invalid_provider_output'
            except ProviderError:
                error = 'provider_unavailable'
        elif intent is None:
            error = 'provider_unavailable'
        if pending_scheme and not named:
            if (not uncertain and (intent in {None, Intent.UNSUPPORTED, Intent.FOLLOW_UP}
                    or (intent == context['last_intent'] and not context['scheme_id']))) or (
                uncertain and context['last_question'] == 'scheme' and tuple(uncertain) == context['candidates']
            ):
                context.update(pending=None, candidates=(), ambiguities=())
                uncertain = ()
                intent = Intent.DISCOVERY
        if not named and not facts.values and not uncertain and context['pending'] and has_any(text, UNCERTAIN):
            intent = Intent.FOLLOW_UP if context['scheme_id'] else Intent.ELIGIBILITY
        intent = intent or (Intent.INFORMATION if uncertain else Intent.UNSUPPORTED)
        action = intent
        if intent == Intent.FOLLOW_UP:
            if pending_scheme and named and context['last_intent'] in TOPIC:
                action = context['last_intent']
            elif facts.values or clarification or changed_subject:
                action = Intent.ELIGIBILITY
            else:
                action = context['last_intent'] if context['last_intent'] in TOPIC else Intent.INFORMATION

        selected = named[0] if len(named) == 1 and action != Intent.COMPARE else None
        if not named and not uncertain and action not in {Intent.DISCOVERY, Intent.COMPARE}:
            selected = context['scheme_id']
        if (not guided and not selected and not uncertain and action == Intent.ELIGIBILITY and not named and
                context['last_intent'] == Intent.DISCOVERY and applicant.is_bpl is True and applicant.age is not None
                and assess(self.knowledge, self.knowledge.get_scheme('ignoaps'), applicant).status
                in {AssessmentStatus.INSUFFICIENT_INFORMATION, AssessmentStatus.POTENTIALLY_ELIGIBLE}):
            selected = 'ignoaps'
        if selected and selected != context['scheme_id']:
            if not clarification:
                context.update(pending=None, pending_income=None)
            context.update(scheme_id=selected, last_assessment=None, last_checklist=None)
        if selected and pending_scheme:
            context.update(pending=None, ambiguities=())
        if facts_changed or clarification:
            context.update(last_assessment=None, last_checklist=None)
        discovery_follow_up = intent == Intent.FOLLOW_UP and context['last_intent'] == Intent.DISCOVERY and not selected
        if action in TOPIC and not discovery_follow_up and (selected or action != Intent.INFORMATION or uncertain):
            context['last_intent'] = action
        if clarification:
            context['pending'] = clarification
        return {
            'intent': intent, 'action': action, 'language': language, 'context': context,
            'detected_language': detected, 'code_mixed': mixed,
            'selected_scheme': selected, 'named_schemes': named, 'applicant': applicant,
            'clarify': clarification, 'facts_changed': facts_changed, 'error': error,
            'applicant_changed': changed_subject,
            'screening_changed': (guided or actions or self.settings.finale_explanations) and bool(facts_changed or clarification),
            'uncertain_schemes': uncertain, 'details_requested': bool(why) or has_any(text, DETAIL),
        }

    @staticmethod
    def mask_numbers(message: str) -> str:
        return re.sub(r'\d[\d,.]*', '[number]', message)

    @staticmethod
    def after_classification(turn: Turn) -> Literal['retrieve_schemes', 'generate_response']:
        if turn['action'] in TOPIC and turn.get('clarify') != 'applicant':
            return 'retrieve_schemes'
        return 'generate_response'

    async def retrieve_schemes(self, turn: Turn) -> dict:
        with time_stage('retrieval'):
            selected = turn.get('selected_scheme')
            topic = TOPIC[turn['action']]
            uncertain = turn.get('uncertain_schemes', ())
            scheme_ids = (selected,) if selected else turn['named_schemes'] or uncertain
            if (self.settings.finale_recommendations and not selected and not uncertain
                    and turn['action'] in {Intent.DISCOVERY, Intent.ELIGIBILITY, Intent.COMPARE}):
                # Scope screening by the catalog, independently of keyword hits and top-k.
                ids = turn['named_schemes'] or tuple(scheme.id for scheme in self.knowledge.schemes)
                docs = tuple(doc for doc in self.retrieval.documents
                             if doc.metadata['topic'] == topic and doc.metadata['scheme_id'] in ids)
                return {'documents': docs, 'sources': self.knowledge.references(
                    source for doc in docs for source in doc.metadata['source_ids'])}
            # Embeddings may rank unresolved catalog candidates. They never select a scheme by themselves.
            semantic = len(uncertain) > 1 and not turn.get('facts_changed') and not turn.get('clarify')
            query = self.mask_numbers(turn['message']) if semantic else topic
            result = await self.retrieval.search(query, scheme_ids=scheme_ids, topic=topic, semantic=semantic)
            sources = self.knowledge.references(
                source_id for doc in result.documents for source_id in doc.metadata['source_ids']
            )
            return {
                'documents': result.documents, 'sources': sources,
                'error': turn.get('error') or ('retrieval_fallback' if result.used_fallback else None),
            }

    def assess_eligibility(self, turn: Turn) -> dict:
        selected = turn.get('selected_scheme')
        scheme = self.knowledge.get_scheme(selected) if selected else None
        explain = self.settings.finale_explanations
        if turn.get('clarify') or turn.get('uncertain_schemes'):
            return {}
        if scheme is None:
            if turn['action'] not in {Intent.DISCOVERY, Intent.ELIGIBILITY, Intent.COMPARE}:
                return {}
            if self.settings.finale_recommendations:
                ids = turn['named_schemes']
                results = tuple(assess(self.knowledge, scheme, turn['applicant'], explain=explain)
                                for scheme in self.knowledge.schemes if not ids or scheme.id in ids)
                if turn['action'] != Intent.COMPARE:
                    results = tuple(sorted(results, key=recommendation_key))
                return {'candidate_assessments': results}
            return {'candidate_assessments': tuple(
                assess(self.knowledge, candidate, turn['applicant'], explain=explain)
                for doc in turn['documents']
                if (candidate := self.knowledge.get_scheme(doc.metadata['scheme_id'])) is not None
            )}
        if turn['action'] != Intent.ELIGIBILITY and not turn['facts_changed']:
            return {}
        assessment = assess(self.knowledge, scheme, turn['applicant'], explain=explain)
        return {'assessment': assessment, 'missing_information': assessment.missing_information}

    @staticmethod
    def after_assessment(turn: Turn) -> Literal['generate_checklist', 'generate_response']:
        if turn['action'] in {Intent.CHECKLIST, Intent.DOCUMENTS} and turn.get('selected_scheme') and not turn.get('clarify'):
            return 'generate_checklist'
        return 'generate_response'

    def generate_checklist(self, turn: Turn) -> dict:
        scheme = self.knowledge.get_scheme(turn['selected_scheme'])
        applicant = turn['applicant']
        return {'checklist': generate_checklist(self.knowledge, scheme, ChecklistRequest(
            scheme_id=scheme.id, is_bpl=applicant.is_bpl, beneficiary_category=applicant.beneficiary_category,
            district=turn['context']['district'],
        ))}

    async def generate_response(self, turn: Turn) -> dict:
        language = turn['language']
        intent = turn['intent']
        action = turn.get('action', intent)
        context = turn['context'].copy()
        error = turn.get('error')
        question = None
        assessment = turn.get('assessment')
        candidate_assessments = turn.get('candidate_assessments', ())
        checklist = turn.get('checklist')
        benefits = ()
        steps = ()
        submission_steps = ()
        disability = False
        covered_criteria = False
        extras = {}
        cards = tuple(
            SchemeCard(id=scheme.id, name=getattr(scheme.localization.names, language), description=scheme.description.text,
                       verified_on=scheme.verified_on.isoformat(), limitations=scheme.limitations,
                       eligibility_criteria=scheme.eligibility_criteria)
            for scheme_id in dict.fromkeys(doc.metadata['scheme_id'] for doc in turn.get('documents', ()))
            if (scheme := self.knowledge.get_scheme(scheme_id)) is not None
        )
        if self.settings.finale_recommendations and candidate_assessments:
            by_id = {card.id: card for card in cards}
            cards = tuple(by_id[item.scheme_id] for item in candidate_assessments)
        selected = turn.get('selected_scheme')
        scheme = self.knowledge.get_scheme(selected) if selected else None
        name = getattr(scheme.localization.names, language) if scheme else ''
        if (turn['message'] and intent != Intent.RESET and not turn.get('unsupported_language')
                and (turn['detected_language'] in {'en', 'hi', 'mr'} or turn['response_language_requested'])):
            context['language'] = language
        if turn.get('ui_command'):
            speech, actions = control_response(turn, context)
            return {'response': ChatResponse(
                conversation_id=turn['conversation_id'], intent=intent, language=language,
                display_text=speech, speech_text=speech, ui_actions=actions,
            ), 'context': context}
        if error == 'sensitive_input':
            speech = say(language, 'sensitive')
        elif turn.get('unsupported_language'):
            speech = say(language, 'unsupported_language')
        elif intent == Intent.REPEAT:
            previous = context['previous_response']
            if previous:
                if previous.language == language:
                    return {'response': previous.model_copy(update={'intent': intent, 'applicant_changed': False, 'screening_changed': False}), 'context': context}
                previous_action = context['last_intent'] if previous.intent == Intent.FOLLOW_UP else previous.intent
                replay = await self.generate_response(turn | {
                    'intent': previous.intent, 'action': previous_action, 'code_mixed': False,
                    'selected_scheme': context['scheme_id'], 'message': '', 'replay': True,
                    'documents': tuple(
                        doc for scheme_id in previous.scheme_ids for doc in self.retrieval.documents
                        if doc.metadata['scheme_id'] == scheme_id and doc.metadata['topic'] == TOPIC.get(previous_action)
                    ),
                    'assessment': previous.eligibility, 'checklist': previous.checklist, 'sources': previous.sources,
                    'candidate_assessments': previous.candidate_assessments,
                    'named_schemes': previous.scheme_ids if previous_action == Intent.COMPARE else (),
                    'uncertain_schemes': previous.scheme_ids if context['pending'] == 'scheme' and len(previous.scheme_ids) == 1 else (),
                    'clarify': context['pending'] if previous.suggested_next_question == previous.speech_text else None,
                })
                return {'response': replay['response'].model_copy(update={'intent': intent, 'status': previous.status}), 'context': context}
            speech = say(language, 'no_previous')
        elif intent in {Intent.GREETING, Intent.RESET, Intent.LANGUAGE, Intent.CONFIRM_RESET}:
            speech = say(language, {
                Intent.GREETING: 'greeting', Intent.RESET: 'reset', Intent.LANGUAGE: 'language',
                Intent.CONFIRM_RESET: 'confirm_reset',
            }[intent])
        elif clarification := turn.get('clarify'):
            speech = question = say(language, clarification)
        elif cards and (turn.get('uncertain_schemes') or (len(turn.get('named_schemes', ())) > 1 and action != Intent.COMPARE)):
            speech = say(language, 'scheme_candidates', names=', '.join(card.name for card in cards))
            question = say(language, 'confirm_scheme' if len(cards) == 1 else 'choose_scheme')
            context.update(pending='scheme', ambiguities=('scheme',))
        elif action in {Intent.DISCOVERY, Intent.ELIGIBILITY, Intent.COMPARE} and scheme is None and cards:
            matches = [item for item in candidate_assessments if item.status in {
                AssessmentStatus.POTENTIALLY_ELIGIBLE, AssessmentStatus.REQUIRES_MANUAL_VERIFICATION,
            }]
            missing = tuple(dict.fromkeys(field for item in candidate_assessments for field in item.missing_information))
            if action == Intent.COMPARE and len(turn.get('named_schemes', ())) > 1:
                speech = ' '.join(
                    ' '.join(parts[key] for key in ('answer', 'route'))
                    for card in cards for parts in (criteria_parts(language, card.id, card.name),)
                )
                key = None
            elif self.settings.finale_recommendations:
                key = discovery_question(candidate_assessments, context['applicant'],
                                         None if turn.get('facts_changed') else context['last_question'])
                if matches:
                    names = {card.id: card.name for card in cards}
                    speech = ' '.join(
                        assessment_summary(language, item, names[item.scheme_id]) if item.criteria
                        else say(language, item.status.value, name=names[item.scheme_id])
                        for item in matches
                    )
                    if len(matches) > 1:
                        speech += ' ' + say(language, 'coordination')
                    if not key:
                        speech += ' ' + say(language, 'select_match')
                elif key:
                    speech = say(language, 'continue_discovery')
                elif all(item.status == AssessmentStatus.OUTSIDE_SUPPORTED_SCOPE for item in candidate_assessments):
                    speech = say(language, 'outside_supported_scope')
                else:
                    speech = say(language, 'no_match')
            elif action == Intent.DISCOVERY and intent != Intent.FOLLOW_UP and not context['last_question']:
                speech = say(language, 'discovery', names=', '.join(card.name for card in cards))
                key = next((field for field in ('age', 'is_bpl', *missing)
                            if getattr(context['applicant'], field) is None), None)
            elif matches:
                speech = ' '.join(say(language, item.status.value, name=next(
                    card.name for card in cards if card.id == item.scheme_id)) for item in matches)
                key = None
            elif not missing:
                speech = say(language, 'no_match')
                key = None
            else:
                speech = say(language, 'continue_discovery')
                options = [field for field in dict.fromkeys(('age', 'is_bpl', *missing))
                           if field in missing and getattr(context['applicant'], field) is None]
                prior = context['last_question']
                if prior in options and len(options) > 1 and not turn.get('facts_changed'):
                    index = options.index(prior)
                    options = options[index + 1:] + options[:index + 1]
                key = options[0] if options else None
            context['pending'] = key
            if key:
                question = say(language, key)
        elif action in TOPIC and scheme is None and cards:
            speech = say(language, 'discovery', names=', '.join(card.name for card in cards))
            question = say(language, 'choose_scheme')
            context['pending'] = 'scheme'
        elif action == Intent.ELIGIBILITY and assessment is not None:
            if assessment.criteria:
                speech = assessment_summary(language, assessment, name, detailed=turn.get('details_requested', False))
            else:
                conflicting = any(
                    reason.startswith(('National guidance starts', 'The department page says below'))
                    for reason in assessment.reasons
                )
                key = 'source_conflict' if conflicting and not assessment.missing_information else assessment.status.value
                speech = say(language, key, name=name)
            if assessment.missing_information:
                context['pending'] = assessment.missing_information[0]
                question = say(language, context['pending'])
            else:
                context.update(pending=None, pending_income=None)
                extras['next_step'] = say(language, 'assessment_next') if assessment.status == AssessmentStatus.POTENTIALLY_ELIGIBLE else ''
        elif checklist is not None:
            speech = document_summary(language, name, checklist, context['applicant'].is_bpl)
        elif action == Intent.APPLICATION and scheme is not None:
            steps = scheme.application_steps
            if has_any(normalize(turn['message']), (
                'where do i submit', 'where should i submit', 'where to submit', 'अर्ज कुठे करायचा',
                'अर्ज कुठे द्यायचा', 'आवेदन कहाँ करें', 'आवेदन कहां करें', 'आवेदन कहाँ जमा करें',
            )):
                # Contact offices and verified submission locations are listed separately in the catalog.
                submission_steps = tuple(step.text for step in steps if 'submit' in step.text.casefold())
            speech = say(language, 'application_submit' if submission_steps else 'application', name=name)
        elif action == Intent.BENEFITS and scheme is not None:
            benefits = scheme.benefits
            disability = (
                (turn.get('replay') and context['previous_disability_topic'])
                or context['applicant'].beneficiary_category == BeneficiaryCategory.DISABILITY
                or has_any(normalize(turn['message']), ('disability', 'disabled', 'divyang', 'दिव्यांग', 'दिव्यांगत्व', 'अपंग'))
            )
            speech = benefit_summary(language, name, benefits, assessment.status if assessment else None, disability)
        elif action == Intent.CRITERIA and scheme is not None:
            extras = criteria_parts(language, scheme.id, name)
            speech = extras.pop('answer')
        elif action == Intent.INFORMATION and scheme is not None:
            previous = context['previous_response']
            covered_criteria = (
                context['previous_criteria_overview'] if turn.get('replay')
                else bool(previous and previous.intent == Intent.CRITERIA and previous.active_scheme_id == selected)
            )
            speech = say(language, 'overview_after_criteria' if covered_criteria else 'information', name=name)
            benefits = scheme.benefits
            extras['route'] = benefit_summary(language, name, benefits, None, False)
            if covered_criteria or turn.get('details_requested') or (turn.get('replay') and previous and previous.application_steps):
                extras['next_step'] = say(language, 'application_short')
                steps = scheme.application_steps
        else:
            speech = say(language, 'unsupported')

        if context['pending'] == 'scheme' and question:
            context['ambiguities'] = ('scheme',)
        elif turn.get('clarify'):
            context['ambiguities'] = (turn['clarify'],)
        elif action == Intent.ELIGIBILITY or turn.get('facts_changed'):
            context['ambiguities'] = ()
        if cards:
            context['candidates'] = tuple(card.id for card in cards)
        if assessment:
            context['last_assessment'] = assessment
        if checklist:
            context['last_checklist'] = checklist

        facts = {'answer': speech, **{key: value for key, value in extras.items() if value}}
        required = ('answer', 'route') if 'route' in facts else ('answer',)
        if turn.get('details_requested') and 'exception' in facts:
            required += ('exception',)
        if covered_criteria:
            required += ('next_step',)
        order = tuple(facts) if turn.get('details_requested') or action in {Intent.INFORMATION, Intent.CRITERIA} else required
        if action == Intent.ELIGIBILITY and 'next_step' in facts:
            order = ('answer', 'next_step')
        speech = ' '.join(facts[key] for key in order)
        if question:
            same_question = context['last_question'] == context['pending']
            context['repeated_question'] = context['repeated_question'] + 1 if same_question else 0
            context['last_question'] = context['pending']
            if context['repeated_question'] and same_question and not turn.get('facts_changed'):
                speech = f'{say(language, "clarification_retry")} {speech}'
        elif action in TOPIC:
            context.update(last_question=None, repeated_question=0)
        if question and question != speech:
            if not speech.endswith(question):
                speech = f'{speech} {question}'

        source_ids = {source.id for source in turn.get('sources', ())}
        for card in cards:
            displayed = self.knowledge.get_scheme(card.id)
            source_ids.update(source_id for item in (displayed.description, *card.eligibility_criteria, *card.limitations)
                              for source_id in item.source_ids)
        for result in (assessment, checklist, *candidate_assessments):
            if result:
                source_ids.update(source.id for source in result.sources)
        source_ids.update(source_id for item in (*benefits, *steps) for source_id in item.source_ids)
        spoken = speech
        if (self.settings.finale_short_speech and not turn.get('details_requested') and not turn.get('clarify')
                and not has_any(normalize(turn['message']), ('all documents', 'सर्व कागदपत्रे', 'सभी दस्तावेज'))):
            if checklist is not None:
                spoken = document_summary(language, name, checklist, context['applicant'].is_bpl, brief=True)
            elif assessment is not None and assessment.status == AssessmentStatus.INSUFFICIENT_INFORMATION and question:
                spoken = say(language, 'short_check_pending', question=question)
        if turn['code_mixed'] and not turn['response_language_requested']:
            message = normalize(turn['message'])
            speech = mix_english(speech, language, message)
            spoken = mix_english(spoken, language, message)
        if (self.provider.enabled and error in {None, 'retrieval_fallback'} and not turn.get('replay')
                and turn.get('clarify') != 'applicant'
                and action in TOPIC and (cards or question)):
            grounding = {
                'scheme_names': {card.id: card.name for card in cards},
                'verified_scheme_information': {
                    doc.id: doc.page_content.split('\n', 2)[-1] for doc in turn.get('documents', ())
                    if not checklist and not submission_steps
                },
                'deterministic_assessments': [
                    result.model_dump(mode='json', exclude={'sources', 'related_schemes', 'suggested_next_question'})
                    for result in (context['last_assessment'] if scheme else None, *candidate_assessments) if result
                ],
                'benefits': [item.model_dump(mode='json', exclude={'source_ids'}) for item in benefits],
                'document_checklist': checklist.model_dump(mode='json', include={
                    'required_documents', 'suggested_documents', 'limitations', 'disclaimer',
                }) if checklist else None,
                'reviewed_guidance': list(submission_steps) or [facts[key] for key in order],
            }
            confirmed = context['applicant'].model_dump(mode='json', exclude_none=True)
            if 'annual_income_inr' in confirmed:
                confirmed['annual_income_inr'] = 'confirmed'
            try:
                composed = await self.compose_reply(turn, grounding, confirmed, question,
                                                    submission_only=bool(submission_steps))
                with time_stage('composed'):
                    speech = append_question(composed.display_text, question)
                    spoken = append_question(composed.speech_text, question)
            except InvalidProviderOutput:
                error = 'invalid_provider_output'
            except ProviderError:
                error = 'provider_unavailable'
        if action in TOPIC and not self.provider.enabled:
            error = error or 'provider_unavailable'
        status = ('rejected' if error == 'sensitive_input' else
                  'degraded' if error else 'unsupported' if intent == Intent.UNSUPPORTED else 'ok')
        response = ChatResponse(
            conversation_id=turn['conversation_id'], intent=intent, language=language,
            display_text=speech, speech_text=spoken, scheme_ids=tuple(card.id for card in cards), scheme_cards=cards,
            active_scheme_id=context['scheme_id'] if context['pending'] != 'scheme' else None,
            applicant_changed=turn.get('applicant_changed', False), screening_changed=turn.get('screening_changed', False),
            eligibility=assessment, candidate_assessments=candidate_assessments,
            checklist=checklist, benefits=benefits, application_steps=steps,
            sources=self.knowledge.references(source_ids), suggested_next_question=question,
            needs_clarification=question is not None, status=status,
            provider_failed=True if self.provider.enabled and error in {
                'provider_unavailable', 'retrieval_fallback', 'invalid_provider_output',
            } else None,
        )
        if turn['dashboard_language_requested'] and intent == Intent.LANGUAGE:
            response = response.model_copy(update={'ui_actions': (ChangeLanguage(type='change_language', language=language),)})
        elif self.settings.finale_actions and (ui_action := data_action(response, action)):
            response = response.model_copy(update={'ui_actions': (ui_action,)})
        if turn['message'] and intent != Intent.RESET:
            if intent not in {Intent.REPEAT, Intent.LANGUAGE, Intent.UNSUPPORTED, Intent.CONFIRM_RESET}:
                context['previous_response'] = response
                context['previous_disability_topic'] = disability
                context['previous_criteria_overview'] = covered_criteria
                user = self.mask_numbers(turn['message'])[:400]
                exchange = {'user': user, 'assistant': speech[:600]}
                remaining = self.settings.chat_context_char_budget
                history = []
                for item in reversed((*context['history'], exchange)[-self.settings.chat_history_limit:]):
                    size = len(item['user']) + len(item['assistant'])
                    if size > remaining:
                        if not history:
                            history.append({'user': item['user'][:remaining // 2],
                                            'assistant': item['assistant'][:remaining // 2]})
                        break
                    history.append(item)
                    remaining -= size
                context['history'] = tuple(reversed(history))
        return {'response': response, 'context': context, 'error': error}

    async def compose_reply(self, turn: Turn, grounding: dict, confirmed: dict, question: str | None, *,
                            submission_only: bool) -> Composition:
        context = turn['context']
        language = turn['language']
        data = {'reply_language': language, 'intent': turn['action'], 'grounding': grounding,
                'pending_question_appended_by_app': question}
        instructions = COMPOSE
        if question:
            instructions += (' A server question is pending. Write a single sentence in each field. '
                             'Use a brief statement of progress or context without requesting any information.')
        reply = await self.provider.structured(instructions, data | {
            'current_question_or_answer': self.mask_numbers(turn['message']),
            'recent_history': context['history'][-2:],
            'applicant_subject': context['subject'], 'confirmed_applicant_facts': confirmed,
            'applicant_facts_changed': turn.get('facts_changed', False),
            'code_mixed': turn['code_mixed'],
        }, Composition, recover=False)
        if not valid_composition(reply, language, json.dumps(grounding, ensure_ascii=False),
                                 submission_only=submission_only):
            raise InvalidProviderOutput('Composed wording failed local validation')
        review = await self.provider.structured(REVIEW, data | {
            'proposed_reply': reply.model_dump(),
        }, CompositionReview, recover=False, max_tokens=384)
        if not review.approved:
            raise InvalidProviderOutput('Composed wording failed grounding review')
        return reply

    def validate_response(self, turn: Turn) -> dict:
        response = ChatResponse.model_validate(turn['response'].model_dump())
        if response.sources != self.knowledge.references(source.id for source in response.sources):
            raise ValueError('Unverified response source')
        return {'response': response}
