import pytest

from main import app
from schemes.eligibility import assess
from schemes.knowledge import load_knowledge_base
from schemes.models import Applicant
from test_chat_api import client, create, send

BASE = dict(state="MH", age=68, is_bpl=True, maharashtra_residency_years=20,
            has_other_monthly_government_benefit=False)


@pytest.fixture
def explained(client):
    app.state.settings.finale_recommendations = True
    app.state.settings.finale_explanations = True
    return client


@pytest.mark.parametrize("scheme_id,overrides,status,field,detail", [
    ("ignoaps", {}, "potentially_eligible", "age", "satisfied"),
    ("ignoaps", {"is_bpl": False}, "criteria_not_met", "is_bpl", "not_satisfied"),
    ("ignoaps", {"age": 62}, "requires_manual_verification", "age", "manual_verification_required"),
    ("ignoaps", {"age": None}, "insufficient_information", "age", "information_required"),
    ("ignoaps", {"state": "Goa"}, "outside_supported_scope", "state", "not_satisfied"),
    ("shravan_bal", {"is_bpl": False, "annual_income_inr": 20000}, "potentially_eligible", "is_bpl", "not_applicable"),
    ("shravan_bal", {"annual_income_inr": 90000}, "potentially_eligible", "annual_income_inr", "not_applicable"),
    ("shravan_bal", {"is_bpl": False, "annual_income_inr": 21000, "beneficiary_category": "other"},
     "requires_manual_verification", "annual_income_inr", "manual_verification_required"),
    ("shravan_bal", {"has_other_monthly_government_benefit": True},
     "requires_manual_verification", "has_other_monthly_government_benefit", "manual_verification_required"),
    ("sanjay_gandhi", {"age": 42, "beneficiary_category": "disability", "disability_percent": 39},
     "criteria_not_met", "disability_percent", "not_satisfied"),
    ("sanjay_gandhi", {"age": 42, "beneficiary_category": "disability", "disability_percent": 40},
     "potentially_eligible", "disability_percent", "satisfied"),
    ("sanjay_gandhi", {"age": 42, "beneficiary_category": "destitute_widow", "maharashtra_residency_years": 8},
     "requires_manual_verification", "maharashtra_residency_years", "manual_verification_required"),
])
def test_explanations_preserve_rules_and_sources(scheme_id, overrides, status, field, detail):
    catalog = load_knowledge_base()
    scheme = catalog.get_scheme(scheme_id)
    applicant = Applicant(**(BASE | overrides))
    old = assess(catalog, scheme, applicant)
    result = assess(catalog, scheme, applicant, explain=True)
    assert result.status == status
    assert not old.criteria
    assert result.model_dump(exclude={"criteria", "sources"}) == old.model_dump(exclude={"criteria", "sources"})
    assert len({item.id for item in result.criteria}) == len(result.criteria)
    assert any(item.field == field and item.status == detail for item in result.criteria)
    assert {item.field for item in result.criteria if item.status == "information_required"} == set(result.missing_information)
    for item in result.criteria:
        assert item.source_ids and set(item.source_ids) <= {source.id for source in result.sources}
        assert set(item.explanation) == {"en", "hi", "mr"} and item.text
        if item.status == "satisfied":
            assert getattr(applicant, item.field) is not None
        if item.status == "manual_verification_required":
            assert item.text in result.reasons
        if item.status == "not_satisfied":
            assert status in {"criteria_not_met", "outside_supported_scope"}
    if detail == "not_applicable":
        assert not result.unmet_criteria
        assert all(item.route for item in result.criteria if item.field == field)


