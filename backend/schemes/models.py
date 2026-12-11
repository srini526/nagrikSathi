from datetime import date
from enum import StrEnum
from typing import Annotated, Literal
from unicodedata import category

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    model_validator,
)

Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
Text = Annotated[str, Field(min_length=1)]
SourceIds = Annotated[tuple[Identifier, ...], Field(min_length=1)]
Years = Annotated[int, Field(strict=True, ge=0, le=130)]
Income = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
NumericField = Literal["age", "annual_income_inr", "maharashtra_residency_years", "disability_percent"]
FlagField = Literal["is_bpl", "has_other_monthly_government_benefit"]
InputField = Literal[
    "state", "age", "annual_income_inr", "is_bpl", "beneficiary_category",
    "maharashtra_residency_years", "disability_percent", "has_other_monthly_government_benefit",
]


def validate_place(value: str) -> str:
    if not any(char.isalpha() for char in value) or any(
        char not in " -&" and category(char)[0] not in "LM" for char in value
    ):
        raise ValueError("Use a place name or state code")
    return value


Place = Annotated[
    str, Field(strict=True, min_length=1, max_length=60), AfterValidator(validate_place)
]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)


class BeneficiaryCategory(StrEnum):
    DESTITUTE_ADULT = "destitute_adult"
    ORPHANED_CHILD = "orphaned_child"
    DISABILITY = "disability"
    SEVERE_ILLNESS = "severe_illness"
    DESTITUTE_WIDOW = "destitute_widow"
    DIVORCE_IN_PROGRESS = "divorce_in_progress"
    DIVORCED_WITHOUT_ALIMONY = "divorced_without_alimony"
    DIVORCED_WITH_LOW_ALIMONY = "divorced_with_low_alimony"
    ABANDONED_WOMAN = "abandoned_woman"
    WOMAN_SURVIVOR_OF_ABUSE = "woman_survivor_of_abuse"
    WOMAN_RESCUED_FROM_PROSTITUTION = "woman_rescued_from_prostitution"
    TRANSGENDER = "transgender"
    DEVADASI = "devadasi"
    UNMARRIED_WOMAN = "unmarried_woman"
    WIFE_OF_SERVING_PRISONER = "wife_of_serving_prisoner"
    SICKLE_CELL_DISEASE = "sickle_cell_disease"
    FAMILY_OF_FARMER_WHO_DIED_BY_SUICIDE = "family_of_farmer_who_died_by_suicide"
    OTHER = "other"


class Source(Schema):
    id: Identifier
    title: Text
    url: HttpUrl
    section: Text


class Evidence(Schema):
    text: Text
    source_ids: SourceIds


class NumericCriterion(Evidence):
    kind: Literal["number"]
    field: NumericField
    operator: Literal["gte", "gt", "lt", "lte", "eq"]
    value: Income


class FlagCriterion(Evidence):
    kind: Literal["flag"]
    field: FlagField
    value: bool


class CategoryCriterion(Evidence):
    kind: Literal["category"]
    categories: Annotated[tuple[BeneficiaryCategory, ...], Field(min_length=1)]


class RuleGroup(Schema):
    kind: Literal["all", "any"]
    rules: Annotated[tuple["Rule", ...], Field(min_length=2)]


class ReviewRule(Evidence):
    kind: Literal["review"]
    condition: "Rule"


Rule = Annotated[
    NumericCriterion | FlagCriterion | CategoryCriterion | RuleGroup | ReviewRule,
    Field(discriminator="kind"),
]
RuleGroup.model_rebuild()
ReviewRule.model_rebuild()


class Name(Schema):
    en: Text
    hi: Text
    mr: Text


class Localization(Schema):
    names: Name
    generated_languages: tuple[Literal["hi", "mr"], ...]
    alternative_names: tuple[Text, ...]
    search_keywords: tuple[Text, ...]


class Benefit(Evidence):
    monthly_inr: Annotated[int, Field(strict=True, gt=0)]
    component: Literal["state_scheme", "central_share", "state_top_up", "combined_total", "total"]
    effective_from: date | None = None


