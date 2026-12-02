
import pytest

from api.schemas.sensemaking import (
    ActivitySpec,
    ActivitySubmission,
)

from api.storage.database import (
    database_connection,
)

from api.storage.learning_store import (
    LearningStore,
    DEMO_TEACHER_ID,
)

from api.storage.classroom_store import (
    ClassroomStore,
    DEMO_CLASSROOM_ID,
)

from test_sensemaking import make_activity


ALEX = "student_demo_001"
JORDAN = "student_demo_002"
SAM = "student_demo_003"


@pytest.fixture
def stores(tmp_path):

    path = tmp_path / "classroom.db"

    classroom = ClassroomStore(path)

    classroom.ensure_demo_classroom()

    learning = LearningStore(path)

    return classroom, learning


def get_profile(classroom):

    return classroom.get_classroom_profile(
        classroom_id=DEMO_CLASSROOM_ID,
        teacher_id=DEMO_TEACHER_ID,
    )


def record_response(
    learning,
    *,
    student_id,
    event_id,
    skill="vocabulary",
    selected="a",
    hint_used=False,
    independent=False,
):

    investigation_id = f"investigation_{event_id}"

    learning.start_investigation(
        investigation_id=investigation_id,
        student_id=student_id,
        question="How does plastic affect animals?",
        prediction="Animals might swallow plastic.",
        passage="Marine animals may eat plastic.",
    )

    data = make_activity(skill).model_dump()

    data["id"] = f"activity_{event_id}"

    data["investigation_id"] = investigation_id

    if independent:

        data.update({
            "type": "independent_exit",
            "support_mode": "independent",
            "learning_support": None,
            "hint": None,
        })

    activity = ActivitySpec.model_validate(data)

    learning.record_activity(
        event_id=event_id,
        activity=activity,
        submission=ActivitySubmission(
            activity_id=activity.id,
            selected_option_id=selected,
        ),
        hint_used=hint_used,
    )


def test_demo_classroom_has_five_students(stores):

    classroom, learning = stores

    profile = get_profile(classroom)

    assert profile["student_count"] == 5

    assert profile["students_with_observations"] == 0

    names = {
        student["display_name"]
        for student in profile["students"]
    }

    assert names == {
        "Alex",
        "Jordan",
        "Sam",
        "Taylor",
        "Morgan",
    }


def test_classroom_initialization_is_idempotent(stores):

    classroom, learning = stores

    classroom.ensure_demo_classroom()
    classroom.ensure_demo_classroom()

    profile = get_profile(classroom)

    assert profile["student_count"] == 5

    with database_connection(classroom.db_path) as db:

        count = db.execute(
            "SELECT COUNT(*) FROM class_enrollments"
        ).fetchone()[0]

    assert count == 5


def test_unobserved_dimensions_are_preserved(stores):

    classroom, learning = stores

    profile = get_profile(classroom)

    assert len(profile["dimensions"]) == 5

    for dimension in profile["dimensions"].values():

        assert dimension["enrolled_students"] == 5

        assert dimension["students_observed"] == 0

        assert dimension["students_unobserved"] == 5

        assert dimension["practice_attempts"] == 0

        assert dimension["independent_attempts"] == 0


def test_individual_learning_is_isolated(stores):

    classroom, learning = stores

    record_response(
        learning,
        student_id=ALEX,
        event_id="event_001",
    )

    alex = learning.get_learning_profile(ALEX)

    jordan = learning.get_learning_profile(JORDAN)

    assert alex["dimensions"]["vocabulary"][
        "total_observations"
    ] == 1

    assert jordan["dimensions"]["vocabulary"][
        "total_observations"
    ] == 0


