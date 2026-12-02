
from copy import deepcopy

import pytest

from api.schemas.sensemaking import (
    ActivitySpec,
    Observation,
)

from api.schemas.research import EvidencePack

from api.planning.learning_planner import (
    build_learning_plan,
)

from api.planning.probe_planner import (
    build_initial_probe,
    select_next_probe,
)

from api.planning.probe_validation import (
    validate_probe_activity,
)


PASSAGE = (
    "Plastic waste can travel through "
    "rivers into oceans."
)

PASSAGE_ID = "p1"


def make_evidence():

    return EvidencePack(
        question_id="q1",

        status="insufficient",

        cards=[
            {
                "id": "card1",

                "accessible_claim": (
                    "Some rivers retain plastic."
                ),

                "source_id": "fixture_source",

                "passage_id": "research_p1",

                "supporting_quote": (
                    "Rivers may retain plastic "
                    "within their systems."
                ),

                "support_type": "fact",
            }
        ],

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
        ],

        missing_context=[
            "Long-term retention remains uncertain."
        ],
    )


def make_initial_probe():

    plan = build_learning_plan(
        learning_memory={
            "dimensions": {
                "vocabulary": {
                    "practice_responses": 0,

                    "practice_answer_key_matches": 0,

                    "independent_responses": 0,

                    "independent_answer_key_matches": 0,

                    "hints_used": 0,
                }
            }
        },

        curriculum_objective=(
            "Interpret word meanings in context."
        ),

        eligible_skills=["vocabulary"],

        max_activities=3,
    )

    return build_initial_probe(plan)


def make_observation(result="correct"):

    return Observation(
        activity_id="activity_001",

        skill="vocabulary",

        result=result,

        hint_used=False,

        first_attempt=True,

        support_hypothesis=None,

        evidence_ids=["card1"],
    )


def make_followup_probe(result="correct"):

    return select_next_probe(
        previous_probe=make_initial_probe(),

        observation=make_observation(result),

        completed_activities=1,
    )


def make_activity():

    return {
        "id": "activity_001",

        "investigation_id": "investigation_001",

        "skill": "vocabulary",

        "type": "select",

        "prompt": (
            'What does "retain" mean in this sentence?'
        ),

        "learning_support": None,

        "design": {
            "operation": "interpret_word_meaning",

            "target_concept": "meaning of retain",

            "target_word": "retain",

            "material": {
                "text": (
                    "Some rivers retain plastic."
                ),

                "origin": "research_based",
            },

            "answer_justification": (
                "Retain means keeping something "
                "rather than carrying it away."
            ),
        },

        "passage_ids": ["research_p1"],

        "evidence_ids": ["card1"],

        "options": [
            {
                "id": "a",
                "text": "Keep something inside",
            },
            {
                "id": "b",
                "text": "Break something apart",
            },
            {
                "id": "c",
                "text": "Carry something away",
            },
        ],

        "answer_key": "a",

        "feedback_by_option": {
            "a": "Yes, retain means to keep.",
            "b": "Retain does not mean break.",
            "c": "Retain does not mean carry away.",
        },

        "hint": (
            "Think about plastic staying in a river."
        ),

        "guidance_version": 0,

        "support_mode": "standard",
    }


def make_transfer():

    data = make_activity()

    data["id"] = "activity_002"

    data["type"] = "independent_exit"

    data["support_mode"] = "independent"

    data["hint"] = None

    data["learning_support"] = None

    data["passage_ids"] = []

    data["evidence_ids"] = []

    data["design"]["material"] = {
        "text": (
            "Some sponges retain water "
            "after being lifted from a bucket."
        ),

        "origin": "instructional_example",
    }

    return data


def make_scaffold():

    data = make_transfer()

    data["type"] = "select"

    data["support_mode"] = "targeted"

    data["learning_support"] = (
        "Retain means to keep rather than lose. "
        "Imagine water remaining in a wet sponge."
    )

    return data


def validate(
    activity=None,
    probe=None,
    previous=(),
):

    if activity is None:

        activity = make_activity()

    if probe is None:

        probe = make_initial_probe()

    return validate_probe_activity(
        activity=activity,

        probe=probe,

        evidence=make_evidence(),

        original_passage=PASSAGE,

        original_passage_id=PASSAGE_ID,

        previous_activities=previous,
    )


def validate_transfer(activity=None):

    return validate(
        activity=(
            make_transfer()

            if activity is None

            else activity
        ),

        probe=make_followup_probe(),

        previous=[make_activity()],
    )


def test_valid_initial_probe():

    result = validate()

    assert result.design.target_word == "retain"


def test_legacy_activity_without_design_still_valid():

    data = make_activity()

    del data["design"]

    activity = ActivitySpec.model_validate(data)

    assert activity.design is None


def test_probe_requires_design_metadata():

    data = make_activity()

    del data["design"]

    with pytest.raises(
        ValueError,

        match="requires design metadata",
    ):

        validate(data)


def test_activity_skill_mismatch():

    data = make_activity()

    data["skill"] = "sentence_comprehension"

    with pytest.raises(
        ValueError,

        match="skill does not match",
    ):

        validate(data)


