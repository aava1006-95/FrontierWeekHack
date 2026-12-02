
import pytest

from api.schemas.probe import ProbePlan

from api.schemas.sensemaking import Observation

from api.planning.learning_planner import (
    build_learning_plan,
    SKILL_PRIORITY,
)

from api.planning.probe_planner import (
    build_initial_probe,
    select_next_probe,
)


def make_learning_plan(skill="vocabulary"):

    memory = {
        "dimensions": {
            item: {
                "practice_responses": 0,

                "practice_answer_key_matches": 0,

                "independent_responses": 0,

                "independent_answer_key_matches": 0,

                "hints_used": 0,
            }

            for item in SKILL_PRIORITY
        }
    }

    return build_learning_plan(
        learning_memory=memory,

        curriculum_objective=(
            "Understand relationships and "
            "support conclusions with evidence."
        ),

        eligible_skills=[skill],

        max_activities=3,
    )


def make_initial_probe(skill="vocabulary"):

    return build_initial_probe(
        make_learning_plan(skill)
    )


def make_observation(
    result="correct",
    hint_used=False,
    skill="vocabulary",
    activity_id="activity_001",
    first_attempt=True,
):

    return Observation(
        activity_id=activity_id,

        skill=skill,

        result=result,

        hint_used=hint_used,

        first_attempt=first_attempt,

        support_hypothesis=None,

        evidence_ids=["card1"],
    )


def next_probe(
    previous=None,
    observation=None,
    completed=1,
    budget=3,
):

    if previous is None:

        previous = make_initial_probe()

    if observation is None:

        observation = make_observation()

    return select_next_probe(
        previous_probe=previous,

        observation=observation,

        completed_activities=completed,

        max_activities=budget,
    )


def make_scaffold():

    return next_probe(
        observation=make_observation(
            result="incorrect"
        )
    )


def test_initial_probe_uses_planned_skill():

    probe = make_initial_probe(
        "sentence_comprehension"
    )

    assert probe.target_skill == (
        "sentence_comprehension"
    )

    assert probe.stage == "initial_probe"

    assert probe.support_mode == "standard"


def test_initial_probe_has_instructional_contract():

    probe = make_initial_probe()

    assert probe.instructional_contract.operation == (
        "interpret_word_meaning"
    )


def test_initial_probe_has_no_previous_activity():

    probe = make_initial_probe()

    assert probe.previous_activity_id is None


def test_correct_unhinted_response_requests_transfer():

    probe = next_probe()

    assert probe.stage == "transfer_check"

    assert probe.selection_reason == (
        "correct_without_hint"
    )

    assert probe.support_mode == "independent"


def test_transfer_requires_new_material():

    probe = next_probe()

    assert probe.requires_new_material is True


def test_transfer_disallows_instructional_support():

    probe = next_probe()

    assert probe.allows_hint is False

    assert probe.allows_learning_support is False

    assert probe.support_strategy is None


def test_incorrect_response_requests_scaffold():

    probe = make_scaffold()

    assert probe.stage == (
        "scaffolded_application"
    )

    assert probe.selection_reason == (
        "incorrect_response"
    )

    assert probe.support_mode == "targeted"


def test_uncertain_response_requests_scaffold():

    probe = next_probe(
        observation=make_observation(
            result="uncertain"
        )
    )

    assert probe.stage == (
        "scaffolded_application"
    )

    assert probe.selection_reason == (
        "uncertain_response"
    )


def test_hint_supported_response_requests_scaffold():

    probe = next_probe(
        observation=make_observation(
            result="correct",

            hint_used=True,
        )
    )

    assert probe.selection_reason == (
        "hint_supported_response"
    )

    assert probe.stage == (
        "scaffolded_application"
    )


def test_scaffold_preserves_target_skill():

    probe = next_probe(
        previous=make_initial_probe(
            "inferential_comprehension"
        ),

        observation=make_observation(
            result="incorrect",

            skill="inferential_comprehension",
        ),
    )

    assert probe.target_skill == (
        "inferential_comprehension"
    )

    assert probe.support_strategy == (
        "guided_reasoning"
    )


def test_scaffold_references_previous_activity():

    probe = make_scaffold()

    assert probe.previous_activity_id == (
        "activity_001"
    )


def test_successful_scaffold_can_request_transfer():

    probe = next_probe(
        previous=make_scaffold(),

        observation=make_observation(
            activity_id="activity_002"
        ),

        completed=2,
    )

    assert probe.stage == "transfer_check"

    assert probe.previous_activity_id == (
        "activity_002"
    )


def test_unsuccessful_scaffold_ends_sequence():

    probe = next_probe(
        previous=make_scaffold(),

        observation=make_observation(
            result="incorrect",

            activity_id="activity_002",
        ),

        completed=2,
    )

    assert probe is None


def test_hint_supported_scaffold_ends_sequence():

    probe = next_probe(
        previous=make_scaffold(),

        observation=make_observation(
            result="correct",

            hint_used=True,

            activity_id="activity_002",
        ),

        completed=2,
    )

    assert probe is None


def test_completed_transfer_ends_sequence():

    transfer = next_probe()

    probe = next_probe(
        previous=transfer,

        observation=make_observation(
            activity_id="activity_002"
        ),

        completed=2,
    )

    assert probe is None


def test_activity_budget_is_respected():

    probe = next_probe(
        previous=make_scaffold(),

        observation=make_observation(
            activity_id="activity_002"
        ),

        completed=2,

        budget=2,
    )

    assert probe is None


def test_invalid_activity_budget_rejected():

    with pytest.raises(
        ValueError,

        match="Invalid probe activity budget",
    ):

        next_probe(budget=10)


def test_invalid_completed_count_rejected():

    with pytest.raises(
        ValueError,

        match="Invalid completed activity count",
    ):

        next_probe(completed=0)


def test_observation_skill_mismatch_rejected():

    with pytest.raises(
        ValueError,

        match="Observation skill",
    ):

        next_probe(
            observation=make_observation(
                skill="evidence_organization"
            )
        )


def test_reused_observation_rejected():

    with pytest.raises(
        ValueError,

        match="reuse the previous",
    ):

        next_probe(
            previous=make_scaffold(),

            observation=make_observation(),
        )


def test_transfer_hint_violation_rejected():

    with pytest.raises(
        ValueError,

        match="hint permissions",
    ):

        next_probe(
            previous=next_probe(),

            observation=make_observation(
                activity_id="activity_002",

                hint_used=True,
            ),

            completed=2,
        )


def test_non_first_attempt_rejected():

    with pytest.raises(
        ValueError,

        match="first-attempt",
    ):

        next_probe(
            observation=make_observation(
                first_attempt=False
            )
        )


def test_invalid_transfer_schema_rejected():

    data = next_probe().model_dump(
        mode="json"
    )

    data["allows_hint"] = True

    with pytest.raises(
        ValueError,

        match="cannot allow hints",
    ):

        ProbePlan.model_validate(data)


def test_probe_serialization():

    probe = make_scaffold()

    restored = ProbePlan.model_validate_json(
        probe.model_dump_json()
    )

    assert restored == probe