def test_classroom_aggregates_multiple_students(stores):

    classroom, learning = stores

    record_response(
        learning,
        student_id=ALEX,
        event_id="event_001",
        selected="a",
    )

    record_response(
        learning,
        student_id=JORDAN,
        event_id="event_002",
        selected="b",
        hint_used=True,
    )

    record_response(
        learning,
        student_id=SAM,
        event_id="event_003",
        selected="a",
    )

    profile = get_profile(classroom)

    vocabulary = profile["dimensions"]["vocabulary"]

    assert profile["students_with_observations"] == 3

    assert vocabulary["total_observations"] == 3

    assert vocabulary["practice_attempts"] == 3

    assert vocabulary["practice_correct"] == 2

    assert vocabulary["hints_used"] == 1

    assert vocabulary["students_observed"] == 3

    assert vocabulary["students_unobserved"] == 2

    assert profile["totals"]["total_observations"] == 3


def test_response_volume_is_not_student_coverage(stores):

    classroom, learning = stores

    for index in range(5):

        record_response(
            learning,
            student_id=ALEX,
            event_id=f"alex_event_{index}",
        )

    profile = get_profile(classroom)

    vocabulary = profile["dimensions"]["vocabulary"]

    assert vocabulary["practice_attempts"] == 5

    assert vocabulary["students_observed"] == 1

    assert vocabulary["students_unobserved"] == 4

    assert profile["students_with_observations"] == 1


def test_independent_checks_remain_separate(stores):

    classroom, learning = stores

    record_response(
        learning,
        student_id=ALEX,
        event_id="practice_001",
        hint_used=True,
    )

    record_response(
        learning,
        student_id=JORDAN,
        event_id="independent_001",
        independent=True,
    )

    vocabulary = get_profile(
        classroom
    )["dimensions"]["vocabulary"]

    assert vocabulary["practice_attempts"] == 1

    assert vocabulary["practice_correct"] == 1

    assert vocabulary["independent_attempts"] == 1

    assert vocabulary["independent_correct"] == 1

    assert vocabulary["students_with_practice"] == 1

    assert vocabulary[
        "students_with_independent_checks"
    ] == 1


def test_unenrolled_student_is_excluded(stores):

    classroom, learning = stores

    with database_connection(classroom.db_path) as db:

        db.execute(
            """
            INSERT INTO students (
                student_id,
                display_name
            )
            VALUES (?, ?)
            """,
            ("outside_student", "Outside Student"),
        )

    record_response(
        learning,
        student_id="outside_student",
        event_id="outside_event",
    )

    profile = get_profile(classroom)

    assert profile["student_count"] == 5

    assert profile["totals"]["total_observations"] == 0


def test_other_teacher_cannot_read_classroom(stores):

    classroom, learning = stores

    with database_connection(classroom.db_path) as db:

        db.execute(
            """
            INSERT INTO teachers (
                teacher_id,
                display_name
            )
            VALUES (?, ?)
            """,
            ("other_teacher", "Other Teacher"),
        )

    with pytest.raises(PermissionError):

        classroom.get_classroom_profile(
            classroom_id=DEMO_CLASSROOM_ID,
            teacher_id="other_teacher",
        )

    with pytest.raises(PermissionError):

        classroom.list_students(
            classroom_id=DEMO_CLASSROOM_ID,
            teacher_id="other_teacher",
        )


def test_classroom_memory_survives_reopening(stores):

    classroom, learning = stores

    record_response(
        learning,
        student_id=ALEX,
        event_id="event_001",
    )

    reopened = ClassroomStore(classroom.db_path)

    reopened.ensure_demo_classroom()

    profile = get_profile(reopened)

    assert profile["student_count"] == 5

    assert profile["totals"]["total_observations"] == 1


def test_empty_classroom_has_five_dimensions(stores):

    classroom, learning = stores

    with database_connection(classroom.db_path) as db:

        db.execute(
            """
            INSERT INTO classrooms (
                classroom_id,
                teacher_id,
                display_name,
                grade_level
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                "empty_classroom",
                DEMO_TEACHER_ID,
                "Empty Classroom",
                7,
            ),
        )

    profile = classroom.get_classroom_profile(
        classroom_id="empty_classroom",
        teacher_id=DEMO_TEACHER_ID,
    )

    assert profile["student_count"] == 0

    assert len(profile["dimensions"]) == 5

    assert profile["totals"]["total_observations"] == 0
