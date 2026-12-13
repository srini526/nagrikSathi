import re
from dataclasses import dataclass

from .models import InputLanguage, Language
from .retrieval import contains, normalize

NAMES: dict[InputLanguage, tuple[str, ...]] = {
    'en': ('english', 'इंग्लिश', 'अंग्रेजी', 'अंग्रेज़ी', 'इंग्रजी', 'इंग्रजीत', 'इंग्रजीमध्ये'),
    'hi': ('hindi', 'हिन्दी', 'हिंदी', 'हिंदीत', 'हिंदीमध्ये'),
    'mr': ('marathi', 'मराठी', 'मराठीत', 'मराठीमध्ये'),
    'unsupported': (
        'tamil', 'telugu', 'kannada', 'gujarati', 'bengali', 'punjabi', 'odia', 'malayalam', 'urdu',
        'nepali', 'sanskrit', 'french', 'spanish', 'german', 'arabic', 'mandarin', 'chinese', 'japanese',
        'तमिळ', 'तमिल', 'गुजराती', 'बंगाली', 'कन्नड', 'कन्नड़', 'तेलुगू', 'पंजाबी', 'उर्दू', 'नेपाली',
    ),
}
LANGUAGE_CODE_PATTERN = r'^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,3}$'
TARGETS = {normalize(name): language for language, names in NAMES.items() for name in names}
NAMES_PATTERN = '|'.join(sorted(map(re.escape, TARGETS), key=len, reverse=True))
TARGET = rf'(?P<target>{NAMES_PATTERN})(?= |$)'
UI_TARGET = r'(?:dashboard|interface|ui|app|menu|display)(?: language)?'
NATIVE_DASHBOARD = re.compile(r'(?<!\S)(?:डॅशबोर्ड(?:ची)?|डैशबोर्ड(?: की)?|अॅपची|ऐप की|इंटरफेस(?:ची| की)?) भाषा(?= |$)')
LANGUAGE_COMMAND = re.compile(
    rf'(?<!\S)(?:(?:(?:respond|answer|reply|speak|talk|switch|use|continue|change)'
    rf'(?: (?:to me|the language|language|in conversation|(?:the )?{UI_TARGET}))? (?:in |to )?{TARGET})'
    rf'|(?:{NAMES_PATTERN})(?: में| में ही| मध्ये| mein| me| madhe)? '
    rf'(?:बताइए|बताएं|बताओ|बोलिए|बोलो|बात करें|बात करो|जवाब दीजिए|जवाब दें|जवाब दो|उत्तर दें|उत्तर द्या|सांगा|बोला|bolo|batao|bola|sanga|jawab do))(?= |$)'
)
UNSUPPORTED_SCRIPT = re.compile(r'[\u0600-\u06ff\u0750-\u077f\u0980-\u0dff\u0e00-\u0e7f'
                                r'\u0400-\u052f\u0590-\u05ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]')
OTHER_WORDS = frozenset(
    'bonjour bonsoir voudrais comment quels merci je vous salut hola necesito cuáles quiero puedo gracias '
    'dónde documentos ich welche brauche bitte guten danke wo que preciso ajuda obrigada'.split()
)
MARATHI = frozenset(
    'मला माझं माझे माझी माझ्या माझा वय आहे आहेत आहात पेन्शन कागदपत्रे कागदपत्र कागदपत्रांची '
    'कागदपत्रं कागदपत्रांसह सांगा सांगाल किती नाही राहतो राहते राहत महाराष्ट्रात कुठे कसा कशी कोणती कोणत्या '
    'लागतील लागतात पाहिजे अर्ज करायचा करावा यासाठी त्यासाठी माहिती योजनांची निवडा दाखवा अहवाल '
    'तयारकरा मुख्य पानावर करा पहिली दुसरी तिसरी वार्षिक वर्षे वर्षांचा रक्कम उत्पन्न महिन्याला दरमहा '
    'mala majha majhe majhi maza mazhe mazhi vay ahe aahe sanga saanga rahto rahato maharashtrat '
    'kuthe kasa kashi konti konati lagtil lagtat pahije pahayje arj karaycha kagadpatre mahiti '
    'dakhva dakhava kara malaa majhya varshala pagaar'.split()
)
HINDI = frozenset(
    'मुझे मेरा मेरी मेरे उम्र उमर है हैं हूँ हूं पेंशन चाहिए बताइए बताएं बताओ बोलो बोलिए कितना कितनी '
    'दस्तावेज दस्तावेज़ दस्तावेजों कागज कागज़ आवेदन इसके इसकेलिए इसकेलिये इसकेलिए कहाँ कहां कौनसी '
    'कैसे करना करनी करें करो दिखाओ दिखाइए पहली दूसरी तीसरी नहीं नही लिए लगेंगे लगते रहता रहती रहते '
    'सालाना आय राशि शुरू नई बातचीत दोबारा रिपोर्ट बनाओ पृष्ठ जाइए बनाएँ '
    'mujhe mera meri mere umar umra hai hain hoon hun chahiye chaahiye karna karni karo kare kaise '
    'batao bataiye kitna kitni lagte lagenge kya kaun kaunsi kahan kaha liye nahi nahin rehta rehti '
    'aavedan avedan kagaz kagaj dikhao banao saalana kitne phir bolo dobara kaunse'.split()
)
ENGLISH = frozenset(
    'i my you what which how where who when am is are can could do does did need must would '
    'live years old annual have want please show open prepare create change switch select '
    'choose why here welcome screen repeat reset hello thanks good confirm new start again say answer speak reply respond'.split()
)
ENGLISH_TOPICS = frozenset(
    'application apply pension scheme schemes document documents checklist eligibility eligible '
    'report benefit benefits income age home requirements review required criteria'.split()
)
AMBIGUOUS = frozenset({
    '', 'yes', 'yeah', 'yep', 'ok', 'okay', 'sure', 'right', 'no', 'nope', 'yes please', 'no thanks',
    'हो', 'होय', 'हां', 'हाँ', 'जी', 'जी हां', 'जी हाँ', 'नाही', 'नही', 'नहीं', 'ठीक', 'ठीक है', 'ठीक आहे',
    'haan', 'han', 'ha', 'ho', 'nahi', 'nahin', 'theek', 'theek hai', 'thik hai', 'hmm', 'bpl',
    'नमस्ते', 'नमस्कार', 'namaste', 'namaskar', 'maharashtra', 'महाराष्ट्र',
})
AMBIGUOUS_NUMBER = re.compile(r'\d+(?: \d+)*')


