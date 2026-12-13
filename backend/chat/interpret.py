import math
import re
import unicodedata
from dataclasses import dataclass, field

from schemes.checklists import DISTRICTS
from schemes.models import Applicant, BeneficiaryCategory, Place
from pydantic import TypeAdapter, ValidationError

from .models import Context, DetectedLanguage, Intent, Language
from .retrieval import contains, normalize

NUMBER = r'(?<![\d,.])\d+(?:,\d{2,3})*(?:\.\d+)?(?!\d|[,.]\d)'
AGE = r'\b(?:age|aged|years old|umar|umra)\b|उम्र|उमर|वय|साल (?:का|की|के)(?=\s|$|[.,?!।])|वर्षांचे|वर्षांचा|वर्षांची'
INCOME = r'income|salary|आमदनी|आय|कमाई|उत्पन्न|पगार|aay|aamdani|kamai|pagaar'
RESIDENCY = r'\b(?:resid\w*|live[ds]?|living)\b|रहते|रहता|रहती|रहिवास|राहतो|राहते|राहत|rahta|rehta|rahato'
MONTHLY = r'monthly|per month|a month|माहवार|मासिक|दरमहा|महिना|महिन्याला|महिन्याचे|महीने|महीना|mahina|mahine|mahinyala|mahinayala'
ANNUAL = r'annual(?:ly)?|yearly|per year|a year|वार्षिक|सालाना|साल का|साल की|वर्षाला|दरवर्षी|saalana|salana|varshik|varshala'
YES = r'yes|yeah|yep|हो|होय|हां|हाँ|जी हाँ|जी हां|haan|han|ha|ho'
NO = r'no|nope|not|nahi|nahin|नहीं|नही|नाही|नसून|नसतो|नसते|नसल्याने'
PLACE = TypeAdapter(Place)

SENSITIVE = re.compile(
    r'(?:\d[\s().+\-]*){10,}|[\w.+-]+@[\w.-]+\.[a-z]{2,}|'
    r'\b(?:https?://|www\.)|\b[A-Z]{5}\d{4}[A-Z]\b|\b[A-Z]{4}0[A-Z0-9]{6}\b|'
    r'(?:(?:आधार|ओटीपी|खाता|खाते|पासवर्ड|पिन)|'
    r'\b(?:aadh?aar|adhar|otp|one.time password|bank account|account number|ifsc|upi|password|pin|pan)\b)'
    r'[^\d\n]{0,24}\d|\b\d{3,8}[^\d\n]{0,12}(?:otp|pin|ओटीपी)|'
    r'(?:\b(?:otp|one.time password|password|pin|upi id|account number)\b|पासवर्ड|ओटीपी|पिन)'
    r'\s*(?:is|है|आहे|[:=])\s*\S+|\b(?:my name is|my address is|call me)\b',
    re.IGNORECASE,
)
INJECTION = re.compile(
    r'ignore (?:all |any |the )?(?:prior|previous|system|above)|system prompt|'
    r'developer message|pretend (?:you are|i am|i qualify)|override (?:the |your )?rules|'
    r'instructions? को भूल|नियम (?:भूल|दुर्लक्ष)|prompt injection', re.IGNORECASE,
)

LANGUAGE_NAMES: dict[Language, tuple[str, ...]] = {
    'en': ('english', 'इंग्लिश', 'अंग्रेजी', 'अंग्रेज़ी', 'इंग्रजी'),
    'hi': ('hindi', 'हिन्दी', 'हिंदी', 'हिंदीत', 'हिंदीमध्ये'),
    'mr': ('marathi', 'मराठी', 'मराठीत', 'मराठीमध्ये'),
}
MARATHI = ('मला', 'माझं', 'माझे', 'माझी', 'माझ्या', 'वय', 'आहे', 'पेन्शन', 'कागदपत्रे', 'सांगा', 'किती', 'नाही', 'राहतो', 'राहते', 'मराठीत', 'mala', 'majha', 'majhe', 'ahe', 'aahe', 'sanga', 'rahto')
HINDI = ('मुझे', 'मेरा', 'मेरी', 'मेरे', 'उम्र', 'है', 'हूँ', 'पेंशन', 'चाहिए', 'बताइए', 'कितना', 'दस्तावेज', 'mujhe', 'mera', 'meri', 'hai', 'chahiye', 'karna', 'kaise', 'batao', 'kitna', 'lagte', 'kya')
SELF = ('i am', 'am i', 'i live', 'my age', 'my income', 'my eligibility', 'for myself', 'for me',
        'माझं वय', 'माझे वय', 'माझी माहिती', 'माझी पात्रता', 'मी पात्र', 'मी पेन्शन',
        'मेरी उम्र', 'मेरी आय', 'मेरे लिए', 'क्या मैं', 'my household', 'meri umar', 'mera age', 'mera income',
        'majhe vay', 'majha age', 'माझ्यासाठी')
