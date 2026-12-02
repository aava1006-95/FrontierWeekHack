
import pytest

from api.schemas.activity_design import (
    ActivityDesign,
)

from api.planning.learning_planner import (
    build_learning_plan,
)

from api.planning.probe_planner import (
    build_initial_probe,
)

from api.planning.probe_validation import (
    validate_probe_activity,
)

from test_probe_validation import (
    make_activity,
    make_evidence,
    PASSAGE,
    PASSAGE_ID,
)


def make_probe(skill):

    plan = build_learning_plan(
        learning_memory={
            "dimensions": {
                skill: {
                    "practice_responses": 0,

                    "practice_answer_key_matches": 0,

                    "independent_responses": 0,

                    "independent_answer_key_matches": 0,

                    "hints_used": 0,
                }
            }
        },

        curriculum_objective=(
            "Interpret reading and connect "
            "claims with supporting evidence."
        ),

        eligible_skills=[skill],

        max_activities=3,
    )

    return build_initial_probe(plan)


def set_options(data, options):

    data["options"] = [
        {
            "id": option_id,

            "text": text,
        }

        for option_id, text in zip(
            ["a", "b", "c"],

            options,
        )
    ]

    data["answer_key"] = "a"

    data["feedback_by_option"] = {
        "a": "This interpretation fits the text.",

        "b": "Read the information again.",

        "c": "Consider the relationship in the text.",
    }

    data["hint"] = None

    data["learning_support"] = None

    return data


def make_sentence_activity():

    data = make_activity()

    data["skill"] = (
        "sentence_comprehension"
    )

    data["prompt"] = (
        'What relationship does "although" '
        "express here?"
    )

    data["design"] = {
        "operation": (
            "interpret_sentence_relationship"
        ),

        "target_concept": (
            "contrast between two outcomes"
        ),

        "relationship_type": "contrast",

        "material": {
            "text": (
                "Although Mia packed an umbrella, "
                "she still got wet."
            ),

            "origin": "instructional_example",
        },

        "answer_justification": (
            "Although introduces a contrast "
            "between preparing for rain and "
            "still getting wet."
        ),
    }

    data["passage_ids"] = []

    data["evidence_ids"] = []

    return set_options(
        data,

        [
            "A contrast between preparation and outcome",

            "Two events with identical outcomes",

            "Instructions for packing a bag",
        ],
    )


def make_inference_activity():

    data = make_activity()

    data["skill"] = (
        "inferential_comprehension"
    )

    data["prompt"] = (
        "Why might less plastic reach the "
        "ocean than enters a river?"
    )

    data["design"] = {
        "operation": (
            "draw_supported_inference"
        ),

        "target_concept": (
            "drawing a possible conclusion "
            "from river retention"
        ),

        "material": {
            "text": (
                "Some rivers retain plastic."
            ),

            "origin": "research_based",
        },

        "answer_justification": (
            "If some plastic remains in the river, "
            "less may reach the ocean."
        ),
    }

    return set_options(
        data,

        [
            "Some plastic may remain in the river",

            "Every piece immediately reaches the ocean",

            "Rivers always destroy all plastic",
        ],
    )


def make_evidence_activity():

    data = make_activity()

    data["skill"] = (
        "evidence_organization"
    )

    claim = (
        "Not all river plastic immediately "
        "reaches the ocean"
    )

    data["prompt"] = (
        f"Which discovery supports the claim: {claim}?"
    )

    data["design"] = {
        "operation": (
            "connect_claim_and_evidence"
        ),

        "target_concept": (
            "connecting retention evidence "
            "to a claim"
        ),

        "claim_to_evaluate": claim,

        "material": {
            "text": (
                "Some rivers retain plastic."
            ),

            "origin": "research_based",
        },

        "answer_justification": (
            "Plastic retained in a river "
            "has not immediately reached "
            "the ocean."
        ),
    }

    return set_options(
        data,

        [
            "Some rivers retain plastic",

            "All river plastic reaches the ocean immediately",

            "The research establishes no river retention",
        ],
    )


def validate(data):

    return validate_probe_activity(
        activity=data,

        probe=make_probe(data["skill"]),

        evidence=make_evidence(),

        original_passage=PASSAGE,

        original_passage_id=PASSAGE_ID,
    )


def test_sentence_activity_is_valid():

    activity = validate(
        make_sentence_activity()
    )

    assert activity.design.relationship_type == (
        "contrast"
    )


def test_sentence_requires_relationship_type():

    data = make_sentence_activity()

    del data["design"]["relationship_type"]

    with pytest.raises(
        ValueError,

        match="requires a relationship type",
    ):

        validate(data)


def test_inference_activity_is_valid():

    activity = validate(
        make_inference_activity()
    )

    assert activity.design.operation == (
        "draw_supported_inference"
    )


def test_inference_cannot_use_vocabulary_operation():

    data = make_inference_activity()

    data["design"]["operation"] = (
        "interpret_word_meaning"
    )

    data["design"]["target_word"] = "plastic"

    with pytest.raises(
        ValueError,

        match="operation does not match",
    ):

        validate(data)


def test_evidence_activity_is_valid():

    activity = validate(
        make_evidence_activity()
    )

    assert activity.design.claim_to_evaluate


def test_evidence_activity_requires_claim():

    data = make_evidence_activity()

    del data["design"]["claim_to_evaluate"]

    with pytest.raises(
        ValueError,

        match="requires a claim to evaluate",
    ):

        validate(data)


def test_evidence_prompt_must_reference_claim():

    data = make_evidence_activity()

    data["prompt"] = (
        "Where does plastic travel?"
    )

    with pytest.raises(
        ValueError,

        match="must reference the claim",
    ):

        validate(data)


def test_constructed_example_has_no_research_attribution():

    data = make_sentence_activity()

    data["evidence_ids"] = ["card1"]

    with pytest.raises(
        ValueError,

        match="not be attributed to research",
    ):

        validate(data)


def test_constructed_example_has_no_passage_attribution():

    data = make_sentence_activity()

    data["passage_ids"] = ["research_p1"]

    with pytest.raises(
        ValueError,

        match="not be attributed to retrieved passages",
    ):

        validate(data)


def test_inference_rejects_unrelated_metadata():

    data = make_inference_activity()["design"]

    data["relationship_type"] = "contrast"

    with pytest.raises(
        ValueError,

        match="Unexpected relationship type",
    ):

        ActivityDesign.model_validate(data)


def test_vocabulary_requires_exact_word_form():

    data = make_activity()

    data["design"]["material"]["text"] = (
        "A river retains plastic."
    )

    with pytest.raises(
        ValueError,

        match="Target word must appear",
    ):

        validate(data)


def test_vocabulary_accepts_case_variation():

    data = make_activity()

    data["design"]["material"]["text"] = (
        "Some rivers RETAIN plastic."
    )

    activity = validate(data)

    assert activity.design.target_word == "retain"
