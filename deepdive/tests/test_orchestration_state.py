
import pytest

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    update_state,
    append_execution_trace,
)

from api.schemas.curiosity import QuestionOption

from api.schemas.research import EvidencePack


def make_state():

    return InvestigationState(
        investigation_id="investigation_001",

        student_id="student_001",

        classroom_id="classroom_001",

        teacher_id="teacher_001",

        passage_id="passage_001",

        passage=(
            "Plastic waste can travel "
            "through rivers into oceans."
        ),

        objective_id="objective_001",

        curriculum_objective=(
            "Interpret vocabulary in context."
        ),
    )


def make_question():

    return QuestionOption(
        id="question_001",

        question=(
            "How does plastic reach oceans?"
        ),

        type="cause_effect",

        passage_id="passage_001",

        objective_id="objective_001",

        search_topics=[
            "plastic pollution in rivers"
        ],

        prediction_options=[
            "Rivers carry plastic.",
            "Wind carries plastic.",
            "Plastic is left on beaches.",
        ],
    )


def make_evidence():

    return EvidencePack(
        question_id="question_001",

        status="insufficient",

        cards=[],

        sources=[],

        missing_context=[
            "Further evidence is needed."
        ],
    )


def test_initial_state():

    state = make_state()

    assert state.stage == "initialized"

    assert state.completed_activities == 0

    assert not state.is_terminal

    assert state.question is None

    assert state.evidence is None


def test_state_serialization():

    state = make_state()

    restored = InvestigationState.model_validate_json(
        state.model_dump_json()
    )

    assert restored == state


def test_state_update_preserves_original():

    original = make_state()

    updated = update_state(
        original,
        stage="prepared",
    )

    assert original.stage == "initialized"

    assert updated.stage == "prepared"


def test_student_identity_is_immutable():

    with pytest.raises(
        ValueError,
        match="immutable field",
    ):

        update_state(
            make_state(),
            student_id="another_student",
        )


def test_investigation_identity_is_immutable():

    with pytest.raises(
        ValueError,
        match="immutable field",
    ):

        update_state(
            make_state(),
            investigation_id="another_investigation",
        )


def test_unknown_state_field_is_rejected():

    with pytest.raises(ValueError):

        update_state(
            make_state(),
            unexpected_field=True,
        )


def test_invalid_stage_is_rejected():

    with pytest.raises(ValueError):

        update_state(
            make_state(),
            stage="unknown_stage",
        )


def test_prediction_requires_question():

    with pytest.raises(
        ValueError,
        match="Prediction requires",
    ):

        update_state(
            make_state(),
            prediction="Rivers carry plastic.",
        )


def test_question_can_be_selected():

    state = update_state(
        make_state(),

        question=make_question(),

        stage="awaiting_prediction",
    )

    assert state.question.id == "question_001"


def test_question_passage_mismatch_is_rejected():

    question = make_question().model_copy(
        update={
            "passage_id": "another_passage",
        }
    )

    with pytest.raises(
        ValueError,
        match="Question passage mismatch",
    ):

        update_state(
            make_state(),
            question=question,
        )


def test_question_objective_mismatch_is_rejected():

    question = make_question().model_copy(
        update={
            "objective_id": "another_objective",
        }
    )

    with pytest.raises(
        ValueError,
        match="Question objective mismatch",
    ):

        update_state(
            make_state(),
            question=question,
        )


def test_evidence_requires_question():

    with pytest.raises(
        ValueError,
        match="Evidence requires selected question",
    ):

        update_state(
            make_state(),
            evidence=make_evidence(),
        )


def test_evidence_requires_prediction():

    with pytest.raises(
        ValueError,
        match="Evidence requires prediction",
    ):

        update_state(
            make_state(),

            question=make_question(),

            evidence=make_evidence(),
        )


def test_evidence_question_mismatch_is_rejected():

    evidence = make_evidence().model_copy(
        update={
            "question_id": "another_question",
        }
    )

    with pytest.raises(
        ValueError,
        match="Evidence question mismatch",
    ):

        update_state(
            make_state(),

            question=make_question(),

            prediction="Rivers carry plastic.",

            evidence=evidence,
        )


def test_valid_research_state():

    state = update_state(
        make_state(),

        question=make_question(),

        prediction="Rivers carry plastic.",

        evidence=make_evidence(),

        stage="researching",
    )

    assert state.evidence is not None

    assert state.evidence.status == "insufficient"


def test_terminal_state_requires_reason():

    with pytest.raises(
        ValueError,
        match="requires stop reason",
    ):

        update_state(
            make_state(),

            stage="completed",

            terminal_status="completed",
        )


def test_terminal_stage_must_match_status():

    with pytest.raises(
        ValueError,
        match="Terminal stage and status mismatch",
    ):

        update_state(
            make_state(),

            stage="blocked",

            terminal_status="completed",

            stop_reason="research_blocked",
        )


def test_terminal_state_cannot_be_updated():

    completed = update_state(
        make_state(),

        stage="completed",

        terminal_status="completed",

        stop_reason="test_finished",
    )

    assert completed.is_terminal

    with pytest.raises(
        ValueError,
        match="Cannot update terminal investigation",
    ):

        update_state(
            completed,
            stage="researching",
        )


def test_execution_trace():

    initial = make_state()

    prepared = append_execution_trace(
        initial,

        "memory_loader",

        stage="prepared",
    )

    assert initial.execution_trace == []

    assert prepared.execution_trace == [
        "memory_loader"
    ]


def test_independent_state_instances():

    first = make_state()

    second = make_state()

    first.execution_trace.append(
        "synthetic_test"
    )

    assert second.execution_trace == []