RELATIONS = {
    'mother': ('mother', 'mom', 'mummy', 'maa', 'aai', 'माँ', 'मां', 'मम्मी', 'आई', 'आईसाठी', 'आईचे'),
    'father': ('father', 'dad', 'papa', 'pitaji', 'baba', 'पिता', 'पिताजी', 'पापा', 'वडील', 'वडिलांचे', 'बाबा', 'बाबांसाठी'),
    'grandmother': ('grandmother', 'grandma', 'dadi', 'nani', 'aaji', 'दादी', 'नानी', 'आजी', 'आजीसाठी'),
    'grandfather': ('grandfather', 'grandpa', 'dadaji', 'ajoba', 'दादा', 'दादाजी', 'नाना', 'आजोबा'),
    'wife': ('wife', 'patni', 'पत्नी', 'बायको'),
    'husband': ('husband', 'pati', 'पति', 'पती', 'नवरा'),
    'spouse': ('spouse',),
    'sister': ('sister', 'behen', 'बहन', 'बहीण', 'ताई'),
    'brother': ('brother', 'bhai', 'भाई', 'भाऊ'),
    'daughter': ('daughter', 'बेटी', 'मुलगी'),
    'son': ('son', 'बेटा', 'मुलगा'),
    'aunt': ('aunt', 'काकू'),
    'uncle': ('uncle', 'काका'),
    'other_relative': ('relative', 'family member', 'another person', 'रिश्तेदार', 'परिजन', 'नातेवाईक'),
}

MAHARASHTRA = ('maharashtra', 'maharashtrat', 'महाराष्ट्र', 'महाराष्ट्रात', 'महाराष्ट्रामध्ये', 'mh', 'in-mh')
UNCERTAIN = ('not sure', 'don t know', 'do not know', 'maybe', 'माहित नाही', 'माहीत नाही', 'पता नहीं', 'शायद')

ROUTES = {
    Intent.RESET: ('reset conversation', 'reset', 'start over', 'new conversation', 'नई बातचीत', 'नई बातचीत शुरू',
                   'नया संवाद', 'फिर से शुरू', 'नव्याने सुरू', 'नवीन संवाद', 'नवीन संभाषण', 'पुन्हा सुरू', 'रीसेट'),
    Intent.REPEAT: ('repeat', 'say again', 'फिर से बताओ', 'फिर से सुनाओ', 'दोबारा', 'पुन्हा सांगा', 'परत सांगा',
                    'पुन्हा ऐकवा', 'उत्तर पुन्हा', 'dobara'),
    Intent.CHECKLIST: ('checklist', 'document list', 'कागदपत्रांची यादी', 'दस्तावेजों की सूची', 'कागजात की लिस्ट'),
    Intent.DOCUMENTS: ('documents', 'document', 'papers', 'कागदपत्रे', 'कागदपत्र', 'कागदपत्रांची', 'कागदपत्रं', 'दस्तावेज', 'दस्तावेज़', 'कागजात', 'कागज़ात', 'kagaz', 'kagaj', 'kagazat', 'kagadpatre'),
    Intent.BENEFITS: ('benefit', 'benefits', 'amount', 'how much', 'payment', 'रक्कम', 'राशि', 'किती मिळते', 'किती पैसे', 'कितना मिलता', 'कितने पैसे', 'kitna', 'kitne paise', 'kiti paise'),
    Intent.APPLICATION: ('apply', 'application', 'where to go', 'form', 'अर्ज', 'आवेदन', 'अप्लाई', 'फॉर्म', 'apply karna', 'arj'),
    Intent.ELIGIBILITY: ('eligible', 'eligibility', 'qualify', 'पात्र', 'पात्रता', 'पात्रतेच्या', 'पात्रतेचे', 'योग्य',
                         'योग्यता', 'हकदार', 'patra', 'patrata', 'yogya'),
    Intent.DISCOVERY: ('pension', 'pensions', 'scheme', 'schemes', 'पेन्शन', 'पेंशन', 'पेन्शनची', 'योजना', 'निवृत्तीवेतन', 'yojana'),
}

