"""Presentation of evaluated catalog rules. No applicant values or eligibility decisions here."""

from .models import CategoryCriterion, CriterionResult, Evidence, FlagCriterion, InputField, NumericCriterion, ReviewRule, RuleGroup

# Short phrases can be read aloud after a localized status. Preserve catalog wording in text.
LABELS = {
    "state": ("residence in Maharashtra", "महाराष्ट्रातील वास्तव्य", "महाराष्ट्र में निवास"),
    "age": ("age in years", "वय वर्षांमध्ये", "उम्र साल में"),
    "is_bpl": ("official BPL listing", "अधिकृत बीपीएल यादीत नाव", "सरकारी बीपीएल सूची में नाम"),
    "annual_income_inr": ("annual household income in rupees", "कुटुंबाचे वार्षिक उत्पन्न रुपयांत", "परिवार की सालाना आय रुपये में"),
    "beneficiary_category": ("the specified beneficiary category", "निर्दिष्ट लाभार्थी गट", "निर्धारित लाभार्थी श्रेणी"),
    "maharashtra_residency_years": ("years living in Maharashtra", "महाराष्ट्रातील वास्तव्याची वर्षे", "महाराष्ट्र में निवास के साल"),
    "disability_percent": ("certified disability percentage", "प्रमाणित दिव्यांगत्वाची टक्केवारी", "प्रमाणित दिव्यांगता का प्रतिशत"),
    "has_other_monthly_government_benefit": (
        "no separate monthly government assistance", "इतर मासिक सरकारी मदत नाही", "अलग से मासिक सरकारी सहायता नहीं"),
}
CATEGORIES = {
    "disability": ("disability category", "दिव्यांग प्रवर्ग", "दिव्यांग श्रेणी"),
    "destitute_adult": ("destitute adult category", "निराधार प्रौढ प्रवर्ग", "निराश्रित वयस्क श्रेणी"),
    "orphaned_child": ("orphaned child category", "अनाथ बालक प्रवर्ग", "अनाथ बालक श्रेणी"),
    "unmarried_woman": ("unmarried woman without support", "निराधार अविवाहित महिला", "निराश्रित अविवाहित महिला"),
}
OPERATORS = {
    "gte": ("at least {}", "किमान {}", "कम से कम {}"),
    "gt": ("above {}", "{} पेक्षा जास्त", "{} से अधिक"),
    "lt": ("below {}", "{} पेक्षा कमी", "{} से कम"),
    "lte": ("at most {}", "जास्तीत जास्त {}", "अधिकतम {}"),
    "eq": ("exactly {}", "नेमके {}", "ठीक {}"),
}
REVIEWS = {
    "age": ("national and Maharashtra age rules differ for ages 60 to 64",
            "६० ते ६४ वयासाठी केंद्र आणि राज्याच्या अटी वेगळ्या आहेत",
            "६० से ६४ साल की उम्र के लिए केंद्र और राज्य के नियम अलग हैं"),
    "annual_income_inr": ("official sources differ at exactly 21,000 rupees",
                          "नेमके २१,००० रुपये उत्पन्न असल्यास अधिकृत स्रोतांमध्ये फरक आहे",
                          "ठीक २१,००० रुपये की आय पर आधिकारिक स्रोतों में अंतर है"),
    "has_other_monthly_government_benefit": (
        "whether existing monthly assistance can be combined", "सध्याची मासिक मदत एकत्र घेता येईल का",
        "मौजूदा मासिक सहायता साथ मिल सकती है या नहीं"),
    "beneficiary_category": ("family and income conditions", "कुटुंब आणि उत्पन्नाच्या अटी", "परिवार और आय की शर्तें"),
    "maharashtra_residency_years": (
        "whether the residence exception applies", "रहिवासाची सूट लागू होते का", "निवास की छूट लागू होती है या नहीं"),
}
INACTIVE = ("This condition was not needed for this result.", "या निकालासाठी ही अट आवश्यक नव्हती.",
            "इस नतीजे के लिए यह शर्त ज़रूरी नहीं थी।")


def criterion(path: str, route: str | None, rule: Evidence, field: InputField, status: str) -> CriterionResult:
    labels = LABELS[field]
    if isinstance(rule, NumericCriterion):
        number = f"{rule.value:,g}"
        labels = tuple(f"{label} {op.format(number)}" for label, op in zip(labels, OPERATORS[rule.operator]))
    elif isinstance(rule, CategoryCriterion) and len(rule.categories) == 1:
        labels = CATEGORIES.get(rule.categories[0], labels)
    elif isinstance(rule, FlagCriterion) and field == "has_other_monthly_government_benefit" and rule.value:
        labels = ("existing monthly government assistance", "सध्याची मासिक सरकारी मदत", "मौजूदा मासिक सरकारी सहायता")
    elif isinstance(rule, ReviewRule):
        labels = REVIEWS[field]
    if status == "not_applicable":
        labels = INACTIVE
    return CriterionResult(id=path, field=field, route=route, text=rule.text, source_ids=rule.source_ids,
                           status=status, explanation=dict(zip(("en", "mr", "hi"), labels)))


def review_field(rule: ReviewRule) -> InputField:
    condition = rule.condition
    if isinstance(condition, RuleGroup):
        # Child and widow exceptions concern residence. The age conflict checks age alone.
        if any(item.kind == "category" for item in condition.rules):
            return "maharashtra_residency_years"
        condition = condition.rules[0]
    return getattr(condition, "field", "beneficiary_category")


def inactive(item: CriterionResult) -> CriterionResult:
    return item.model_copy(update={"status": "not_applicable", "explanation": dict(zip(("en", "mr", "hi"), INACTIVE))})