class Document(Schema):
    name: Text
    guidance: Text
    district: Literal["wardha", "ahilyanagar"] | None = None
    categories: tuple[BeneficiaryCategory, ...] = ()
    route: Literal["bpl", "income"] | None = None


class RequiredDocument(Document):
    source_ids: SourceIds


class Portal(Evidence):
    url: HttpUrl
    live_access_verified: bool


class Limitation(Schema):
    status: Literal["conflicting", "unverified", "scope_note"]
    text: Text
    source_ids: tuple[Identifier, ...] = ()


class RelatedScheme(Evidence):
    scheme_id: Identifier


class SchemeSummary(Schema):
    id: Identifier
    localization: Localization
    description: Evidence
    state: Literal["Maharashtra"]
    geographical_scope: Evidence


class Scheme(SchemeSummary):
    target_beneficiaries: tuple[Evidence, ...]
    eligibility_criteria: tuple[Evidence, ...]
    eligibility_rule: Rule
    benefits: tuple[Benefit, ...]
    required_documents: tuple[RequiredDocument, ...]
    suggested_documents: tuple[Document, ...]
    application_steps: tuple[Evidence, ...]
    portals: tuple[Portal, ...]
    verified_on: date
    limitations: tuple[Limitation, ...]
    related_schemes: tuple[RelatedScheme, ...]


class SchemeListing(SchemeSummary):
    sources: tuple[Source, ...]


class SchemeDetails(Scheme):
    sources: tuple[Source, ...]


class Applicant(Schema):
    state: Place | None = None
    age: Years | None = None
    annual_income_inr: Income | None = None
    is_bpl: Annotated[bool, Field(strict=True)] | None = None
    beneficiary_category: BeneficiaryCategory | None = None
    maharashtra_residency_years: Years | None = None
    disability_percent: Annotated[int, Field(strict=True, ge=0, le=100)] | None = None
    has_other_monthly_government_benefit: Annotated[bool, Field(strict=True)] | None = None

    @model_validator(mode="after")
    def residency_cannot_exceed_age(self) -> "Applicant":
        if (
            self.age is not None
            and self.maharashtra_residency_years is not None
            and self.maharashtra_residency_years > self.age
        ):
            raise ValueError("Maharashtra residency years cannot exceed age")
        return self


class EligibilityRequest(Schema):
    scheme_id: Identifier
    applicant: Applicant = Field(default_factory=Applicant)


class AssessmentStatus(StrEnum):
    POTENTIALLY_ELIGIBLE = "potentially_eligible"
    CRITERIA_NOT_MET = "criteria_not_met"
    INSUFFICIENT_INFORMATION = "insufficient_information"
    REQUIRES_MANUAL_VERIFICATION = "requires_manual_verification"
    OUTSIDE_SUPPORTED_SCOPE = "outside_supported_scope"


class CriterionResult(Evidence):
    id: Text
    field: InputField
    status: Literal["satisfied", "not_satisfied", "information_required", "manual_verification_required", "not_applicable"]
    route: str | None = None
    explanation: dict[Literal["en", "mr", "hi"], Text]


class Assessment(Schema):
    criteria: tuple[CriterionResult, ...] = ()
    scheme_id: Identifier
    status: AssessmentStatus
    matched_criteria: tuple[Evidence, ...] = ()
    unmet_criteria: tuple[Evidence, ...] = ()
    missing_information: tuple[InputField, ...] = ()
    reasons: tuple[Text, ...]
    suggested_next_question: str | None = None
    sources: tuple[Source, ...]
    related_schemes: tuple[RelatedScheme, ...]
    disclaimer: Text


class ChecklistRequest(Schema):
    scheme_id: Identifier
    district: Place | None = None
    is_bpl: Annotated[bool, Field(strict=True)] | None = None
    beneficiary_category: BeneficiaryCategory | None = None


class Checklist(Schema):
    scheme_id: Identifier
    required_documents: tuple[RequiredDocument, ...]
    suggested_documents: tuple[Document, ...]
    application_steps: tuple[Evidence, ...]
    portals: tuple[Portal, ...]
    limitations: tuple[Limitation, ...]
    sources: tuple[Source, ...]
    disclaimer: Text
