
from unittest.mock import patch

import pytest

from api.schemas.research import EvidencePack

from api.schemas.reflection import (
    PredictionReflection,
)

from api.planning.reflection import (
    build_prediction_reflection,
    build_research_gap_context,
)

from api.workflows.prediction_reflection import (
    collect_reflection_choice,
    run_prediction_reflection,
)


def make_evidence(
    status="sufficient",
    gaps=None,
    include_cards=True,
):

    cards = [
        {
            "id": "card1",

            "accessible_claim": (
                "Animals may mistake plastic for food."
            ),

            "source_id": "fixture_source",

            "passage_id": "fixture_passage",

            "supporting_quote": (
                "Some animals mistake plastic for food."
            ),

            "support_type": "fact",
        },
        {
            "id": "card2",

            "accessible_claim": (
                "Plastic ingestion may cause injury."
            ),

            "source_id": "fixture_source",

            "passage_id": "fixture_passage_2",

            "supporting_quote": (
                "Eating plastic may cause internal injury."
            ),

            "support_type": "fact",
        },
    ]

    return EvidencePack(
        question_id="q1",

        status=status,

        cards=cards if include_cards else [],

        sources=[
            {
                "source_id": "fixture_source",

                "title": "Synthetic fixture",

                "publisher": "Test fixture",

                "url": "https://example.invalid",

                "retrieved_at": (
                    "2026-01-01T00:00:00Z"
                ),
            }
        ] if include_cards else [],

        missing_context=gaps or [],
    )


def make_reflection(
    evidence=None,
    choice="thinking_changed",
    evidence_id="card1",
):

    if evidence is None:

        evidence = make_evidence()

    return build_prediction_reflection(
        investigation_id="investigation_001",

        original_prediction=(
            "Plastic might look like food."
        ),

        reflection_choice=choice,

        selected_evidence_id=evidence_id,

        evidence=evidence,
    )


def test_reflection_preserves_original_prediction():

    reflection = make_reflection()

    assert reflection.original_prediction == (
        "Plastic might look like food."
    )


def test_reflection_is_not_scored():

    reflection = make_reflection()

    assert reflection.scored is False

    assert reflection.reflection_origin == (
        "student_self_report"
    )


def test_selected_evidence_is_preserved():

    reflection = make_reflection()

    assert reflection.selected_evidence_id == (
        "card1"
    )


def test_unknown_evidence_is_rejected():

    with pytest.raises(
        ValueError,

        match="not available",
    ):

        make_reflection(
            evidence_id="unknown_card"
        )


def test_reflection_can_omit_evidence():

    reflection = make_reflection(
        choice="still_unsure",

        evidence_id=None,
    )

    assert reflection.selected_evidence_id is None


def test_sufficient_research_can_have_gaps():

    evidence = make_evidence(
        gaps=[
            "Long-term accumulation remains unknown."
        ]
    )

    context = build_research_gap_context(
        evidence
    )

    assert context["research_status"] == "sufficient"

    assert context["research_coverage"] == (
        "open_questions_remain"
    )

    assert context["research_gap_count"] == 1


def test_no_reported_gaps_does_not_prove_prediction():

    context = build_research_gap_context(
        make_evidence()
    )

    assert context["research_coverage"] == (
        "no_reported_gaps"
    )

    assert context["prediction_resolution"] == (
        "not_assessed"
    )


def test_insufficient_research_preserves_uncertainty():

    evidence = make_evidence(
        status="insufficient",
    )

    context = build_research_gap_context(
        evidence
    )

    assert context["research_coverage"] == (
        "open_questions_remain"
    )


def test_blocked_research():

    evidence = make_evidence(
        status="blocked",

        include_cards=False,
    )

    context = build_research_gap_context(
        evidence
    )

    assert context["research_coverage"] == "blocked"

    assert context["available_discoveries"] == 0


def test_no_evidence_available():

    evidence = make_evidence(
        status="insufficient",

        include_cards=False,
    )

    context = build_research_gap_context(
        evidence
    )

    assert context["research_coverage"] == (
        "no_evidence"
    )


def test_duplicate_gaps_are_normalized():

    evidence = make_evidence(
        gaps=[
            "Long-term effects remain unknown.",
            " LONG-TERM effects remain unknown. ",
            "",
        ]
    )

    context = build_research_gap_context(
        evidence
    )

    assert context["research_gap_count"] == 1


def test_reflection_choice_validates_input():

    with patch(
        "builtins.input",

        side_effect=["9", "invalid", "2"],
    ):

        result = collect_reflection_choice()

    assert result == "thinking_changed"



def test_reflection_requires_only_one_response():

    with patch(
        "builtins.input",
        side_effect=["2"],
    ) as mock_input:

        reflection = run_prediction_reflection(
            investigation_id="investigation_001",

            original_prediction=(
                "Plastic might look like food."
            ),

            evidence=make_evidence(),
        )

    assert mock_input.call_count == 1

    assert reflection.reflection_choice == (
        "thinking_changed"
    )

    assert reflection.selected_evidence_id is None


def test_reflection_does_not_repeat_discoveries(capsys):

    evidence = make_evidence()

    with patch(
        "builtins.input",
        return_value="1",
    ):

        run_prediction_reflection(
            investigation_id="investigation_001",

            original_prediction=(
                "Plastic might look like food."
            ),

            evidence=evidence,
        )

    output = capsys.readouterr().out

    assert "Choose a discovery" not in output

    for card in evidence.cards:

        assert card.accessible_claim not in output



def test_complete_reflection_interaction(capsys):

    evidence = make_evidence(
        gaps=[
            "Long-term effects remain unknown."
        ]
    )

    with patch(
        "builtins.input",

        side_effect=["3"],
    ) as mock_input:

        reflection = run_prediction_reflection(
            investigation_id="investigation_001",

            original_prediction=(
                "Plastic might look like food."
            ),

            evidence=evidence,
        )

    assert mock_input.call_count == 1

    assert reflection.reflection_choice == (
        "needs_more_information"
    )

    assert reflection.selected_evidence_id is None

    assert reflection.research_gap_count == 1

    assert reflection.scored is False

    output = capsys.readouterr().out

    assert "There's still more to discover!" in output

    assert "Long-term effects remain unknown." not in output

def test_reflection_serialization():

    reflection = make_reflection()

    restored = (
        PredictionReflection.model_validate_json(
            reflection.model_dump_json()
        )
    )

    assert restored == reflection
