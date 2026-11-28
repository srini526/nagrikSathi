import json

import pytest
from pydantic import ValidationError

from schemes.checklists import generate_checklist
from schemes.eligibility import assess
from schemes.knowledge import DATA_PATH, load_knowledge_base, scheme_source_ids
from schemes.models import Applicant, ChecklistRequest


@pytest.fixture(scope="module")
def knowledge():
    return load_knowledge_base()


def test_knowledge_base_has_three_cited_schemes(knowledge):
    expected = {"shravan_bal", "ignoaps", "sanjay_gandhi"}
    assert {scheme.id for scheme in knowledge.schemes} == expected
    for scheme in knowledge.schemes:
        assert all((scheme.localization.names.en, scheme.localization.names.hi, scheme.localization.names.mr))
        references = set(scheme_source_ids(scheme))
        assert references == {source.id for source in knowledge.references(references)}
        assert scheme.application_steps


def test_bad_source_reference_fails_validation(tmp_path):
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    data["schemes"][0]["eligibility_rule"]["rules"][0]["source_ids"] = ["missing_source"]
    invalid = tmp_path / "schemes.json"
    invalid.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValidationError, match="unknown sources"):
        load_knowledge_base(invalid)


MAHARASHTRA = {"state": "महाराष्ट्र", "has_other_monthly_government_benefit": False}
LONG_TERM_RESIDENT = {**MAHARASHTRA, "maharashtra_residency_years": 15}


@pytest.mark.parametrize(
    ("scheme_id", "facts", "expected"),
    [
        ("shravan_bal", {**LONG_TERM_RESIDENT, "age": 64, "is_bpl": True}, "criteria_not_met"),
        ("shravan_bal", {**LONG_TERM_RESIDENT, "age": 65, "is_bpl": True}, "potentially_eligible"),
        ("shravan_bal", {**LONG_TERM_RESIDENT, "age": 65, "annual_income_inr": 20999.99}, "potentially_eligible"),
        (
            "shravan_bal",
            {**LONG_TERM_RESIDENT, "age": 65, "is_bpl": False, "annual_income_inr": 21000, "beneficiary_category": "other"},
            "requires_manual_verification",
        ),
        (
            "shravan_bal",
            {**LONG_TERM_RESIDENT, "age": 65, "is_bpl": False, "annual_income_inr": 50000, "beneficiary_category": "disability"},
            "potentially_eligible",
        ),
        (
            "shravan_bal",
            {**LONG_TERM_RESIDENT, "age": 65, "is_bpl": False, "annual_income_inr": 50000.01, "beneficiary_category": "disability"},
            "criteria_not_met",
        ),
        ("shravan_bal", {**LONG_TERM_RESIDENT, "age": 70, "is_bpl": True, "annual_income_inr": 90000}, "potentially_eligible"),
        ("shravan_bal", {**LONG_TERM_RESIDENT, "age": 70, "annual_income_inr": 90000}, "insufficient_information"),
        (
            "shravan_bal",
            {**LONG_TERM_RESIDENT, "age": 70, "is_bpl": True, "maharashtra_residency_years": 14, "beneficiary_category": "other"},
            "criteria_not_met",
        ),
        ("ignoaps", {**MAHARASHTRA, "age": 59, "is_bpl": True}, "criteria_not_met"),
        ("ignoaps", {**MAHARASHTRA, "age": 60, "is_bpl": True}, "requires_manual_verification"),
        ("ignoaps", {**MAHARASHTRA, "age": 64, "is_bpl": True}, "requires_manual_verification"),
        ("ignoaps", {**MAHARASHTRA, "age": 65, "is_bpl": True}, "potentially_eligible"),
        ("ignoaps", {**MAHARASHTRA, "age": 80, "is_bpl": True}, "potentially_eligible"),
        ("ignoaps", {**MAHARASHTRA, "age": 70, "is_bpl": False, "annual_income_inr": 0}, "criteria_not_met"),
        ("ignoaps", {"state": "Goa"}, "outside_supported_scope"),
        (
            "ignoaps",
            {**MAHARASHTRA, "age": 70, "is_bpl": True, "has_other_monthly_government_benefit": True},
            "requires_manual_verification",
        ),
    ],
)
def test_old_age_routes(knowledge, scheme_id, facts, expected):
    result = assess(knowledge, knowledge.get_scheme(scheme_id), Applicant(**facts))
    assert result.status == expected
    assert result.reasons and result.disclaimer and result.sources


