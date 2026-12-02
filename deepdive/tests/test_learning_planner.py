
import pytest

from api.planning.learning_planner import (
    build_learning_plan,
    SKILL_PRIORITY,
)

from api.schemas.planning import LearningPlan


OBJECTIVE = (
    "Distinguish claims from evidence "
    "and recognize cause and effect."
)


def make_dimension(
    practice=0,
    correct=0,
    independent=0,
    independent_correct=0,
    hints=0,
):

    return {
        "practice_responses": practice,

        "practice_answer_key_matches": correct,

        "independent_responses": independent,

        "independent_answer_key_matches": (
            independent_correct
        ),

        "hints_used": hints,
    }


def make_memory():

    return {
        "dimensions": {
            skill: make_dimension()

            for skill in [
                *SKILL_PRIORITY,
                "question_formulation",
            ]
        }
    }


def make_plan(
    memory,
    eligible_skills=SKILL_PRIORITY,
    **kwargs,
):

    return build_learning_plan(
        learning_memory=memory,

        curriculum_objective=OBJECTIVE,

        eligible_skills=eligible_skills,

        **kwargs,
    )


def test_empty_history_uses_fixed_priority():

    plan = make_plan(
        make_memory()
    )

    assert plan.target_skill == "vocabulary"

    assert plan.selection_reason == "unobserved_skill"

    assert plan.support_mode == "standard"


def test_alex_live_observation_history():

    memory = make_memory()

    memory["dimensions"]["evidence_organization"] = (
        make_dimension(
            practice=3,
            correct=3,
            hints=1,
        )
    )

    memory["dimensions"]["inferential_comprehension"] = (
        make_dimension(
            practice=1,
            correct=1,
        )
    )

    plan = make_plan(memory)

    assert plan.target_skill == "vocabulary"

    assert plan.target_history.total_observations == 0


def test_next_unobserved_skill_is_prioritized():

    memory = make_memory()

    memory["dimensions"]["vocabulary"] = (
        make_dimension(
            practice=1,
            correct=1,
        )
    )

    plan = make_plan(memory)

    assert plan.target_skill == (
        "sentence_comprehension"
    )


def test_curriculum_eligibility_is_respected():

    memory = make_memory()

    plan = make_plan(
        memory,

        eligible_skills=[
            "inferential_comprehension",
            "evidence_organization",
        ],
    )

    assert plan.target_skill == (
        "inferential_comprehension"
    )


def test_fewest_observations_when_all_are_observed():

    memory = make_memory()

    counts = {
        "vocabulary": 4,
        "sentence_comprehension": 3,
        "inferential_comprehension": 1,
        "evidence_organization": 5,
    }

    for skill, count in counts.items():

        memory["dimensions"][skill] = (
            make_dimension(
                practice=count,
                correct=count,
            )
        )

    plan = make_plan(memory)

    assert plan.target_skill == (
        "inferential_comprehension"
    )

    assert plan.selection_reason == (
        "limited_observation_coverage"
    )


def test_independent_responses_count_toward_coverage():

    memory = make_memory()

    memory["dimensions"]["vocabulary"] = (
        make_dimension(
            independent=1,
            independent_correct=1,
        )
    )

    plan = make_plan(memory)

    assert plan.target_skill == (
        "sentence_comprehension"
    )


def test_accuracy_does_not_drive_initial_target():

    memory = make_memory()

    memory["dimensions"]["vocabulary"] = (
        make_dimension(
            practice=5,
            correct=0,
        )
    )

    plan = make_plan(memory)

    assert plan.target_skill == (
        "sentence_comprehension"
    )


def test_empty_eligible_skills_rejected():

    with pytest.raises(ValueError):

        make_plan(
            make_memory(),

            eligible_skills=[],
        )


def test_unsupported_skill_rejected():

    with pytest.raises(
        ValueError,

        match="Unsupported planning skills",
    ):

        make_plan(
            make_memory(),

            eligible_skills=[
                "question_formulation"
            ],
        )


def test_duplicate_eligible_skills_rejected():

    with pytest.raises(ValueError):

        make_plan(
            make_memory(),

            eligible_skills=[
                "vocabulary",
                "vocabulary",
            ],
        )


def test_missing_history_is_not_treated_as_zero():

    memory = make_memory()

    del memory["dimensions"]["vocabulary"]

    with pytest.raises(
        ValueError,

        match="Missing learning history",
    ):

        make_plan(memory)


def test_invalid_response_counts_rejected():

    memory = make_memory()

    memory["dimensions"]["vocabulary"] = (
        make_dimension(
            practice=1,
            correct=2,
        )
    )

    with pytest.raises(ValueError):

        make_plan(memory)


def test_activity_budget_is_bounded():

    with pytest.raises(ValueError):

        make_plan(
            make_memory(),

            max_activities=10,
        )


def test_learning_plan_serialization():

    plan = make_plan(
        make_memory()
    )

    restored = LearningPlan.model_validate_json(
        plan.model_dump_json()
    )

    assert restored == plan


def test_fixed_priority_is_independent_of_input_order():

    memory = make_memory()

    first = make_plan(memory)

    second = make_plan(
        memory,

        eligible_skills=list(
            reversed(SKILL_PRIORITY)
        ),
    )

    assert first.target_skill == second.target_skill
