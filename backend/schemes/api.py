from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from .checklists import generate_checklist
from .eligibility import assess
from .knowledge import KnowledgeBase, scheme_source_ids
from .models import (
    Assessment, Checklist, ChecklistRequest, EligibilityRequest, Identifier,
    Scheme, SchemeDetails, SchemeListing,
)

router = APIRouter(prefix="/api")


def get_knowledge(request: Request) -> KnowledgeBase:
    return request.app.state.knowledge_base


Knowledge = Annotated[KnowledgeBase, Depends(get_knowledge)]


def get_scheme_or_404(knowledge: KnowledgeBase, scheme_id: str) -> Scheme:
    scheme = knowledge.get_scheme(scheme_id)
    if scheme is None:
        raise HTTPException(status_code=404, detail="Scheme not found")
    return scheme


@router.get("/schemes")
async def list_schemes(knowledge: Knowledge) -> tuple[SchemeListing, ...]:
    return tuple(
        SchemeListing(
            id=scheme.id,
            localization=scheme.localization,
            description=scheme.description,
            state=scheme.state,
            geographical_scope=scheme.geographical_scope,
            sources=knowledge.references(
                (*scheme.description.source_ids, *scheme.geographical_scope.source_ids)
            ),
        )
        for scheme in knowledge.schemes
    )


@router.get("/schemes/{scheme_id}")
async def scheme_details(scheme_id: Identifier, knowledge: Knowledge) -> SchemeDetails:
    scheme = get_scheme_or_404(knowledge, scheme_id)
    return SchemeDetails(
        **scheme.model_dump(),
        sources=knowledge.references(scheme_source_ids(scheme)),
    )


@router.post("/eligibility/check")
async def check_eligibility(body: EligibilityRequest, knowledge: Knowledge, request: Request) -> Assessment:
    scheme = get_scheme_or_404(knowledge, body.scheme_id)
    return assess(knowledge, scheme, body.applicant, explain=request.app.state.settings.finale_explanations)


@router.post("/checklist/generate")
async def checklist(body: ChecklistRequest, knowledge: Knowledge) -> Checklist:
    scheme = get_scheme_or_404(knowledge, body.scheme_id)
    return generate_checklist(knowledge, scheme, body)
