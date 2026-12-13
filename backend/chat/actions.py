import re

from .interpret import has_any, normalize
from .models import (
    ChangeLanguage, ChatResponse, Context, Intent, OpenApplicationGuidance, OpenApplicantSummary,
    NavigateHome, OpenAssessment, OpenReport, OpenChecklist, OpenRecommendations, RequestResetConfirmation, Turn, UiAction,
)

# Match a request shape and its target independently, including mixed-language requests.
SHOW = r'(?:show|open|display|explain|tell me|दाखवा|दाखव|सांगा|बताओ|बताइए|दिखाओ|दिखाइए|dikhao|dikha|batao|dakhva|sanga)'
POSITION = re.compile(
    r'(?:(?:show|open|select|choose|pick|दाखवा|दिखाओ|निवडा|चुनें) )?'
    r'(?:me |the )?(first|second|third|पहिली|पहली|दुसरी|दूसरी|तिसरी|तीसरी|pehli|dusri|tisri|[1-3])'
    r'(?: (?:scheme|option|one|योजना|yojana))?(?: (?:दाखवा|दिखाओ|निवडा|चुनें|dikhao))?'
)
POSITIONS = {
    word: index for index, group in enumerate((
        ('first', 'पहिली', 'पहली', 'pehli', '1'),
        ('second', 'दुसरी', 'दूसरी', 'dusri', '2'),
        ('third', 'तिसरी', 'तीसरी', 'tisri', '3'),
    )) for word in group
}
HOME = re.compile(
    r'(?:(?:go |take me |return )?(?:back )?(?:to )?(?:the )?(?:home(?: screen)?|welcome screen)'
    r'|(?:मुख्य पानावर|सुरुवातीला|मुख्य पृष्ठ पर|होम स्क्रीन पर) (?:जा|चला|जाओ|जाइए)|home (?:pe|par) jao)'
)
SUMMARY = re.compile(
    rf'(?:{SHOW} (?:me )?(?:my (?:information|details|profile)|(?:the )?applicant summary)'
    rf'|(?:माझी माहिती|मेरी जानकारी|मेरी details|my details|applicant summary) {SHOW})'
)
NEGATED = re.compile(
    rf'(?:do not|don t|never|मत|नको) .{{0,35}}(?:{SHOW}|reset|repeat|switch|go home|बोला|करो|करा)'
    rf'|(?:{SHOW}|बोला|करो|करा) (?:मत|नको)(?: |$)'
)
RESET = re.compile(
    r'(?:start (?:a )?(?:new|fresh) (?:chat|conversation)|new (?:chat|conversation)|reset (?:the )?(?:chat|conversation)'
    r'|(?:नवीन|नवा) संवाद सुरू करा|नया संवाद शुरू करो|नई बातचीत शुरू (?:करो|करें)|naya chat shuru karo)'
)
REPEAT = re.compile(
    r'(?:repeat(?: (?:that|it|the answer|your answer))?|say (?:it|that) again|पुन्हा सांगा|परत सांगा'
    r'|दोबारा (?:बोलो|बोलिए|बताओ)|फिर से (?:बोलो|बताओ)|phir se (?:bolo|batao))'
)
DISCOVERY = re.compile(
    r'(?:मला कोणत्या योजना मिळू शकतात|मेरे लिए कौन सी योजनाएं हैं|which schemes (?:can i get|are recommended for me)'
    rf'|{SHOW} (?:me )?(?:my |the )?(?:recommendations|recommended schemes|suggested schemes)'
    rf'|(?:योजना|recommendations|recommended schemes|योजनाएं) {SHOW})'
)


REPORT = re.compile(
    rf'(?:(?:prepare|create|{SHOW}) (?:me )?(?:my |an? |the )?'
    r'(?:citizen |assistance |eligibility )?report(?: with (?:my |the )?(?:document checklist|documents))?'
    r'|(?:माझा |माझ्या पात्रतेचा |माझ्या पात्रतेसाठी |कागदपत्रांसह |मेरी पात्रता |मेरी |दस्तावेजों के साथ |'
    r'mera |meri (?:eligibility )?|maza |majha |eligibility |(?:my )?पात्रता )?(?:अहवाल|रिपोर्ट|report)'
    r' (?:तयार करा|दाखवा|(?:तयार|तैयार) करो|दिखाओ|दिखाइए|बनाओ|बना दो|dikhao|banao|dakhva|taiyar kara))'
)


def is_report_request(text: str) -> bool:
    return bool(REPORT.fullmatch(normalize(text)))


def local_action_intent(text: str) -> Intent | None:
    if RESET.fullmatch(text):
        return Intent.RESET
    if REPEAT.fullmatch(text):
        return Intent.REPEAT
    if DISCOVERY.fullmatch(text):
        return Intent.DISCOVERY
    targets = requested_artifacts(text)
    return targets[0] if len(targets) == 1 else None