@dataclass(frozen=True)
class DetectedInput:
    language: InputLanguage | None = None
    mixed: bool = False
    ambiguous: bool = False


def detect_input(text: str, speech_code: str | None, probability: float | None) -> DetectedInput:
    if text in AMBIGUOUS or AMBIGUOUS_NUMBER.fullmatch(text):
        return DetectedInput(ambiguous=True)
    words = set(text.split())
    if UNSUPPORTED_SCRIPT.search(text) or len(words & OTHER_WORDS) >= 2 or (
        text in {'bonjour', 'bonsoir', 'hola', 'gracias'}
    ):
        return DetectedInput('unsupported')
    mr = len(words & MARATHI)
    hi = len(words & HINDI)
    en = len(words & ENGLISH)
    topics = words & ENGLISH_TOPICS
    code = (speech_code or '').partition('-')[0].lower()
    speech = code if code and code != 'und' and (probability is None or probability >= .70) else None
    devanagari = bool(re.search(r'[\u0900-\u097f]', text))

    if mr != hi and (devanagari or max(mr, hi) > 1 or en == 0):
        base = 'mr' if mr > hi else 'hi'
        return DetectedInput(base, bool(topics or en or min(mr, hi)))
    if devanagari and speech in {'hi', 'mr'}:
        return DetectedInput(speech, bool(topics or en or mr and hi))
    if not devanagari and (en and len(words) >= 2 or len(topics) >= 2 or text in {'hello', 'thanks'}):
        return DetectedInput('en')
    if speech and speech not in {'en', 'mr', 'hi'}:
        return DetectedInput('unsupported')
    if speech in {'mr', 'hi'} or speech == 'en' and not devanagari:
        return DetectedInput(speech, bool(speech != 'en' and topics))
    return DetectedInput()


def response_request(text: str) -> tuple[InputLanguage | None, bool]:
    if text in TARGETS:
        return TARGETS[text], False
    if re.search(r'(?<!\S)(?:do not|don t|never|मत|नको)(?= |$)', text):
        return None, False
    dashboard = bool(NATIVE_DASHBOARD.search(text) and re.search(r'(?<!\S)(?:बदला|बदलें|बदलिए|करा|करें|करो)(?= |$)', text))
    if dashboard:
        target = re.search(rf'(?<!\S){TARGET}', text)
        if target:
            return TARGETS[target['target']], True
    if command := LANGUAGE_COMMAND.search(text):
        target = command['target'] or command[0].split()[0]
        return TARGETS[target], bool(re.search(rf'\b{UI_TARGET}\b', command[0]))
    # Language modifiers can follow a question or an action, such as a replay or report.
    suffix = re.search(rf'(?:^| )(?:in {TARGET}|({NAMES_PATTERN})(?: में| मध्ये| mein| madhe))$', text)
    if suffix and not contains(text, 'available') and not contains(text, 'form in'):
        return TARGETS[suffix['target'] or suffix[2]], False
    if match := re.search(r'(?<!\S)(मराठीत|मराठीमध्ये|हिंदीत|हिंदीमध्ये|इंग्रजीत|इंग्रजीमध्ये)(?= |$)', text):
        return TARGETS[match[0]], False
    return None, False


def without_language_suffix(text: str) -> str:
    return re.sub(rf'(?: (?:in (?:{NAMES_PATTERN})|(?:{NAMES_PATTERN})(?: में| मध्ये| mein| madhe)'
                  r'|मराठीत|मराठीमध्ये|हिंदीत|हिंदीमध्ये|इंग्रजीत|इंग्रजीमध्ये))$', '', text)


def mix_english(text: str, language: Language, message: str) -> str:
    # Use familiar English terms inline in grounded copy. Scheme names and source evidence are separate.
    substitutions = {
        'mr': (('checklist', 'कागदपत्रांची यादी'), ('documents', 'कागदपत्रे'),
               ('apply', 'विहित अर्ज', 'application form')),
        'hi': (('checklist', 'कागज़ात की सूची'), ('documents', 'कागज़ात'),
               ('apply', 'फ़ॉर्म', 'form')),
        'en': (),
    }
    for term, localized, *replacement in substitutions[language]:
        if contains(message, term):
            text = re.sub(rf'(?<!\S){localized}(?=$|[\s,.।])', replacement[0] if replacement else term, text)
    return text