def test_instructional_operation_mismatch():

    data = make_activity()

    data["design"]["operation"] = (
        "draw_supported_inference"
    )

    data["design"]["target_word"] = None

    with pytest.raises(
        ValueError,

        match="operation does not match",
    ):

        validate(data)


def test_vocabulary_requires_target_word():

    data = make_activity()

    data["design"]["target_word"] = None

    with pytest.raises(
        ValueError,

        match="requires a target word",
    ):

        validate(data)


def test_target_word_must_appear_in_material():

    data = make_activity()

    data["design"]["material"]["text"] = (
        "Some rivers carry plastic."
    )

    with pytest.raises(
        ValueError,

        match="Target word must appear",
    ):

        validate(data)


def test_vocabulary_prompt_references_target_word():

    data = make_activity()

    data["prompt"] = (
        "Where does plastic travel?"
    )

    with pytest.raises(
        ValueError,

        match="must reference the target word",
    ):

        validate(data)


def test_unknown_evidence_reference():

    data = make_activity()

    data["evidence_ids"] = [
        "unknown_card"
    ]

    with pytest.raises(
        ValueError,

        match="Unknown evidence reference",
    ):

        validate(data)


def test_unknown_passage_reference():

    data = make_activity()

    data["passage_ids"] = [
        "unknown_passage"
    ]

    with pytest.raises(
        ValueError,

        match="Unknown passage reference",
    ):

        validate(data)


def test_research_material_requires_evidence():

    data = make_activity()

    data["evidence_ids"] = []

    with pytest.raises(
        ValueError,

        match="requires evidence references",
    ):

        validate(data)


def test_constructed_material_cannot_claim_evidence():

    data = make_transfer()

    data["evidence_ids"] = [
        "card1"
    ]

    with pytest.raises(
        ValueError,

        match="not be attributed to research",
    ):

        validate_transfer(data)


def test_duplicate_answer_options():

    data = make_activity()

    data["options"][1]["text"] = (
        "KEEP SOMETHING INSIDE!"
    )

    with pytest.raises(
        ValueError,

        match="Duplicate answer option",
    ):

        validate(data)


def test_support_cannot_copy_complete_answer():

    data = make_activity()

    data["learning_support"] = (
        "Remember to keep something inside."
    )

    with pytest.raises(
        ValueError,

        match="reveals the complete",
    ):

        validate(data)


def test_hint_cannot_copy_complete_answer():

    data = make_activity()

    data["hint"] = (
        "The idea is to keep something inside."
    )

    with pytest.raises(
        ValueError,

        match="Hint reveals",
    ):

        validate(data)


def test_valid_transfer_activity():

    activity = validate_transfer()

    assert activity.type == "independent_exit"

    assert activity.design.material.origin == (
        "instructional_example"
    )


def test_transfer_cannot_include_hint():

    data = make_transfer()

    data["hint"] = (
        "Think about the meaning of retain."
    )

    with pytest.raises(
        ValueError,

        match="cannot contain hints",
    ):

        validate_transfer(data)


def test_transfer_cannot_include_teaching_support():

    data = make_transfer()

    data["learning_support"] = (
        "Retain means keep."
    )

    with pytest.raises(
        ValueError,

        match="cannot contain learning support",
    ):

        validate_transfer(data)


def test_transfer_cannot_reuse_research_material():

    data = make_transfer()

    data["design"]["material"]["text"] = (
        "Some rivers retain plastic."
    )

    with pytest.raises(
        ValueError,

        match="reuses previously",
    ):

        validate_transfer(data)


def test_transfer_preserves_target_word():

    data = make_transfer()

    data["design"]["target_word"] = "absorb"

    data["design"]["material"]["text"] = (
        "Some sponges absorb water."
    )

    data["prompt"] = (
        'What does "absorb" mean in this sentence?'
    )

    with pytest.raises(
        ValueError,

        match="preserve the target word",
    ):

        validate_transfer(data)


def test_transfer_preserves_target_concept():

    data = make_transfer()

    data["design"]["target_concept"] = (
        "properties of sponges"
    )

    with pytest.raises(
        ValueError,

        match="preserve the target concept",
    ):

        validate_transfer(data)


def test_followup_requires_previous_activity():

    with pytest.raises(
        ValueError,

        match="Previous probe activity not found",
    ):

        validate(
            activity=make_transfer(),

            probe=make_followup_probe(),
        )


def test_scaffold_requires_teaching_support():

    data = make_scaffold()

    data["learning_support"] = None

    with pytest.raises(
        ValueError,

        match="Scaffold requires learning support",
    ):

        validate(
            activity=data,

            probe=make_followup_probe(
                result="incorrect"
            ),

            previous=[make_activity()],
        )


def test_valid_scaffold():

    activity = validate(
        activity=make_scaffold(),

        probe=make_followup_probe(
            result="incorrect"
        ),

        previous=[make_activity()],
    )

    assert activity.support_mode == "targeted"


def test_previous_activity_id_cannot_be_reused():

    data = make_transfer()

    data["id"] = "activity_001"

    with pytest.raises(
        ValueError,

        match="ID has already been used",
    ):

        validate_transfer(data)


def test_validation_does_not_mutate_input():

    data = make_activity()

    original = deepcopy(data)

    validate(data)

    assert data == original