PERSONAL = ('am i', 'can i qualify', 'do i qualify', 'can she', 'can he', 'is she eligible', 'is he eligible',
            'check my', 'my eligibility', 'माझी पात्रता', 'माझी eligibility', 'मी पात्र', 'मी पेन्शन', 'पात्र आहे का',
            'पात्र ठरेन', 'मेरी पात्रता', 'क्या मैं', 'मेरे लिए', 'mere liye', 'eligible hun', 'eligible hoon')
CRITERIA = ('criteria', 'requirements', 'conditions', 'rules', 'अटी', 'निकष', 'शर्तें', 'शर्त', 'मानदंड',
            'who qualifies', 'who is eligible', 'कोण पात्र', 'कौन पात्र', 'कौन योग्य')
NEW_SEARCH = ('find other schemes', 'another scheme', 'new search', 'start a new search', 'other schemes',
              'which pension', 'which schemes', 'कोणती पेन्शन', 'कौन सी पेंशन', 'kaunsi pension',
              'which pension schemes', 'find pension schemes', 'दुसरी योजना', 'इतर योजना', 'नवी योजना शोधा',
              'कोणत्या पेन्शन योजना', 'दूसरी योजना', 'अन्य योजनाएँ', 'कौन सी पेंशन योजनाएँ')
DETAIL = ('in detail', 'full details', 'सविस्तर', 'विस्तार से', 'पूरी जानकारी')

SAFE_VOICE_QUESTIONS = (
    'what documents do i need', 'which documents are required', 'how do i apply', 'where do i apply',
    'what are the benefits', 'what is the benefit', 'कागदपत्रे कोणती लागतील', 'कोणती कागदपत्रे लागतील',
    'अर्ज कसा करायचा', 'अर्ज कुठे करायचा', 'किती रक्कम मिळते', 'कौन से दस्तावेज चाहिए',
    'कौन से कागज चाहिए', 'आवेदन कैसे करें', 'आवेदन कहाँ करें', 'कितनी राशि मिलती है',
)


def has_any(text: str, words: tuple[str, ...]) -> bool:
    return any(contains(text, word) for word in words)


def plain_digits(text: str) -> str:
    return ''.join(str(unicodedata.decimal(char)) if char.isdecimal() else char
                   for char in unicodedata.normalize('NFKC', text) if unicodedata.category(char) != 'Cf')


def identify_language(text: str) -> tuple[Language, DetectedLanguage]:
    counts = {lang: sum(contains(text, word) for word in cues) for lang, cues in [('mr', MARATHI), ('hi', HINDI)]}
    devanagari = bool(re.search(r'[\u0900-\u097f]', text))
    preferred = 'mr' if counts['mr'] > counts['hi'] else 'hi'
    if not devanagari and not any(counts.values()):
        return 'en', 'en'
    mixed = (counts['mr'] and counts['hi']) or (
        devanagari and bool(re.search('[a-z]{2,}', text))
    ) or (not devanagari and has_any(text, ('pension', 'apply', 'documents', 'checklist', 'income', 'age', 'bpl')))
    return preferred, 'mixed' if mixed else preferred


def requested_language(text: str) -> Language | None:
    for language, names in LANGUAGE_NAMES.items():
        direct = any(contains(text, phrase) for name in names for phrase in (
            f'in {name}', f'{name} में', f'{name} mein', f'{name} me', f'{name} मध्ये',
        ))
        if text in names or direct or (has_any(text, names) and has_any(text, (
            'speak', 'respond', 'answer', 'reply', 'switch', 'बोलो', 'बोलिए', 'बताइए', 'बात', 'सांगा', 'बोला', 'उत्तर द्या', 'bolo',
        ))) or (language == 'mr' and has_any(text, ('मराठीत', 'मराठीमध्ये'))) or (
            language == 'hi' and has_any(text, ('हिंदीत', 'हिंदीमध्ये'))
        ) or (language == 'en' and contains(text, 'इंग्रजीत')):
            return language
    return None


