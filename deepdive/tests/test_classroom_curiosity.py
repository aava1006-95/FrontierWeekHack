
import pytest

from api.storage.classroom_store import (
    ClassroomStore,
    DEMO_CLASSROOM_ID,
)

from api.storage.learning_store import (
    DEMO_TEACHER_ID,
)

from api.storage.database import (
    database_connection,
)

from api.storage.classroom_curiosity import (
    ClassroomCuriosityStore,
)


ALEX = "student_demo_001"


@pytest.fixture
def stores(tmp_path):

    path = tmp_path / "classroom_curiosity.db"

    classroom = ClassroomStore(path)

    classroom.ensure_demo_classroom()

    return (
        classroom.learning,
        ClassroomCuriosityStore(path),
    )


def create_question(
    learning,
    *,
    investigation_id="test_001",
    student_id=ALEX,
    classroom_id=DEMO_CLASSROOM_ID,
):

    return learning.start_investigation(
        investigation_id=investigation_id,

        student_id=student_id,

        question="Why do marine animals eat plastic?",

        prediction="Private synthetic prediction.",

        passage="Synthetic learning passage.",

        classroom_id=classroom_id,
    )


def get_summary(curiosity):

    return curiosity.get_summary(
        classroom_id=DEMO_CLASSROOM_ID,

        teacher_id=DEMO_TEACHER_ID,
    )


def test_question_automatically_visible(stores):

    learning, curiosity = stores

    create_question(learning)

    summary = get_summary(curiosity)

    assert summary["summary"]["total_questions"] == 1

    assert summary["questions"][0][
        "visibility"
    ] == "assigned_teacher"

    with database_connection(learning.db_path) as db:

        shared = db.execute(
            """
            SELECT question_shared

            FROM investigations

            WHERE investigation_id = ?
            """,
            ("test_001",),
        ).fetchone()[0]

    assert shared == 0


def test_historical_question_not_exposed(stores):

    learning, curiosity = stores

    create_question(
        learning,
        classroom_id=None,
    )

    summary = get_summary(curiosity)

    assert summary["summary"]["total_questions"] == 0


def test_unauthorized_teacher_rejected(stores):

    learning, curiosity = stores

    create_question(learning)

    with pytest.raises(PermissionError):

        curiosity.get_summary(
            classroom_id=DEMO_CLASSROOM_ID,

            teacher_id="unknown_teacher",
        )


def test_unenrolled_student_rejected(stores):

    learning, curiosity = stores

    with database_connection(learning.db_path) as db:

        db.execute(
            """
            INSERT INTO students (
                student_id,
                display_name
            )

            VALUES (?, ?)
            """,
            (
                "outside_student",
                "Outside Student",
            ),
        )

    with pytest.raises(PermissionError):

        create_question(
            learning,

            student_id="outside_student",
        )

    with database_connection(learning.db_path) as db:

        count = db.execute(
            """
            SELECT COUNT(*)

            FROM investigations

            WHERE student_id = ?
            """,
            ("outside_student",),
        ).fetchone()[0]

    assert count == 0


def test_classroom_attribution_is_idempotent(stores):

    learning, curiosity = stores

    create_question(learning)

    create_question(learning)

    summary = get_summary(curiosity)

    assert summary["summary"]["total_questions"] == 1


def test_other_classroom_question_is_excluded(stores):

    learning, curiosity = stores

    with database_connection(learning.db_path) as db:

        db.execute(
            """
            INSERT INTO teachers (
                teacher_id,
                display_name
            )

            VALUES (?, ?)
            """,
            (
                "teacher_other",
                "Other Teacher",
            ),
        )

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
                "classroom_other",
                "teacher_other",
                "Other Classroom",
                7,
            ),
        )

        db.execute(
            """
            INSERT INTO class_enrollments (
                classroom_id,
                student_id
            )

            VALUES (?, ?)
            """,
            (
                "classroom_other",
                ALEX,
            ),
        )

    create_question(
        learning,

        investigation_id="other_investigation",

        classroom_id="classroom_other",
    )

    assert get_summary(
        curiosity
    )["summary"]["total_questions"] == 0

    other = curiosity.get_summary(
        classroom_id="classroom_other",

        teacher_id="teacher_other",
    )

    assert other["summary"]["total_questions"] == 1


def test_historical_attribution_cannot_be_rewritten(stores):

    learning, curiosity = stores

    create_question(
        learning,

        classroom_id=None,
    )

    with pytest.raises(
        ValueError,

        match="different classroom attribution",
    ):

        create_question(
            learning,

            classroom_id=DEMO_CLASSROOM_ID,
        )

    assert get_summary(
        curiosity
    )["summary"]["total_questions"] == 0


def test_prediction_not_exposed_in_summary(stores):

    learning, curiosity = stores

    create_question(learning)

    question = get_summary(
        curiosity
    )["questions"][0]

    assert "prediction" not in question

    assert (
        "Private synthetic prediction."
        not in str(get_summary(curiosity))
    )