@pytest.mark.parametrize("lang,why,met,source,conflict", [
    ("en", "Why am I eligible?", "Requirements met", "official sources", "age rules differ"),
    ("mr", "मी या योजनेसाठी पात्र का आहे?", "अटी पूर्ण होतात", "अधिकृत स्रोत", "अटी वेगळ्या"),
    ("hi", "मैं पात्र क्यों हूँ?", "शर्तें पूरी", "आधिकारिक स्रोत", "नियम अलग"),
    ("hi", "Main eligible kyun hoon?", "शर्तें पूरी", "आधिकारिक स्रोत", "नियम अलग"),
])
def test_localized_why_correction_and_checklist(explained, lang, why, met, source, conflict):
    key = create(explained)
    for message in ("IGNOAPS eligibility", "Maharashtra", "yes", "68", "no"):
        result = send(explained, key, message, language=lang)
    before = result.eligibility
    detail = send(explained, key, why, language=lang)
    assert detail.eligibility == before and detail.status == "degraded"
    assert met in detail.speech_text and source in detail.speech_text and "65" in detail.speech_text
    assert "http" not in detail.speech_text
    assert send(explained, key, "documents", language=lang).checklist.required_documents
    correction_text = {'en': 'My age is 62', 'mr': 'माझे वय 62 आहे', 'hi': 'मेरी उम्र 62 है'}
    correction = send(explained, key, correction_text[lang], language=lang)
    assert correction.screening_changed and correction.eligibility.status == "requires_manual_verification"
    assert conflict in correction.speech_text
    assert send(explained, key, "How do I apply?", language=lang).application_steps


def test_candidate_and_direct_contract_and_stable_ids(explained):
    key = create(explained)
    initial = send(explained, key, "Which pension?")
    after = send(explained, key, "68")
    assert len(after.candidate_assessments) == 3
    for item in after.candidate_assessments:
        earlier = next(x for x in initial.candidate_assessments if x.scheme_id == item.scheme_id)
        direct = explained.post("/api/eligibility/check", json={
            "scheme_id": item.scheme_id, "applicant": {"age": 68},
        }).json()
        assert item.model_dump(mode="json") == direct
        assert {rule.id for rule in earlier.criteria if rule.field == "state"} == {
            rule.id for rule in item.criteria if rule.field == "state"}
        assert all(set(rule.source_ids) <= {source.id for source in after.sources} for rule in item.criteria)


def test_unknown_and_unmet_why_are_actionable(explained):
    key = create(explained)
    send(explained, key, "IGNOAPS eligibility")
    missing = send(explained, key, "Why?")
    assert "state" in missing.suggested_next_question and missing.eligibility.status == "insufficient_information"
    send(explained, key, "Maharashtra")
    failed = send(explained, key, "no")
    assert failed.eligibility.status == "criteria_not_met" and "BPL" in failed.speech_text
    assert not failed.needs_clarification


def test_failed_disability_route_explains_percentage_instead_of_other_categories():
    from chat.wording import assessment_summary

    catalog = load_knowledge_base()
    scheme = catalog.get_scheme("sanjay_gandhi")
    applicant = Applicant(**(BASE | dict(age=42, beneficiary_category="disability", disability_percent=39)))
    result = assess(catalog, scheme, applicant, explain=True)
    assert [rule.field for rule in result.criteria if rule.status == "not_satisfied"] == ["disability_percent"]
    spoken = assessment_summary("en", result, scheme.localization.names.en, detailed=True)
    assert "percentage at least 40" in spoken and "at least 35" not in spoken
    assert "disability category" in spoken


def test_non_category_alternatives_still_explain_a_failed_income_route():
    catalog = load_knowledge_base()
    applicant = Applicant(**(BASE | dict(is_bpl=False, annual_income_inr=51000, beneficiary_category="other")))
    result = assess(catalog, catalog.get_scheme("shravan_bal"), applicant, explain=True)
    failed = {rule.field for rule in result.criteria if rule.status == "not_satisfied"}
    assert failed == {"annual_income_inr", "is_bpl"}
    assert not any(rule.field == "annual_income_inr" and "50,000" in rule.text and rule.status == "not_satisfied"
                   for rule in result.criteria)
