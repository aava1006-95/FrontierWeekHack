
import pytest

from api.orchestration.preparation import (
    prepare_investigation,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.storage.classroom_store import (
    ClassroomStore,
    DEMO_CLASSROOM_ID,
)

from api.storage.learning_store import (
    LearningStore,
    DEMO_TEACHER_ID,
)

from api.storage.curiosity_store import (
    CuriosityStore,
)

from api.storage.database import (
    database_connection,
)

from api.schemas.sensemaking import (
    ActivitySubmission,
)

from test_sensemaking_executor import (
    make_initial_activity,
)

from test_curiosity_executor import (
    make_prepared_state,
    make_questions,
)


STUDENT_ID = "student_demo_001"

OTHER_STUDENT_ID = "student_demo_002"

PASSAGE = (
    "Plastic waste can travel through rivers "
    "into oceans."
)

OBJECTIVE = (
    "Interpret vocabulary and relationships "
    "in informational reading."
)


@pytest.fixture
def db_path(tmp_path):

    path = tmp_path / "preparation.db"

    classroom = ClassroomStore(path)

    classroom.ensure_demo_classroom()

    return path


def prepare(
    db_path,
    **overrides,
):

    arguments = {
        "student_id": STUDENT_ID,

        "classroom_id": DEMO_CLASSROOM_ID,

        "teacher_id": DEMO_TEACHER_ID,

        "passage_id": "passage_001",

        "passage": PASSAGE,

        "objective_id": "objective_001",

        "curriculum_objective": OBJECTIVE,

        "db_path": db_path,
    }

    arguments.update(
        overrides
    )

    return prepare_investigation(
        **arguments
    )


def seed_previous_investigation(
    db_path,
    *,
    student_id=STUDENT_ID,
):

    store = LearningStore(
        db_path
    )

    curiosity = CuriosityStore(
        db_path
    )

    investigation_id = (
        f"previous_{student_id}"
    )

    question = make_questions().questions[0]

    prediction = (
        question.prediction_options[0]
    )

    store.start_investigation(
        investigation_id=investigation_id,

        student_id=student_id,

        question=question.question,

        prediction=prediction,

        passage=PASSAGE,

        classroom_id=DEMO_CLASSROOM_ID,
    )

    curiosity.register_root_question(
        investigation_id=investigation_id,

        student_id=student_id,

        question=question,
    )

    activity = make_initial_activity(
        make_prepared_state()
    )

    activity = activity.model_copy(
        update={
            "investigation_id": investigation_id,

            "id": "previous_vocabulary_activity",
        }
    )

    submission = ActivitySubmission(
        activity_id=activity.id,

        selected_option_id=(
            activity.answer_key
        ),
    )

    store.record_activity(
        event_id=(
            f"{investigation_id}:response_1"
        ),

        activity=activity,

        submission=submission,

        hint_used=False,

        first_attempt=True,
    )

    store.complete_investigation(
        investigation_id=investigation_id,

        state={
            "investigation_id": investigation_id,

            "question": question.model_dump(
                mode="json"
            ),

            "prediction": prediction,

            "evidence": None,
        },
    )

    return question


def test_preparation_creates_structured_state(
    db_path,
):

    state = prepare(
        db_path
    )

    assert isinstance(
        state,
        InvestigationState,
    )

    assert state.stage == "prepared"

    assert not state.is_terminal

    assert state.investigation_id.startswith(
        "investigation_"
    )


def test_preparation_preserves_identity(
    db_path,
):

    state = prepare(
        db_path
    )

    assert state.student_id == STUDENT_ID

    assert state.classroom_id == DEMO_CLASSROOM_ID

    assert state.teacher_id == DEMO_TEACHER_ID


def test_preparation_preserves_curriculum(
    db_path,
):

    state = prepare(
        db_path
    )

    assert state.passage == PASSAGE

    assert state.curriculum_objective == OBJECTIVE

    assert (
        state.learning_plan.curriculum_objective
        == OBJECTIVE
    )


def test_new_student_has_no_learning_observations(
    db_path,
):

    state = prepare(
        db_path
    )

    dimensions = (
        state.learning_memory_before["dimensions"]
    )

    assert len(dimensions) == 5

    for dimension in dimensions.values():

        assert dimension["practice_responses"] == 0

        assert dimension["independent_responses"] == 0


def test_new_student_has_no_instructional_history(
    db_path,
):

    state = prepare(
        db_path
    )

    assert not (
        state.instructional_memory_before[
            "has_instructional_history"
        ]
    )

    assert (
        state.instructional_memory_before[
            "summary"
        ]["instructional_events"]
        == 0
    )


def test_new_student_has_no_curiosity_history(
    db_path,
):

    state = prepare(
        db_path
    )

    assert not (
        state.exploration_context[
            "has_exploration_history"
        ]
    )

    assert (
        state.exploration_context["curiosity"]
        ["recent_selected_questions"]
        == []
    )


def test_initial_planner_selects_vocabulary(
    db_path,
):

    state = prepare(
        db_path
    )

    assert state.learning_plan.target_skill == (
        "vocabulary"
    )

    assert state.learning_plan.selection_reason == (
        "unobserved_skill"
    )


def test_preparation_loads_previous_observations(
    db_path,
):

    seed_previous_investigation(
        db_path
    )

    state = prepare(
        db_path
    )

    vocabulary = (
        state.learning_memory_before
        ["dimensions"]["vocabulary"]
    )

    assert vocabulary["practice_responses"] == 1

    assert (
        vocabulary["practice_answer_key_matches"]
        == 1
    )

    assert vocabulary["independent_responses"] == 0


def test_planner_adapts_to_previous_observations(
    db_path,
):

    seed_previous_investigation(
        db_path
    )

    state = prepare(
        db_path
    )

    assert state.learning_plan.target_skill == (
        "sentence_comprehension"
    )

    assert state.learning_plan.selection_reason == (
        "unobserved_skill"
    )


def test_preparation_loads_previous_questions(
    db_path,
):

    question = seed_previous_investigation(
        db_path
    )

    state = prepare(
        db_path
    )

    assert (
        state.exploration_context[
            "has_exploration_history"
        ]
    )

    previous_questions = (
        state.exploration_context
        ["curiosity"]
        ["recent_selected_questions"]
    )

    assert question.question in previous_questions


def test_other_student_history_is_not_loaded(
    db_path,
):

    seed_previous_investigation(
        db_path,

        student_id=STUDENT_ID,
    )

    state = prepare(
        db_path,

        student_id=OTHER_STUDENT_ID,
    )

    vocabulary = (
        state.learning_memory_before
        ["dimensions"]["vocabulary"]
    )

    assert vocabulary["practice_responses"] == 0

    assert not (
        state.exploration_context[
            "has_exploration_history"
        ]
    )

    assert state.learning_plan.target_skill == (
        "vocabulary"
    )


def test_wrong_teacher_is_rejected(
    db_path,
):

    with pytest.raises(
        PermissionError,

        match="Classroom unavailable",
    ):

        prepare(
            db_path,

            teacher_id="unknown_teacher",
        )


def test_unknown_classroom_is_rejected(
    db_path,
):

    with pytest.raises(
        PermissionError,

        match="Classroom unavailable",
    ):

        prepare(
            db_path,

            classroom_id="unknown_classroom",
        )


def test_unenrolled_student_is_rejected(
    db_path,
):

    with pytest.raises(
        PermissionError,

        match="Student is not enrolled",
    ):

        prepare(
            db_path,

            student_id="unknown_student",
        )


def test_custom_activity_budget_is_preserved(
    db_path,
):

    state = prepare(
        db_path,

        max_activities=1,
    )

    assert state.learning_plan.max_activities == 1


def test_custom_eligible_skills_are_respected(
    db_path,
):

    state = prepare(
        db_path,

        eligible_skills=(
            "inferential_comprehension",
        ),
    )

    assert state.learning_plan.target_skill == (
        "inferential_comprehension"
    )


def test_invalid_activity_budget_is_rejected(
    db_path,
):

    with pytest.raises(ValueError):

        prepare(
            db_path,

            max_activities=4,
        )


def test_preparation_does_not_create_investigation(
    db_path,
):

    prepare(
        db_path
    )

    with database_connection(db_path) as db:

        count = db.execute(
            "SELECT COUNT(*) FROM investigations"
        ).fetchone()[0]

    assert count == 0


def test_preparation_does_not_create_observation(
    db_path,
):

    prepare(
        db_path
    )

    with database_connection(db_path) as db:

        count = db.execute(
            "SELECT COUNT(*) FROM observations"
        ).fetchone()[0]

    assert count == 0


def test_preparation_creates_unique_investigation_ids(
    db_path,
):

    first = prepare(
        db_path
    )

    second = prepare(
        db_path
    )

    assert (
        first.investigation_id
        != second.investigation_id
    )


def test_prepared_state_is_serializable(
    db_path,
):

    state = prepare(
        db_path
    )

    restored = (
        InvestigationState.model_validate_json(
            state.model_dump_json()
        )
    )

    assert restored == state

    assert restored.execution_trace == [
        "investigation_preparation",
    ]
