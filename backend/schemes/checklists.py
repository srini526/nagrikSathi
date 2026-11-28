from .knowledge import KnowledgeBase
from .models import Checklist, ChecklistRequest, Document, Scheme

DISTRICTS = {
    "wardha": "wardha", "वर्धा": "wardha",
    "ahilyanagar": "ahilyanagar", "ahmednagar": "ahilyanagar",
    "अहिल्यानगर": "ahilyanagar", "अहमदनगर": "ahilyanagar",
}


def generate_checklist(knowledge: KnowledgeBase, scheme: Scheme, request: ChecklistRequest) -> Checklist:
    district = DISTRICTS.get(request.district.casefold()) if request.district else None

    def applies(document: Document) -> bool:
        if document.district and document.district != district:
            return False
        if document.categories and request.beneficiary_category not in document.categories:
            return False
        return not (
            (document.route == "bpl" and request.is_bpl is False)
            or (document.route == "income" and request.is_bpl is True)
        )

    required = tuple(document for document in scheme.required_documents if applies(document))
    suggested = tuple(document for document in scheme.suggested_documents if applies(document))
    source_ids = (
        source_id
        for item in (*required, *scheme.application_steps, *scheme.portals, *scheme.limitations)
        for source_id in item.source_ids
    )
    return Checklist(
        scheme_id=scheme.id,
        required_documents=required,
        suggested_documents=suggested,
        application_steps=scheme.application_steps,
        portals=scheme.portals,
        limitations=scheme.limitations,
        sources=knowledge.references(source_ids),
        disclaimer=(
            "Confirm the current document list with the receiving office. "
            "Keep ID numbers, bank details, OTPs and document copies out of NagrikSaathi."
        ),
    )
