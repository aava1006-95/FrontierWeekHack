
from api.schemas.research import EvidencePack

from api.schemas.reflection import (
    PredictionReflection,
    ReflectionChoice,
)


def build_research_gap_context(evidence):

    evidence = EvidencePack.model_validate(
        evidence
    )

    gaps = []

    seen = set()

    for item in evidence.missing_context:

        content = " ".join(
            item.strip().split()
        )

        if not content:

            continue

        key = content.casefold()

        if key in seen:

            continue

        seen.add(key)

        gaps.append(content)

    if evidence.status == "blocked":

        coverage = "blocked"

    elif not evidence.cards:

        coverage = "no_evidence"

    elif (
        evidence.status == "insufficient"
        or gaps
    ):

        coverage = "open_questions_remain"

    else:

        coverage = "no_reported_gaps"

    return {
        "research_status": evidence.status,

        "research_coverage": coverage,

        "available_discoveries": len(
            evidence.cards
        ),

        "research_gaps": gaps,

        "research_gap_count": len(gaps),

        "prediction_resolution": (
            "not_assessed"
        ),

        "interpretation": (
            "Research coverage describes available "
            "information. It does not establish "
            "whether the original prediction is "
            "true or false."
        ),
    }


def build_prediction_reflection(
    *,
    investigation_id,
    original_prediction,
    reflection_choice: ReflectionChoice,
    selected_evidence_id,
    evidence,
):

    evidence = EvidencePack.model_validate(
        evidence
    )

    allowed_evidence_ids = {
        card.id

        for card in evidence.cards
    }

    if (
        selected_evidence_id is not None
        and selected_evidence_id
        not in allowed_evidence_ids
    ):

        raise ValueError(
            "Selected evidence is not available "
            "in this investigation"
        )

    gap_context = build_research_gap_context(
        evidence
    )

    return PredictionReflection(
        investigation_id=investigation_id,

        original_prediction=(
            original_prediction
        ),

        reflection_choice=reflection_choice,

        selected_evidence_id=(
            selected_evidence_id
        ),

        research_status=evidence.status,

        research_gap_count=(
            gap_context["research_gap_count"]
        ),
    )
