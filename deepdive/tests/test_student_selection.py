
import pytest

from unittest.mock import patch

from api.storage.classroom_store import ClassroomStore

from api.workflows.student_selection import (
    select_demo_student,
)


@pytest.fixture
def classroom(tmp_path):

    store = ClassroomStore(
        tmp_path / "selection.db"
    )

    store.ensure_demo_classroom()

    return store


def test_select_jordan(classroom):

    with patch(
        "builtins.input",
        return_value="2",
    ):

        student_id = select_demo_student(
            classroom
        )

    assert student_id == "student_demo_002"


def test_invalid_selection_then_valid(classroom):

    with patch(
        "builtins.input",
        side_effect=["9", "0", "abc", "2"],
    ):

        student_id = select_demo_student(
            classroom
        )

    assert student_id == "student_demo_002"


def test_select_last_student(classroom):

    with patch(
        "builtins.input",
        return_value="5",
    ):

        student_id = select_demo_student(
            classroom
        )

    assert student_id == "student_demo_005"


def test_empty_classroom_is_rejected(classroom):

    with patch.object(
        classroom,
        "list_students",
        return_value=[],
    ):

        with pytest.raises(
            RuntimeError,
            match="No students enrolled",
        ):

            select_demo_student(classroom)
