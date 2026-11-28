import re

from schemes.eligibility import QUESTIONS
from schemes.models import AssessmentStatus, Benefit, Checklist

from .models import Language

# All spoken facts come from these reviewed templates and the validated scheme records.
COPY = {
    'greeting': ('Hello. I can help you find Maharashtra pension schemes and check which documents you may need.', 'नमस्ते। मैं महाराष्ट्र की पेंशन योजनाएँ और ज़रूरी कागज़ात समझने में मदद कर सकता हूँ।', 'नमस्कार. महाराष्ट्रातील पेन्शन योजना आणि लागणारी कागदपत्रे समजून घेण्यासाठी मी मदत करू शकतो.'),
    'reset': ('I cleared the applicant details and the previous conversation.', 'आवेदक की जानकारी और पिछली बातचीत हटा दी गई है।', 'अर्जदाराची माहिती आणि मागील संभाषण हटवले आहे.'),
    'no_previous': ('There is no previous answer to repeat.', 'दोहराने के लिए कोई पिछला जवाब नहीं है।', 'पुन्हा सांगण्यासाठी मागील उत्तर उपलब्ध नाही.'),
    'language': ('I’ll answer in English. How can I help with a pension scheme?', 'मैं हिंदी में जवाब दूँगा। पेंशन योजना के बारे में आप क्या जानना चाहते हैं?', 'मी मराठीत उत्तर देईन. पेन्शन योजनेबद्दल तुम्हाला काय जाणून घ्यायचे आहे?'),
    'unsupported': ('I can help with Maharashtra pensions, preliminary eligibility, documents and application guidance.', 'मैं महाराष्ट्र की पेंशन योजनाओं, शुरुआती पात्रता, कागज़ात और आवेदन के बारे में मदद कर सकता हूँ।', 'मी महाराष्ट्रातील पेन्शन योजना, प्राथमिक पात्रता, कागदपत्रे आणि अर्ज याबद्दल मदत करू शकतो.'),
    'sensitive': ('Please remove private identifiers or credentials and send your question again.', 'कृपया निजी पहचान संख्या या गोपनीय जानकारी हटाकर सवाल फिर भेजें।', 'कृपया वैयक्तिक ओळख क्रमांक किंवा गोपनीय माहिती काढून प्रश्न पुन्हा पाठवा.'),
    'discovery': ('I can help you explore {names} in Maharashtra.', 'महाराष्ट्र में {names} की जानकारी उपलब्ध है।', 'महाराष्ट्रात {names} यांची माहिती उपलब्ध आहे.'),
    'continue_discovery': ('One more detail will help narrow the options.', 'एक और जानकारी से योजना चुनने में मदद मिलेगी।', 'आणखी एका माहितीवरून योग्य पर्याय शोधता येईल.'),
    'choose_scheme': ('Which pension scheme would you like to check?', 'आप किस पेंशन योजना की जानकारी चाहते हैं?', 'तुम्हाला कोणती पेन्शन योजना तपासायची आहे?'),
    'information': ('I found the verified scheme record for {name}. I can explain eligibility, payments, documents or where to apply.', 'मुझे {name} की आधिकारिक जानकारी मिली। मैं पात्रता, राशि, कागज़ात या आवेदन की जगह बता सकता हूँ।', '{name} या योजनेची पडताळलेली माहिती उपलब्ध आहे. मी पात्रता, रक्कम, कागदपत्रे किंवा अर्ज कुठे करायचा ते सांगू शकतो.'),
    'application': ('For {name}, ask the Talathi office or the Tehsildar’s Special Assistance branch for the prescribed form. Ask for a receipt when you submit it.', '{name} के लिए निर्धारित फ़ॉर्म तलाठी कार्यालय या तहसीलदार की विशेष सहायता शाखा से माँगें। फ़ॉर्म जमा करने पर रसीद लें।', '{name} या योजनेचा विहित अर्ज तलाठी कार्यालयात किंवा तहसीलदारांच्या विशेष सहाय्य शाखेत मागा. अर्ज दिल्यावर पावती घ्या.'),
    'documents': ('For {name}, start with {items}. The receiving office can confirm which other documents apply.', '{name} के लिए {items} तैयार रखें। बाकी ज़रूरी कागज़ात की पुष्टि संबंधित कार्यालय से करें।', '{name} या योजनेसाठी {items} तयार ठेवा. आणखी कोणती कागदपत्रे लागतील ते संबंधित कार्यालयात तपासा.'),
    'document_list': ('I’ve prepared the document checklist for {name}. Confirm the list with the receiving office.', 'मैंने {name} के लिए कागज़ात की सूची तैयार की है। संबंधित कार्यालय से सूची की पुष्टि करें।', '{name} या योजनेसाठी कागदपत्रांची यादी तयार केली आहे. संबंधित कार्यालयात ही यादी तपासून घ्या.'),
    'benefit_state': ('For {name}, the standard state-only payment is {amount} rupees per month for eligible recipients.', '{name} में पात्र लोगों के लिए केवल राज्य योजना की सामान्य राशि {amount} रुपये प्रति माह है।', '{name} या योजनेत पात्र लाभार्थ्यांसाठी केवळ राज्य योजनेची सामान्य रक्कम दरमहा {amount} रुपये आहे.'),
    'benefit_combined': ('For {name}, the standard combined Maharashtra amount is {amount} rupees per month for eligible recipients aged {age} or older.', '{name} में {age} वर्ष या उससे अधिक उम्र के पात्र लोगों के लिए महाराष्ट्र में कुल सामान्य राशि {amount} रुपये प्रति माह है।', '{name} या योजनेत {age} वर्षे किंवा अधिक वयाच्या पात्र लाभार्थ्यांसाठी महाराष्ट्रातील एकत्रित सामान्य रक्कम दरमहा {amount} रुपये आहे.'),
    'benefit_disability': ('The published amount for eligible disability beneficiaries covered by the order is {amount} rupees per month. The government office confirms whether the order applies.', 'आदेश के तहत पात्र दिव्यांग लाभार्थियों के लिए प्रकाशित राशि {amount} रुपये प्रति माह है। यह आदेश लागू होता है या नहीं, इसकी पुष्टि सरकारी कार्यालय करेगा।', 'आदेशात समाविष्ट पात्र दिव्यांग लाभार्थ्यांसाठी दरमहा {amount} रुपये नमूद आहेत. हा आदेश लागू होतो की नाही ते सरकारी कार्यालय ठरवेल.'),
    'benefit_details': ('The verified benefit details include amounts for different routes. The office can confirm which route applies.', 'आधिकारिक जानकारी में अलग-अलग विकल्पों की राशि दी गई है। संबंधित कार्यालय बताएगा कि कौन सा विकल्प लागू है।', 'पडताळलेल्या माहितीत वेगवेगळ्या गटांसाठी रक्कम दिली आहे. कोणता गट लागू होतो ते संबंधित कार्यालय सांगेल.'),
    'potentially_eligible': ('The applicant’s details match a preliminary screening route for {name}. The government office makes the final decision.', 'आवेदक की जानकारी {name} की शुरुआती जाँच के एक विकल्प से मेल खाती है। अंतिम फ़ैसला सरकारी कार्यालय करेगा।', 'अर्जदाराची माहिती {name} या योजनेच्या प्राथमिक तपासणीतील एका पर्यायाशी जुळते. अंतिम निर्णय सरकारी कार्यालय घेईल.'),
    'criteria_not_met': ('The information given does not meet the preliminary criteria for {name}. The receiving office can review the case.', 'दी गई जानकारी {name} की शुरुआती शर्तें पूरी नहीं करती। संबंधित कार्यालय इस मामले की जाँच कर सकता है।', 'दिलेली माहिती {name} या योजनेच्या प्राथमिक अटी पूर्ण करत नाही. संबंधित कार्यालय अर्जाची तपासणी करू शकते.'),
    'insufficient_information': ('I need one more detail to continue checking {name}.', '{name} की जाँच आगे बढ़ाने के लिए एक जानकारी चाहिए।', '{name} या योजनेची तपासणी पुढे नेण्यासाठी अजून एक माहिती हवी आहे.'),
    'requires_manual_verification': ('The published rules for {name} require the office to check this case. Please confirm with the Tehsildar’s office.', '{name} के प्रकाशित नियमों के अनुसार इस मामले की जाँच कार्यालय में होगी। कृपया तहसीलदार कार्यालय से पुष्टि करें।', '{name} या योजनेच्या प्रकाशित नियमांनुसार हे प्रकरण कार्यालयात तपासावे लागेल. कृपया तहसीलदार कार्यालयात खात्री करा.'),
    'source_conflict': ('The official sources give different rules for this case. Please confirm eligibility with the Tehsildar’s office.', 'इस मामले के लिए आधिकारिक स्रोतों में अलग-अलग नियम हैं। कृपया तहसीलदार कार्यालय से पात्रता की पुष्टि करें।', 'या प्रकरणासाठी अधिकृत स्रोतांमध्ये वेगवेगळे नियम दिले आहेत. कृपया तहसीलदार कार्यालयात पात्रतेची खात्री करा.'),
    'outside_supported_scope': ('I can check eligibility for applications in Maharashtra.', 'मैं महाराष्ट्र में आवेदन के लिए पात्रता जाँच सकता हूँ।', 'मी महाराष्ट्रातील अर्जांसाठी पात्रता तपासू शकतो.'),
    'more_details': ('The detailed record includes official sources.', 'विस्तृत जानकारी में आधिकारिक स्रोत दिए गए हैं।', 'सविस्तर माहितीत अधिकृत स्रोत दिले आहेत.'),
    'applicant': ('Whose eligibility are we checking, yours or a family member’s?', 'किसकी पात्रता जाँचनी है, आपकी या परिवार के किसी सदस्य की?', 'आपण कोणाची पात्रता तपासत आहोत, तुमची की कुटुंबातील दुसऱ्या व्यक्तीची?'),
    'income_period': ('Is that household income for one month or for a full year?', 'यह परिवार की एक महीने की आय है या पूरे साल की?', 'हे कुटुंबाचे एका महिन्याचे उत्पन्न आहे की पूर्ण वर्षाचे?'),
    'income_amount': ('What is the total household income in rupees for a full year or for one month?', 'परिवार की कुल आय रुपये में कितनी है, पूरे साल की या एक महीने की?', 'कुटुंबाचे पूर्ण वर्षाचे किंवा एका महिन्याचे एकूण उत्पन्न रुपयांत किती आहे?'),
    'state': (QUESTIONS['state'], 'आवेदक अभी किस राज्य में रहते हैं?', 'अर्जदार सध्या कोणत्या राज्यात राहतात?'),
    'age': ('What is the applicant’s age in completed years?', 'आवेदक की उम्र पूरे साल में कितनी है?', 'अर्जदाराचे पूर्ण वय किती वर्षे आहे?'),
    'is_bpl': (QUESTIONS['is_bpl'], 'क्या आवेदक का परिवार सरकारी बीपीएल सूची में है?', 'अर्जदाराचे कुटुंब अधिकृत बीपीएल यादीत आहे का?'),
    'annual_income_inr': (QUESTIONS['annual_income_inr'], 'परिवार की सालाना आय रुपये में कितनी है?', 'कुटुंबाचे वार्षिक उत्पन्न रुपयांत किती आहे?'),
    'beneficiary_category': (QUESTIONS['beneficiary_category'], 'आवेदक किस लाभार्थी श्रेणी में आते हैं, जैसे दिव्यांग या निराधार विधवा?', 'अर्जदार कोणत्या लाभार्थी गटात येतात, उदाहरणार्थ दिव्यांग किंवा निराधार विधवा?'),
    'maharashtra_residency_years': (QUESTIONS['maharashtra_residency_years'], 'आवेदक महाराष्ट्र में कितने पूरे साल से रह रहे हैं?', 'अर्जदार महाराष्ट्रात किती पूर्ण वर्षे राहिले आहेत?'),
    'disability_percent': (QUESTIONS['disability_percent'], 'दिव्यांगता प्रमाणपत्र पर कितने प्रतिशत लिखा है?', 'दिव्यांगत्व प्रमाणपत्रावर किती टक्के नमूद आहेत?'),
    'has_other_monthly_government_benefit': (QUESTIONS['has_other_monthly_government_benefit'], 'क्या आवेदक को किसी और सरकारी योजना से हर महीने आर्थिक सहायता मिलती है?', 'अर्जदाराला दुसऱ्या सरकारी योजनेतून दरमहा आर्थिक मदत मिळते का?'),
}
DOCUMENT_NAMES = {
    'Prescribed application form': ('the application form', 'आवेदन फ़ॉर्म', 'अर्जाचा नमुना'),
    'Proof of age': ('proof of age', 'उम्र का प्रमाण', 'वयाचा पुरावा'),
    'Residence certificate': ('a residence certificate', 'निवास प्रमाणपत्र', 'रहिवासी दाखला'),
    'Certified BPL-list extract': ('the certified BPL list extract', 'बीपीएल सूची की प्रमाणित प्रति', 'बीपीएल यादीचा प्रमाणित उतारा'),
    'Household income certificate': ('the household income certificate', 'परिवार का आय प्रमाणपत्र', 'कुटुंबाचा उत्पन्न दाखला'),
    'Unique Disability ID (UDID) card': ('the disability ID card', 'दिव्यांग पहचान पत्र', 'दिव्यांग ओळखपत्र'),
}
LANGUAGE_INDEX = {'en': 0, 'hi': 1, 'mr': 2}