def requested_artifacts(text: str) -> list[Intent]:
    if not re.search(SHOW, text):
        return []
    return [intent for intent, terms in (
        (Intent.DOCUMENTS, ('documents', 'checklist', 'कागदपत्रे', 'दस्तावेज', 'कागज', 'कागज़')),
        (Intent.ELIGIBILITY, ('eligibility', 'पात्रता', 'patrata', 'योग्यता')),
        (Intent.APPLICATION, ('application steps', 'how to apply', 'अर्ज कसा', 'आवेदन कैसे')),
    ) if has_any(text, terms)]


CONTROL_COPY = {
    'report': ('The assistance report preview is available.', 'मदत अहवालाचे पूर्वावलोकन उपलब्ध आहे.', 'सहायता रिपोर्ट का पूर्वावलोकन उपलब्ध है।'),
    'report_select': ('Select a scheme to prepare your assistance report.', 'मदत अहवाल तयार करण्यासाठी योजना निवडा.', 'सहायता रिपोर्ट तैयार करने के लिए योजना चुनें।'),
    'home': ('I’ll take you to the welcome screen. You can resume here.', 'मुख्य पानावर जाऊया. हा संवाद पुन्हा सुरू करता येईल.', 'मुख्य पृष्ठ पर चलें। आप इस बातचीत पर वापस आ सकते हैं।'),
    'summary': ('Here are the details confirmed for this applicant.', 'या अर्जदारासाठी पुष्टी झालेली माहिती येथे दिली आहे.', 'इस आवेदक की पुष्टि की गई जानकारी यहाँ है।'),
    'unclear_applicant': ('Whose eligibility are we checking?', 'आपण कोणाची पात्रता तपासत आहोत?', 'हम किसकी पात्रता जाँच रहे हैं?'),
    'missing_summary': ('No details are confirmed for this applicant yet. We can start with an eligibility check.', 'या अर्जदाराची माहिती अजून निश्चित झालेली नाही. आपण पात्रता तपासण्यापासून सुरू करू शकतो.', 'इस आवेदक की जानकारी अभी तय नहीं है। हम पात्रता जाँच से शुरू कर सकते हैं।'),
    'missing_position': ('Ask for recommendations first or say the name of a scheme.', 'आधी सुचवलेल्या योजना विचारा किंवा योजनेचे नाव सांगा.', 'पहले सुझाई गई योजनाएँ पूछें या किसी योजना का नाम बताएं।'),
    'ambiguous': ('Which one action would you like me to take?', 'तुम्हाला कोणती एक कृती हवी आहे?', 'आप कौन सा एक काम करवाना चाहते हैं?'),
}


def control_response(turn: Turn, context: Context) -> tuple[str, tuple[UiAction, ...]]:
    command = turn['ui_command']
    actions: tuple[UiAction, ...] = ()
    if command == 'report':
        if not context['scheme_id'] or context['pending'] in {'scheme', 'applicant'}:
            command = 'report_select'
        actions = (OpenReport(type='open_report'),)
    elif command == 'home':
        actions = (NavigateHome(type='navigate_home'),)
    elif command == 'summary' and context['pending'] == 'applicant':
        command = 'unclear_applicant'
    elif command == 'summary':
        fields = tuple(context['applicant'].model_dump(exclude_none=True))
        # Expose field labels only, including neither values nor relationship details.
        if fields:
            actions = (OpenApplicantSummary(type='open_applicant_summary', confirmed_fields=fields),)
        else:
            command = 'missing_summary'
    return CONTROL_COPY[command][('en', 'mr', 'hi').index(turn['language'])], actions


def data_action(reply: ChatResponse, intent: Intent) -> UiAction | None:
    scheme = reply.active_scheme_id
    if scheme and scheme in reply.scheme_ids:
        if intent == Intent.ELIGIBILITY and reply.eligibility and reply.eligibility.scheme_id == scheme:
            return OpenAssessment(type='open_assessment', scheme_id=scheme)
        if intent in {Intent.DOCUMENTS, Intent.CHECKLIST} and reply.checklist and reply.checklist.scheme_id == scheme:
            return OpenChecklist(type='open_checklist', scheme_id=scheme)
        if intent == Intent.APPLICATION and reply.application_steps:
            return OpenApplicationGuidance(type='open_application_guidance', scheme_id=scheme)
    if intent in {Intent.DISCOVERY, Intent.ELIGIBILITY, Intent.COMPARE} and reply.candidate_assessments:
        return OpenRecommendations(type='open_recommendations')
    if intent == Intent.LANGUAGE:
        return ChangeLanguage(type='change_language', language=reply.language)
    if intent == Intent.CONFIRM_RESET:
        return RequestResetConfirmation(type='request_reset_confirmation')
    return None
