import operator
from dataclasses import dataclass
from typing import Literal

from .knowledge import KnowledgeBase
from .models import (
    Applicant, Assessment, AssessmentStatus, Evidence, FlagCriterion,
    InputField, NumericCriterion, ReviewRule, Rule, RuleGroup, Scheme,
)

DISCLAIMER = (
    "This is preliminary guidance from the available rules. "
    "The government office decides eligibility, documents and payment."
)
MAHARASHTRA_NAMES = {"maharashtra", "mh", "in-mh", "महाराष्ट्र"}
QUESTIONS: dict[InputField, str] = {
    "state": "In which state do you currently live?",
    "age": "What is your age in completed years?",
    "is_bpl": "Is your household on the official Below Poverty Line (BPL) list?",
    "annual_income_inr": "What is your household's annual income in rupees?",
    "beneficiary_category": "Which beneficiary category applies to this application?",
    "maharashtra_residency_years": "How many completed years have you lived in Maharashtra?",
    "disability_percent": "What percentage is recorded on your disability certificate?",
    "has_other_monthly_government_benefit": "Do you already receive regular monthly financial assistance from another government scheme?",
}
COMPARISONS = {
    "gte": operator.ge, "gt": operator.gt, "lt": operator.lt,
    "lte": operator.le, "eq": operator.eq,
}
Outcome = Literal["match", "unmet", "unknown", "review"]


@dataclass(frozen=True)
class Evaluation:
    outcome: Outcome
    matched: tuple[Evidence, ...] = ()
    unmet: tuple[Evidence, ...] = ()
    missing: tuple[InputField, ...] = ()
    review: tuple[Evidence, ...] = ()


def evaluate(rule: Rule, applicant: Applicant) -> Evaluation:
    if isinstance(rule, RuleGroup):
        children = [evaluate(child, applicant) for child in rule.rules]
        outcomes = {child.outcome for child in children}
        if rule.kind == "any":
            outcome = next(item for item in ("match", "unknown", "review", "unmet") if item in outcomes)
            relevant = [child for child in children if child.outcome == outcome]
        else:
            outcome = next(item for item in ("unmet", "unknown", "review", "match") if item in outcomes)
            relevant = [child for child in children if child.outcome in {"match", outcome}]
        return Evaluation(
            outcome=outcome,
            matched=tuple(item for child in relevant for item in child.matched),
            unmet=tuple(item for child in relevant for item in child.unmet),
            missing=tuple(field for child in relevant for field in child.missing),
            review=tuple(item for child in relevant for item in child.review),
        )

    if isinstance(rule, ReviewRule):
        result = evaluate(rule.condition, applicant)
        if result.outcome == "match":
            return Evaluation("review", review=(Evidence(text=rule.text, source_ids=rule.source_ids),))
        # A failed exception is not an unmet scheme requirement.
        return Evaluation(result.outcome, missing=result.missing, review=result.review)

    if isinstance(rule, NumericCriterion):
        field = rule.field
        value = getattr(applicant, field)
        if value is None:
            return Evaluation("unknown", missing=(field,))
        matched = COMPARISONS[rule.operator](value, rule.value)
    elif isinstance(rule, FlagCriterion):
        value = getattr(applicant, rule.field)
        if value is None:
            return Evaluation("unknown", missing=(rule.field,))
        matched = value == rule.value
    else:
        if applicant.beneficiary_category is None:
            return Evaluation("unknown", missing=("beneficiary_category",))
        matched = applicant.beneficiary_category in rule.categories
    evidence = Evidence(text=rule.text, source_ids=rule.source_ids)
    if matched:
        return Evaluation("match", matched=(evidence,))
    return Evaluation("unmet", unmet=(evidence,))


def assess(knowledge: KnowledgeBase, scheme: Scheme, applicant: Applicant) -> Assessment:
    scope = Evidence(text="Maharashtra application scope", source_ids=scheme.geographical_scope.source_ids)
    if applicant.state is not None and applicant.state.casefold() not in MAHARASHTRA_NAMES:
        return Assessment(
            scheme_id=scheme.id,
            status=AssessmentStatus.OUTSIDE_SUPPORTED_SCOPE,
            reasons=("This service screens applications in Maharashtra.",),
            sources=knowledge.references(scope.source_ids),
            related_schemes=(),
            disclaimer=DISCLAIMER,
        )

    result = evaluate(scheme.eligibility_rule, applicant)
    missing = result.missing
    matched = result.matched
    reasons = tuple(note.text for note in result.review)

    if applicant.state is not None:
        matched = (scope, *matched)
    elif result.outcome != "unmet":
        missing = ("state", *missing)

    if result.outcome == "unmet":
        status = AssessmentStatus.CRITERIA_NOT_MET
        reasons = ("The supplied information does not meet a verified screening route.",)
    elif missing:
        status = AssessmentStatus.INSUFFICIENT_INFORMATION
        reasons = ("More information is needed to assess this scheme.", *reasons)
    elif result.outcome == "review":
        status = AssessmentStatus.REQUIRES_MANUAL_VERIFICATION
    else:
        status = AssessmentStatus.POTENTIALLY_ELIGIBLE
        reasons = ("The supplied information matches a preliminary screening route.",)

    missing = tuple(dict.fromkeys(missing))
    source_ids = (
        source_id
        for item in (
            scope, *scheme.eligibility_criteria, *result.matched, *result.unmet,
            *result.review, *scheme.related_schemes,
        )
        for source_id in item.source_ids
    )
    return Assessment(
        scheme_id=scheme.id,
        status=status,
        matched_criteria=matched,
        unmet_criteria=result.unmet,
        missing_information=missing,
        reasons=reasons,
        suggested_next_question=QUESTIONS[missing[0]] if missing else None,
        sources=knowledge.references(source_ids),
        related_schemes=scheme.related_schemes,
        disclaimer=DISCLAIMER,
    )
