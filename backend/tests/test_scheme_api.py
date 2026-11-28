import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from main import app


def request_api(method, path, **kwargs):
    async def request():
        async with app.router.lifespan_context(app):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://testserver"
            ) as client:
                return await client.request(method, path, **kwargs)

    return asyncio.run(request())


def test_list_and_detail_resolve_official_sources():
    response = request_api("GET", "/api/schemes")
    assert response.status_code == 200
    assert {scheme["id"] for scheme in response.json()} == {"shravan_bal", "ignoaps", "sanjay_gandhi"}
    assert all(scheme["sources"] for scheme in response.json())
    response = request_api("GET", "/api/schemes/ignoaps")
    assert response.status_code == 200
    detail = response.json()
    assert detail["eligibility_rule"]["kind"] == "all"
    assert any(item["status"] == "conflicting" for item in detail["limitations"])
    assert any(item["status"] == "unverified" for item in detail["limitations"])
    portals = {portal["url"]: portal["live_access_verified"] for portal in detail["portals"]}
    assert portals == {"https://nsap.nic.in/": False, "https://sas.mahait.org/": True}
    assert all(source["url"].startswith("https://") for source in detail["sources"])


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/api/schemes/unknown", {}),
        ("POST", "/api/eligibility/check", {"json": {"scheme_id": "unknown"}}),
        ("POST", "/api/checklist/generate", {"json": {"scheme_id": "unknown"}}),
    ],
)
def test_unknown_scheme_is_404(method, path, body):
    response = request_api(method, path, **body)
    assert response.status_code == 404
    assert response.json() == {"detail": "Scheme not found"}


@pytest.mark.parametrize(
    "applicant",
    [
        {"age": -1}, {"age": True}, {"age": "65"}, {"age": 131},
        {"annual_income_inr": -5}, {"annual_income_inr": "21000"}, {"annual_income_inr": True},
        {"is_bpl": "yes"}, {"beneficiary_category": "made_up"}, {"disability_percent": 101},
        {"maharashtra_residency_years": 35, "age": 34}, {"state": " "},
    ],
)
def test_invalid_applicant_is_422(applicant):
    response = request_api(
        "POST", "/api/eligibility/check", json={"scheme_id": "ignoaps", "applicant": applicant}
    )
    assert response.status_code == 422
    assert response.json()["detail"]
    assert all("input" not in issue for issue in response.json()["detail"])


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/eligibility/check", {"applicant": {"aadhaar": "999999999999"}}),
        ("/api/checklist/generate", {"otp": "111111", "111111222222": True}),
    ],
)
def test_private_fields_are_rejected_without_echo(path, body):
    response = request_api("POST", path, json={"scheme_id": "ignoaps", **body})
    assert response.status_code == 422
    assert not any(marker in response.text for marker in ("999999999999", "111111", "aadhaar", "otp"))


def test_eligibility_response_contains_evidence_for_age_conflict():
    response = request_api(
        "POST", "/api/eligibility/check",
        json={"scheme_id": "ignoaps", "applicant": {"state": "Maharashtra", "age": 62, "is_bpl": True}},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "requires_manual_verification"
    assert not result["missing_information"]
    assert result["suggested_next_question"] is None
    assert {"nsap_guidelines", "ignoaps_page"} <= {source["id"] for source in result["sources"]}
    assert "60" in result["reasons"][0] and "65" in result["reasons"][0]


def test_eligibility_endpoint_accepts_missing_information():
    response = request_api("POST", "/api/eligibility/check", json={"scheme_id": "ignoaps"})
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_information"
    assert response.json()["missing_information"][0] == "state"


def test_checklist_endpoint_personalizes_required_documents_and_keeps_suggestions_separate():
    response = request_api(
        "POST", "/api/checklist/generate",
        json={"scheme_id": "shravan_bal", "is_bpl": True, "beneficiary_category": "disability"},
    )
    assert response.status_code == 200
    result = response.json()
    required = {document["name"] for document in result["required_documents"]}
    assert {"Unique Disability ID (UDID) card", "Certified BPL-list extract"} <= required
    assert "Household income certificate" not in required
    assert result["suggested_documents"] and result["application_steps"]
    assert {source["id"] for source in result["sources"]} >= {"gr_2026_udid", "gr_2021"}


def test_health_still_works_with_startup_validation():
    response = request_api("GET", "/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
