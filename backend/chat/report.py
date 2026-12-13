from datetime import datetime, timezone

from schemes.checklists import generate_checklist
from schemes.eligibility import assess
from schemes.knowledge import KnowledgeBase
from schemes.models import Assessment, Checklist, ChecklistRequest, Source

from .models import ApplicantProgress, Context, Contract, Language, SelectedScheme


class CitizenReport(Contract):
    language: Language
    generated_at: datetime
    verified_on: str
    applicant_progress: ApplicantProgress
    age: int | None
    maharashtra_residency_years: int | None
    is_bpl: bool | None
    has_other_monthly_government_benefit: bool | None
    assessment: Assessment
    checklist: Checklist
    sources: tuple[Source, ...]


def build_report(knowledge: KnowledgeBase, context: Context, language: Language) -> CitizenReport | None:
    if not context['scheme_id'] or context['pending'] in {'scheme', 'applicant'}:
        return None
    scheme = knowledge.get_scheme(context['scheme_id'])
    if scheme is None:
        return None
    applicant = context['applicant']
    assessment = assess(knowledge, scheme, applicant, explain=True)
    checklist = generate_checklist(knowledge, scheme, ChecklistRequest(
        scheme_id=scheme.id, district=context['district'], is_bpl=applicant.is_bpl,
        beneficiary_category=applicant.beneficiary_category,
    ))
    confirmed = tuple(applicant.model_dump(exclude_none=True))
    source_ids = {source.id for source in (*assessment.sources, *checklist.sources)}
    return CitizenReport(
        language=language, generated_at=datetime.now(timezone.utc), verified_on=str(scheme.verified_on),
        applicant_progress=ApplicantProgress(
            scheme=SelectedScheme(id=scheme.id, name=getattr(scheme.localization.names, language)),
            confirmed_fields=confirmed,
            missing_fields=tuple(field for field in assessment.missing_information if field not in confirmed),
        ),
        age=applicant.age, maharashtra_residency_years=applicant.maharashtra_residency_years,
        is_bpl=applicant.is_bpl, has_other_monthly_government_benefit=applicant.has_other_monthly_government_benefit,
        assessment=assessment, checklist=checklist, sources=knowledge.references(source_ids),
    )