@pytest.mark.parametrize(
    ("age", "category", "income", "disability_percent", "expected"),
    [
        (17, "destitute_adult", 20000, None, "criteria_not_met"),
        (18, "destitute_adult", 21000, None, "potentially_eligible"),
        (64, "destitute_adult", 21000.01, None, "criteria_not_met"),
        (65, "destitute_adult", 20000, None, "criteria_not_met"),
        (34, "unmarried_woman", 20000, None, "criteria_not_met"),
        (35, "unmarried_woman", 20000, None, "potentially_eligible"),
        (17, "orphaned_child", 20000, None, "potentially_eligible"),
        (18, "orphaned_child", 20000, None, "criteria_not_met"),
        (40, "other", 20000, None, "criteria_not_met"),
        (40, None, 20000, None, "insufficient_information"),
        (40, "disability", 50000, None, "insufficient_information"),
        (40, "disability", 50000, 39, "criteria_not_met"),
        (40, "disability", 50000, 40, "potentially_eligible"),
        (40, "disability", 50000.01, 40, "criteria_not_met"),
    ],
)
def test_sanjay_category_routes(knowledge, age, category, income, disability_percent, expected):
    applicant = Applicant(
        **LONG_TERM_RESIDENT, is_bpl=False, age=age, beneficiary_category=category,
        annual_income_inr=income, disability_percent=disability_percent,
    )
    result = assess(knowledge, knowledge.get_scheme("sanjay_gandhi"), applicant)
    assert result.status == expected


@pytest.mark.parametrize(
    "facts",
    [
        {"age": 40, "beneficiary_category": "destitute_widow", "maharashtra_residency_years": 14},
        {"age": 6, "beneficiary_category": "orphaned_child", "maharashtra_residency_years": 6},
    ],
)
def test_residency_exceptions_are_referred_to_office(knowledge, facts):
    applicant = Applicant(**MAHARASHTRA, is_bpl=True, **facts)
    result = assess(knowledge, knowledge.get_scheme("sanjay_gandhi"), applicant)
    assert result.status == "requires_manual_verification"
    assert not result.missing_information


def test_clarification_only_asks_about_applicable_unknowns(knowledge):
    scheme = knowledge.get_scheme("ignoaps")
    result = assess(knowledge, scheme, Applicant(state="MH", age=67, has_other_monthly_government_benefit=False))
    assert result.missing_information == ("is_bpl",)
    assert "BPL" in result.suggested_next_question
    assert not result.unmet_criteria

    scheme = knowledge.get_scheme("shravan_bal")
    result = assess(knowledge, scheme, Applicant(**LONG_TERM_RESIDENT, age=65, annual_income_inr=0))
    assert result.status == "potentially_eligible"
    assert not result.missing_information
    assert not result.unmet_criteria

    result = assess(knowledge, scheme, Applicant(state="MH", age=64))
    assert result.status == "criteria_not_met"
    assert not result.missing_information


def test_checklist_uses_route_category_and_district(knowledge):
    scheme = knowledge.get_scheme("sanjay_gandhi")
    request = ChecklistRequest(scheme_id=scheme.id, district="वर्धा", is_bpl=False, beneficiary_category="destitute_widow")
    result = generate_checklist(knowledge, scheme, request)
    names = {doc.name for doc in result.required_documents}
    assert {"Household income certificate", "Spouse’s death-register extract", "Self-declaration and ration card"} <= names
    assert {"Certified BPL-list extract", "Unique Disability ID (UDID) card"}.isdisjoint(names)
    assert result.suggested_documents and result.application_steps
    assert all(set(doc.source_ids) <= {source.id for source in result.sources} for doc in result.required_documents)


def test_disability_amount_supersedes_older_figure_and_components_are_labelled(knowledge):
    for scheme in knowledge.schemes:
        revised = next(benefit for benefit in scheme.benefits if benefit.monthly_inr == 2500)
        assert revised.effective_from.isoformat() == "2025-10-01"
        assert "gr_2025_disability" in revised.source_ids
    scheme = knowledge.get_scheme("ignoaps")
    assert {benefit.monthly_inr for benefit in scheme.benefits if benefit.component == "combined_total"} == {1500}
    assert any("single total" in related.text for related in scheme.related_schemes)