def local_intent(text: str, named: bool) -> Intent | None:
    if has_any(text, ('compare', 'comparison', 'difference between', 'तुलना', 'फरक', 'अंतर', 'फर्क')):
        return Intent.COMPARE
    for intent, terms in ROUTES.items():
        if has_any(text, terms):
            if intent == Intent.RESET and not any(
                text in {term, f'please {term}', f'{term} please', f'{term} करा', f'{term} करो',
                         f'{term} शुरू करो', f'{term} शुरू करें', f'{term} सुरू करा'} for term in terms
            ):
                continue
            if intent == Intent.ELIGIBILITY and has_any(text, CRITERIA) and not has_any(text, PERSONAL):
                return Intent.CRITERIA
            if intent == Intent.DISCOVERY and named:
                return Intent.CRITERIA if has_any(text, CRITERIA) else Intent.INFORMATION
            return intent
    if named:
        return Intent.CRITERIA if has_any(text, CRITERIA) else Intent.INFORMATION
    if text in {'hi', 'hello', 'hey', 'नमस्ते', 'नमस्कार', 'namaste', 'namaskar', 'good morning'}:
        return Intent.GREETING
    return None


def safe_voice_question(text: str) -> bool:
    return not SENSITIVE.search(plain_digits(text)) and normalize(text) in SAFE_VOICE_QUESTIONS


@dataclass
class Facts:
    values: dict = field(default_factory=dict)
    district: str | None = None
    subject: str | None = None
    clarification: str | None = None
    unconfirmed_income: float | None = None