def say(language: Language, key: str, **values: str | int) -> str:
    return COPY[key][LANGUAGE_INDEX[language]].format(**values)


def document_summary(language: Language, name: str, checklist: Checklist, is_bpl: bool | None) -> str:
    labels = []
    tailored = []
    for doc in checklist.required_documents:
        if doc.name in DOCUMENT_NAMES:
            label = DOCUMENT_NAMES[doc.name][LANGUAGE_INDEX[language]]
            if doc.categories or (doc.route and is_bpl is not None):
                tailored.append(label)
            elif not doc.route:
                labels.append(label)
    items = [*labels[:2], *tailored[:1]] if tailored else labels[:3]
    return say(language, 'documents', name=name, items=', '.join(items)) if items else say(language, 'document_list', name=name)


def benefit_summary(language: Language, name: str, benefits: tuple[Benefit, ...], assessment_status: AssessmentStatus | None, disability: bool) -> str:
    if assessment_status == AssessmentStatus.REQUIRES_MANUAL_VERIFICATION:
        return say(language, 'benefit_details')
    if disability:
        category_amount = next((item for item in benefits if item.component == 'total' and 'disability' in item.text.casefold()), None)
        return say(language, 'benefit_disability', amount=category_amount.monthly_inr) if category_amount else say(language, 'benefit_details')
    standard = next((item for item in benefits if item.component in {'state_scheme', 'combined_total'}), None)
    if standard is None:
        return say(language, 'benefit_details')
    if standard.component == 'combined_total':
        minimum_age = re.search(r'\b(\d+) or older\b', standard.text)
        if minimum_age is None:
            return say(language, 'benefit_details')
        return say(language, 'benefit_combined', name=name, age=minimum_age[1], amount=standard.monthly_inr)
    return say(language, 'benefit_state', name=name, amount=standard.monthly_inr)
