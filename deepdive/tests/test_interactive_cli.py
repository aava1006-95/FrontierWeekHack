
import asyncio

from types import SimpleNamespace
from unittest.mock import AsyncMock

from api.workflows.interactive_cli import (
    choose_option,
    collect_response,
    run_session,
)

from api.orchestration.interaction_requests import (
    QuestionSelectionRequest,
    ActivityInteractionRequest,
    TeacherReviewRequest,
)


def mock_inputs(
    monkeypatch,
    values,
):

    iterator = iter(values)

    monkeypatch.setattr(
        "builtins.input",

        lambda prompt="": next(iterator),
    )


def make_activity_request(
    *,
    hint_available=True,
    hint_used=False,
):

    return ActivityInteractionRequest(
        investigation_id="investigation_test",

        activity={
            "activity_id": "activity_test",

            "material": (
                "Birds travel during winter."
            ),

            "learning_support": None,

            "prompt": (
                "What does travel mean?"
            ),

            "options": [
                {
                    "id": "a",

                    "text": "Move between places.",
                },

                {
                    "id": "b",

                    "text": "Stay still.",
                },
            ],

            "hint_available": hint_available,

            "hint_used": hint_used,

            "hint": (
                "Think about movement."

                if hint_used

                else None
            ),
        },
    )


def make_teacher_request():

    return TeacherReviewRequest(
        investigation_id="investigation_test",

        review={
            "investigation_summary": (
                "The student explored plastic pollution."
            ),

            "strengths": [],

            "support_opportunities": [],

            "recommendation": {
                "strategy": (
                    "Practice contextual vocabulary."
                ),

                "suggested_activity": (
                    "Use an unfamiliar reading example."
                ),

                "rationale": (
                    "Collect additional observations."
                ),
            },

            "suggested_guidance": (
                "Continue vocabulary practice."
            ),

            "limitations": [
                "Responses do not establish mastery.",
            ],

            "requires_teacher_approval": True,
        },
    )


def test_menu_returns_option_id(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,
        ["2"],
    )

    result = choose_option([
        {
            "id": "first",
            "text": "First option",
        },

        {
            "id": "second",
            "text": "Second option",
        },
    ])

    assert result == "second"


def test_menu_recovers_invalid_input(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,
        ["unknown", "0", "8", "1"],
    )

    result = choose_option([
        {
            "id": "first",
            "text": "First option",
        },
    ])

    assert result == "first"


def test_menu_allows_save_and_exit(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,
        ["q"],
    )

    result = choose_option([])

    assert result is None


def test_question_selection_returns_question_id(
    monkeypatch,
):

    request = QuestionSelectionRequest(
        investigation_id="investigation_test",

        options=[
            {
                "id": "question_1",

                "text": "How does plastic reach oceans?",
            },
        ],
    )

    mock_inputs(
        monkeypatch,
        ["1"],
    )

    assert collect_response(request) == (
        "question_1"
    )


def test_activity_answer_creates_structured_response(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,
        ["1"],
    )

    response = collect_response(
        make_activity_request()
    )

    assert response.activity_id == (
        "activity_test"
    )

    assert response.action == (
        "submit_response"
    )

    assert response.selected_option_id == "a"


def test_hint_creates_structured_response(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,
        ["h"],
    )

    response = collect_response(
        make_activity_request()
    )

    assert response.action == "request_hint"

    assert response.selected_option_id is None


def test_independent_activity_disallows_hint(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,
        ["h", "1"],
    )

    response = collect_response(
        make_activity_request(
            hint_available=False,
        )
    )

    assert response.action == (
        "submit_response"
    )


def test_teacher_can_approve(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,
        ["1"],
    )

    response = collect_response(
        make_teacher_request(),

        teacher_review=True,
    )

    assert response.decision == "approved"


def test_teacher_can_edit(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,

        [
            "2",

            "Use varied environmental examples.",
        ],
    )

    response = collect_response(
        make_teacher_request(),

        teacher_review=True,
    )

    assert response.decision == "edited"

    assert response.edited_guidance == (
        "Use varied environmental examples."
    )


def test_teacher_can_reject(
    monkeypatch,
):

    mock_inputs(
        monkeypatch,
        ["3"],
    )

    response = collect_response(
        make_teacher_request(),

        teacher_review=True,
    )

    assert response.decision == "rejected"


def test_student_mode_does_not_submit_teacher_review(
    capsys,
):

    session = SimpleNamespace(
        investigation_id="investigation_test",

        is_complete=False,

        pending_request=SimpleNamespace(
            data=make_teacher_request(),

            request_id="request_test",
        ),

        respond=AsyncMock(),
    )

    asyncio.run(
        run_session(
            session,

            teacher_review=False,
        )
    )

    session.respond.assert_not_awaited()

    output = capsys.readouterr().out

    assert "--teacher-review" in output

    assert "discovery journey" in output.lower()


def test_teacher_mode_does_not_answer_student_question(
    capsys,
):

    request = QuestionSelectionRequest(
        investigation_id="investigation_test",

        options=[
            {
                "id": "question_1",

                "text": "How does plastic reach oceans?",
            },
        ],
    )

    session = SimpleNamespace(
        investigation_id="investigation_test",

        is_complete=False,

        pending_request=SimpleNamespace(
            data=request,

            request_id="request_test",
        ),

        respond=AsyncMock(),
    )

    asyncio.run(
        run_session(
            session,

            teacher_review=True,
        )
    )

    session.respond.assert_not_awaited()

    output = capsys.readouterr().out

    assert (
        "Teacher review is not available"
        in output
    )