def parse_facts(message: str, context: Context) -> Facts:
    raw = plain_digits(message).casefold()
    text = normalize(raw)
    facts = Facts()
    relatives = [name for name, words in RELATIONS.items() if has_any(text, words)]
    self_reference = has_any(text, SELF)
    if len(relatives) > 1 or (relatives and self_reference):
        return Facts(clarification='applicant')
    if relatives:
        relation = relatives[0]
        if has_any(text, ('another', 'other', 'दूसरे', 'दूसरी', 'दुसऱ्या')):
            relation = f'other_{relation}'
        facts.subject = relation
    elif self_reference:
        facts.subject = 'self'
    elif has_any(text, ('for them', 'someone else', 'उनके लिए', 'त्यांच्यासाठी')) and context['subject'] == 'self':
        return Facts(clarification='applicant')
    if context['pending'] == 'applicant' and facts.subject is None:
        return Facts(clarification='applicant')
    same_subject = facts.subject in (None, context['subject']) and not (
        facts.subject and facts.subject.startswith('other_')
    )
    pending = context['pending'] if same_subject else None
    numbers = re.findall(NUMBER, raw)
    bare_number = bool(re.fullmatch(rf'\s*{NUMBER}\s*[।.!]?\s*', raw))
    # No implicit reuse of an amount once the conversation has moved to a different applicant.
    carried_income = context['pending_income'] if same_subject and pending == 'income_period' else None
    annual = bool(re.search(ANNUAL, raw))
    monthly = bool(re.search(MONTHLY, raw))
    has_income = bool(re.search(INCOME, raw) or '₹' in raw or re.search(r'\b(?:rs|inr|rupees)\b|रुपये|रुपय', raw))
    in_maharashtra = has_any(text, MAHARASHTRA)
    residency = bool(re.search(RESIDENCY, raw) and in_maharashtra)
    personal_question = facts.subject is not None or pending == 'age' or has_any(text, ('am i', 'क्या मैं', 'मी'))
    relative_age = bool(relatives and not has_income and not residency and re.search(rf'\bis\s+{NUMBER}', raw))
    anchored_age = bool(re.search(AGE, raw) or re.search(rf'\bi am\s+{NUMBER}', raw) or relative_age)
    anchored_age = anchored_age and ('?' not in raw or personal_question)
    if anchored_age or (pending == 'age' and bare_number):
        age_numbers = re.findall(rf'(?:{AGE})\s*(?:is|है|आहे|of|का|ची|[:=])?\s*({NUMBER})', raw)
        age_numbers += re.findall(rf'({NUMBER})\s*(?:years old|साल|वर्षे|वर्षांचा|वर्षांची)', raw)
        ages = age_numbers or numbers
        if len(set(ages)) == 1 and len(numbers) <= (2 if has_income or residency else 1) and ages[0].isdecimal() and 0 <= int(ages[0]) <= 130:
            facts.values['age'] = int(ages[0])
        elif numbers:
            facts.values['age'] = None
            facts.clarification = 'age'
    describing_rule = has_any(text, ('income limit', 'income threshold', 'income requirement', 'आय सीमा', 'उत्पन्न मर्यादा'))
    if (has_income and numbers and not describing_rule and ('?' not in raw or personal_question)) or (
        pending in {'annual_income_inr', 'income_period', 'income_amount'} and (bare_number or annual or monthly)
    ):
        amounts = re.findall(rf'(?:{INCOME})\s*(?:is|है|आहे|[:=])?\s*(?:₹\s*)?({NUMBER})', raw)
        amounts += re.findall(rf'({NUMBER})\s*(?:{MONTHLY}|{ANNUAL}|रुपये|rupees)', raw)
        amounts = amounts or numbers
        distinct_numbers = {number.replace(',', '') for number in numbers}
        distinct_amounts = {number.replace(',', '') for number in amounts}
        if 'age' in facts.values and len(distinct_amounts) == 1:
            distinct_numbers.discard(str(facts.values['age']))
        new_amount = (float(next(iter(distinct_amounts)))
                      if len(distinct_amounts) == 1 and len(distinct_numbers) <= 1 else None)
        amount = new_amount if new_amount is not None else carried_income if not numbers else None
        if re.search(r'\b(?:lakh|lac|crore|thousand|k)\b|लाख|करोड़|हजार|हज़ार', raw):
            amount = None
        if amount is not None and not math.isfinite(amount * 12):
            amount = None
        if amount is None:
            facts.values['annual_income_inr'] = None
            facts.clarification = 'income_amount'
        elif annual == monthly:
            facts.values['annual_income_inr'] = None
            facts.unconfirmed_income = amount
            facts.clarification = 'income_period'
        else:
            facts.values['annual_income_inr'] = round(amount * (12 if monthly else 1), 2)

    yes = bool(re.search(rf'^(?:{YES})(?:\s|$)', text))
    no = bool(re.search(rf'(?:^|\s)(?:{NO})(?:\s|$)', text)) or has_any(text, ('don t', 'doesn t'))
    bpl = has_any(text, ('bpl', 'बीपीएल', 'बी पी एल', 'below poverty line', 'दारिद्र्य रेषा'))
    conflicting_bpl = bpl and bool(re.search(
        r'(?:on the bpl list|in the bpl list|bpl yes|बीपीएल यादीत आहे|बीपीएल सूची में हूँ).{0,35}'
        r'(?:not on|not in|bpl no|नाही|नहीं)|(?:not on|not in) the bpl list.{0,25}(?:am|also) on the bpl list', raw,
    ))
    if pending in {'is_bpl', 'has_other_monthly_government_benefit'} and yes and no and not bpl:
        facts.values[pending] = None
        facts.clarification = pending
    if bpl and (has_any(text, UNCERTAIN) or conflicting_bpl):
        facts.values['is_bpl'] = None
        facts.clarification = facts.clarification or 'is_bpl'
    elif bpl and not text.endswith('क्या') and '?' not in raw:
        negative_bpl = re.search(
            rf'\b(?:{NO}|non)\s*(?:(?:in|on)\s+)?(?:the\s+)?bpl|(?:bpl|बीपीएल).{{0,30}}(?:नाही|नहीं|nahi|not)'
            r"|(?:don['’]t|doesn['’]t|do not|does not) have (?:a )?bpl", raw,
        )
        positive_bpl = has_any(text, ('on the bpl list', 'in the bpl list', 'bpl list', 'bpl card', 'bpl household', 'बीपीएल यादीत', 'bpl यादीत', 'बीपीएल सूची में', 'bpl list mein', 'bpl mein'))
        if negative_bpl or (no and raw.startswith(('no ', 'नहीं ', 'नाही ', 'nahi '))):
            facts.values['is_bpl'] = False
        elif yes or positive_bpl or text in {'i am bpl', 'bpl yes', 'मैं बीपीएल में हूँ'} or (
            pending == 'is_bpl' and text in {'bpl', 'बीपीएल'}
        ):
            facts.values['is_bpl'] = True
    elif pending == 'is_bpl' and text in re.findall(r'[^|]+', f'{YES}|{NO}'):
        facts.values['is_bpl'] = yes

    negated_residency = residency and bool(re.search(
        r"\b(?:don['’]t|doesn['’]t|do not|does not|no longer|never|not)\s+(?:currently\s+)?(?:live|reside)"
        r"|(?:राहत|राहतो|राहते|रहता|रहती|रहते)\s+(?:नाही|नहीं)"
        r"|(?:नाही|नहीं)\s+(?:राहत|राहतो|राहते|रहता|रहती|रहते)", raw,
    ))
    if not negated_residency and (residency or pending == 'maharashtra_residency_years'):
        durations = re.findall(rf'({NUMBER})\s*(?:years|वर्षे|वर्ष|साल|varsh)(?!\s+old)', raw)
        if not durations and pending == 'maharashtra_residency_years' and bare_number:
            durations = numbers
        if 'age' in facts.values and len(durations) > 1:
            durations = [duration for duration in durations if duration != str(facts.values['age'])]
        if anchored_age and len(numbers) == 1:
            durations = []
        if len(durations) == 1 and durations[0].isdecimal() and int(durations[0]) <= 130:
            facts.values['maharashtra_residency_years'] = int(durations[0])
    if negated_residency:
        facts.values.update(state=None, maharashtra_residency_years=None)
        facts.clarification = facts.clarification or 'state'
    elif in_maharashtra and (residency or pending == 'state' or text in MAHARASHTRA):
        facts.values['state'] = 'Maharashtra'
    elif not numbers and (outside := re.fullmatch(r'(?:i live|i reside|she lives|he lives) in (.+)', text)):
        try:
            facts.values['state'] = PLACE.validate_python(outside[1])
        except ValidationError:
            pass
    elif pending == 'state' and not has_any(text, UNCERTAIN) and not numbers and len(text.split()) <= 3 and not (
        bpl or yes or no or local_intent(text, False) or text in {'thanks', 'thank you', 'धन्यवाद', 'आभार', 'thankyou'}
    ):
        try:
            facts.values['state'] = PLACE.validate_python(text)
        except ValidationError:
            pass
    if len(numbers) == 1 and numbers[0].isdecimal() and int(numbers[0]) <= 100 and (
        '%' in raw or (pending == 'disability_percent' and bare_number)
    ):
        facts.values['disability_percent'] = int(numbers[0])
    if has_any(text, ('disability', 'disabled', 'divyang', 'दिव्यांग', 'दिव्यांगता', 'अपंग')) and not no:
        if has_any(text, ('i have', 'i am', 'has', 'is', 'आहे', 'है')) or pending == 'beneficiary_category':
            facts.values['beneficiary_category'] = BeneficiaryCategory.DISABILITY
    if has_any(text, ('destitute widow', 'निराधार विधवा', 'बेसहारा विधवा')):
        facts.values['beneficiary_category'] = BeneficiaryCategory.DESTITUTE_WIDOW
    if pending == 'beneficiary_category' and 'beneficiary_category' not in facts.values:
        if exact_category := next((category for category in BeneficiaryCategory if text in {category.value, category.value.replace('_', ' ')}), None):
            facts.values['beneficiary_category'] = exact_category
    other_assistance = has_any(text, (
        'other government', 'monthly assistance', 'monthly government', 'other monthly', 'other pension',
        'इतर सरकारी', 'दुसऱ्या सरकारी', 'दूसरी सरकारी', 'dusri sarkari',
    ))
    if other_assistance or (pending == 'has_other_monthly_government_benefit' and text in re.findall(r'[^|]+', f'{YES}|{NO}')):
        if has_any(text, UNCERTAIN) or (yes and no):
            facts.values['has_other_monthly_government_benefit'] = None
            facts.clarification = 'has_other_monthly_government_benefit'
        elif yes or no or has_any(text, ('receive', 'receiving', 'मिलती', 'मिळते')):
            facts.values['has_other_monthly_government_benefit'] = not no
    facts.district = next((key for key in DISTRICTS if contains(text, key)), None)
    return facts


def applicant_with_facts(applicant: Applicant, facts: Facts) -> Applicant:
    values = applicant.model_dump() | facts.values
    return Applicant.model_validate(values)
