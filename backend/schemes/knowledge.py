from collections.abc import Iterable, Iterator
from pathlib import Path

from pydantic import Field, model_validator

from .models import Evidence, ReviewRule, Rule, RuleGroup, Schema, Scheme, Source

DATA_PATH = Path(__file__).resolve().parent / "data" / "schemes.json"


def rule_evidence(rule: Rule) -> Iterator[Evidence]:
    if isinstance(rule, RuleGroup):
        for child in rule.rules:
            yield from rule_evidence(child)
    elif isinstance(rule, ReviewRule):
        yield rule
        yield from rule_evidence(rule.condition)
    else:
        yield rule


def scheme_source_ids(scheme: Scheme) -> Iterator[str]:
    for item in (
        scheme.description, scheme.geographical_scope, *scheme.target_beneficiaries,
        *scheme.eligibility_criteria, *rule_evidence(scheme.eligibility_rule),
        *scheme.benefits, *scheme.required_documents, *scheme.application_steps,
        *scheme.portals, *scheme.limitations, *scheme.related_schemes,
    ):
        yield from item.source_ids


class KnowledgeBase(Schema):
    sources: tuple[Source, ...] = Field(min_length=1)
    schemes: tuple[Scheme, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_references(self) -> "KnowledgeBase":
        source_ids = {source.id for source in self.sources}
        scheme_ids = {scheme.id for scheme in self.schemes}
        if len(source_ids) != len(self.sources) or len(scheme_ids) != len(self.schemes):
            raise ValueError("Scheme and source IDs must be unique")

        for scheme in self.schemes:
            unknown_sources = set(scheme_source_ids(scheme)) - source_ids
            if unknown_sources:
                raise ValueError(f"{scheme.id} has unknown sources {sorted(unknown_sources)}")
            for related in scheme.related_schemes:
                if related.scheme_id not in scheme_ids - {scheme.id}:
                    raise ValueError(f"{scheme.id} has invalid related scheme {related.scheme_id}")
        return self

    def get_scheme(self, scheme_id: str) -> Scheme | None:
        return next((scheme for scheme in self.schemes if scheme.id == scheme_id), None)

    def references(self, source_ids: Iterable[str]) -> tuple[Source, ...]:
        requested = set(source_ids)
        return tuple(source for source in self.sources if source.id in requested)


def load_knowledge_base(path: Path = DATA_PATH) -> KnowledgeBase:
    return KnowledgeBase.model_validate_json(path.read_text(encoding="utf-8"))
