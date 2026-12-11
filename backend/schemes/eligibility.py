import operator
from dataclasses import dataclass
from typing import Literal

from .explanations import criterion, inactive, review_field
from .knowledge import KnowledgeBase
from .models import (
    Applicant, Assessment, AssessmentStatus, CriterionResult, Evidence, FlagCriterion,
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
    criteria: tuple[CriterionResult, ...] = ()


def evaluate(rule: Rule, applicant: Applicant, path: str = "", route: str | None = None) -> Evaluation:
    if isinstance(rule, RuleGroup):
        # The catalog path is independent of the answers, ranking and presentation language.
        children = []
        for index, child in enumerate(rule.rules):
            child_path = f"{path}.{index}" if path else ""
            children.append(evaluate(child, applicant, child_path, child_path if rule.kind == "any" else route))
        outcomes = {child.outcome for child in children}
        if rule.kind == "any":
            outcome = next(item for item in ("match", "unknown", "review", "unmet") if item in outcomes)
            included = {outcome}
        else:
            outcome = next(item for item in ("unmet", "unknown", "review", "match") if item in outcomes)
            included = {"match", outcome}
        relevant = [child for child in children if child.outcome in included]
        # Explain the same branches the evaluator chose. A losing OR branch is
        # not a failed prerequisite. Do not ask for facts in a blocked AND branch.
        criteria = tuple(
            item if child.outcome in included else inactive(item)
            for child in children for item in child.criteria
        )
        if path and rule.kind == "any" and outcome == "unmet":
            # All alternatives failed. Explain the applicable category's actual
            # blocker, not the age or percentage tests for unrelated categories.
            scoped = [child for child in children if any(
                item.field == "beneficiary_category" and item.status == "not_satisfied" for item in child.criteria
            )]
            applicable = any(child not in scoped and child.unmet for child in children)
            criteria = tuple(
                inactive(item) if child in scoped and (applicable or item.field != "beneficiary_category") else item
                for child in children for item in child.criteria
            )
        return Evaluation(
            outcome=outcome,
            matched=tuple(item for child in relevant for item in child.matched),
            unmet=tuple(item for child in relevant for item in child.unmet),
            missing=tuple(field for child in relevant for field in child.missing),
            review=tuple(item for child in relevant for item in child.review),
            criteria=criteria,
        )

    if isinstance(rule, ReviewRule):
        result = evaluate(rule.condition, applicant, f"{path}.if" if path else "", route)
        if result.outcome == "match":
            notes = (criterion(path, route, rule, review_field(rule), "manual_verification_required"),) if path else ()
            return Evaluation("review", review=(Evidence(text=rule.text, source_ids=rule.source_ids),), criteria=notes)
        # A failed exception is not an unmet scheme requirement.
        details = tuple(item if item.status == "information_required" else inactive(item) for item in result.criteria)
        return Evaluation(result.outcome, missing=result.missing, review=result.review, criteria=details)

    field = rule.field if isinstance(rule, (NumericCriterion, FlagCriterion)) else "beneficiary_category"
    value = getattr(applicant, field)
    if value is None:
        details = (criterion(path, route, rule, field, "information_required"),) if path else ()
        return Evaluation("unknown", missing=(field,), criteria=details)
    if isinstance(rule, NumericCriterion):
        matched = COMPARISONS[rule.operator](value, rule.value)
    elif isinstance(rule, FlagCriterion):
        matched = value == rule.value
    else:
        matched = value in rule.categories
    evidence = Evidence(text=rule.text, source_ids=rule.source_ids)
    details = (criterion(path, route, rule, field, "satisfied" if matched else "not_satisfied"),) if path else ()
    if matched:
        return Evaluation("match", matched=(evidence,), criteria=details)
    return Evaluation("unmet", unmet=(evidence,), criteria=details)


def assess(knowledge: KnowledgeBase, scheme: Scheme, applicant: Applicant, *, explain: bool = False) -> Assessment:
    scope = Evidence(text="Maharashtra application scope", source_ids=scheme.geographical_scope.source_ids)
    if applicant.state is not None and applicant.state.casefold() not in MAHARASHTRA_NAMES:
        return Assessment(
            scheme_id=scheme.id,
            status=AssessmentStatus.OUTSIDE_SUPPORTED_SCOPE,
            criteria=(criterion(f"{scheme.id}.state", None, scope, "state", "not_satisfied"),) if explain else (),
            reasons=("This service screens applications in Maharashtra.",),
            sources=knowledge.references(scope.source_ids),
            related_schemes=(),
            disclaimer=DISCLAIMER,
        )

    result = evaluate(scheme.eligibility_rule, applicant, scheme.id if explain else "")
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
    criteria = ()
    if explain:
        scope_status = "satisfied" if applicant.state is not None else (
            "information_required" if "state" in missing else "not_applicable")
        criteria = (criterion(f"{scheme.id}.state", None, scope, "state", scope_status), *result.criteria)
    source_ids = (
        source_id
        for item in (
            scope, *scheme.eligibility_criteria, *result.matched, *result.unmet,
            *result.review, *scheme.related_schemes, *criteria,
        )
        for source_id in item.source_ids
    )
    return Assessment(
        scheme_id=scheme.id,
        status=status,
        criteria=criteria,
        matched_criteria=matched,
        unmet_criteria=result.unmet,
        missing_information=missing,
        reasons=reasons,
        suggested_next_question=QUESTIONS[missing[0]] if missing else None,
        sources=knowledge.references(source_ids),
        related_schemes=scheme.related_schemes,
        disclaimer=DISCLAIMER,
    )
