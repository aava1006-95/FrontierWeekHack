
import pytest

from api.schemas.sensemaking import (
    ActivitySpec,
    ActivitySubmission,
)

from api.tools.assessment import evaluate_activity


def make_activity(skill="vocabulary"):

    return ActivitySpec(
        id="activity_001",
        investigation_id="investigation_001",
        skill=skill,
        type="select",
        prompt=(
            "What does ingestion mean "
            "in this passage?"
        ),
        passage_ids=["noaa_001_p2"],
        evidence_ids=["card2"],
        options=[
            {
                "id": "a",
                "text": "Eating or swallowing something",
            },
            {
                "id": "b",
                "text": "Swimming away from something",
            },
            {
                "id": "c",
                "text": "Breaking something into pieces",
            },
        ],
        answer_key="a",
        feedback_by_option={
            "a": "Correct. Ingestion means taking something in by eating or swallowing.",
            "b": "Look for clues about eating plastic.",
            "c": "Think about what enters the animal's body.",
        },
        hint="Look at the words about animals eating plastic.",
        guidance_version=0,
        support_mode="standard",
    )


def test_correct_response():

    result = evaluate_activity(
        make_activity(),
        ActivitySubmission(
            activity_id="activity_001",
            selected_option_id="a",
        ),
    )

    assert result.observation.result == "correct"
    assert result.next_action == "verify_claim"


def test_vocabulary_scaffold():

    result = evaluate_activity(
        make_activity(),
        ActivitySubmission(
            activity_id="activity_001",
            selected_option_id="b",
        ),
    )

    assert result.observation.result == "incorrect"
    assert result.next_action == "scaffold_vocab"


def test_sentence_scaffold():

    result = evaluate_activity(
        make_activity("sentence_comprehension"),
        ActivitySubmission(
            activity_id="activity_001",
            selected_option_id="b",
        ),
    )

    assert result.next_action == "scaffold_sentence"


def test_assisted_response_requires_recheck():

    result = evaluate_activity(
        make_activity(),
        ActivitySubmission(
            activity_id="activity_001",
            selected_option_id="a",
        ),
        hint_used=True,
    )

    assert result.observation.hint_used is True
    assert result.next_action == "retry_activity"


def test_invalid_option_rejected():

    with pytest.raises(ValueError):

        evaluate_activity(
            make_activity(),
            ActivitySubmission(
                activity_id="activity_001",
                selected_option_id="invalid",
            ),
        )
