
import asyncio

from unittest.mock import Mock

import pytest

from test_curiosity_executor import (
    make_prepared_state,
    make_questions,
)

from api.orchestration.executors.curiosity import (
    execute_curiosity,
)

from api.orchestration.student_interactions import (
    get_question_options,
    select_question,
    get_prediction_options,
    select_prediction,
    UNSURE_PREDICTION,
)

from api.orchestration.state_updates import (
    update_state,
)


def make_question_state():

    return asyncio.run(
        execute_curiosity(
            make_prepared_state(),

            question_generator=Mock(
                return_value=make_questions()
            ),
        )
    )


def make_prediction_state():

    return select_question(
        make_question_state(),

        question_id="question_1",
    )


def test_question_options_are_student_facing():

    state = make_question_state()

    options = get_question_options(
        state
    )

    assert len(options) == 3

    for option in options:

        assert set(option) == {
            "id",
            "text",
        }


def test_select_question():

    state = make_question_state()

    result = select_question(
        state,

        question_id="question_2",
    )

    assert result.question.id == (
        "question_2"
    )

    assert result.stage == (
        "awaiting_prediction"
    )

    assert result.prediction is None


def test_question_selection_preserves_original_state():

    state = make_question_state()

    select_question(
        state,

        question_id="question_1",
    )

    assert state.question is None

    assert state.stage == (
        "awaiting_question"
    )


def test_question_selection_preserves_identity():

    state = make_question_state()

    result = select_question(
        state,

        question_id="question_1",
    )

    assert (
        result.student_id
        == state.student_id
    )

    assert (
        result.investigation_id
        == state.investigation_id
    )


def test_unknown_question_is_rejected():

    with pytest.raises(
        ValueError,

        match="Invalid question selection",
    ):

        select_question(
            make_question_state(),

            question_id="unknown",
        )


def test_question_selection_requires_correct_stage():

    with pytest.raises(
        ValueError,

        match="not awaiting question",
    ):

        select_question(
            make_prepared_state(),

            question_id="question_1",
        )


def test_cannot_select_question_twice():

    state = make_prediction_state()

    with pytest.raises(
        ValueError,

        match="not awaiting question",
    ):

        select_question(
            state,

            question_id="question_2",
        )


def test_question_options_require_choices():

    state = update_state(
        make_prepared_state(),

        stage="awaiting_question",
    )

    with pytest.raises(
        ValueError,

        match="No question choices",
    ):

        get_question_options(state)


def test_prediction_options_include_uncertainty():

    state = make_prediction_state()

    options = get_prediction_options(
        state
    )

    assert len(options) == 4

    assert options[-1] == {
        "id": "unsure",

        "text": UNSURE_PREDICTION,
    }


def test_select_prediction():

    state = make_prediction_state()

    result = select_prediction(
        state,

        prediction_id="prediction_2",
    )

    assert result.prediction == (
        state.question.prediction_options[1]
    )

    assert result.stage == "researching"

    assert result.evidence is None


def test_unsure_prediction_is_supported():

    result = select_prediction(
        make_prediction_state(),

        prediction_id="unsure",
    )

    assert result.prediction == (
        UNSURE_PREDICTION
    )

    assert result.stage == "researching"


def test_unknown_prediction_is_rejected():

    with pytest.raises(
        ValueError,

        match="Invalid prediction selection",
    ):

        select_prediction(
            make_prediction_state(),

            prediction_id="unknown",
        )


def test_prediction_requires_correct_stage():

    with pytest.raises(
        ValueError,

        match="not awaiting prediction",
    ):

        select_prediction(
            make_question_state(),

            prediction_id="prediction_1",
        )


def test_prediction_selection_preserves_original():

    state = make_prediction_state()

    select_prediction(
        state,

        prediction_id="prediction_1",
    )

    assert state.prediction is None

    assert state.stage == (
        "awaiting_prediction"
    )


def test_cannot_select_prediction_twice():

    state = select_prediction(
        make_prediction_state(),

        prediction_id="prediction_1",
    )

    with pytest.raises(
        ValueError,

        match="not awaiting prediction",
    ):

        select_prediction(
            state,

            prediction_id="prediction_2",
        )


def test_complete_student_interaction_trace():

    state = make_question_state()

    state = select_question(
        state,

        question_id="question_1",
    )

    state = select_prediction(
        state,

        prediction_id="prediction_1",
    )

    assert state.execution_trace == [
        "curiosity",
        "student_question_selection",
        "student_prediction_selection",
    ]

    assert state.stage == "researching"


def test_terminal_investigation_rejects_question():

    state = update_state(
        make_question_state(),

        stage="incomplete",

        terminal_status="incomplete",

        stop_reason="synthetic_test",
    )

    with pytest.raises(
        ValueError,

        match="terminal investigation",
    ):

        select_question(
            state,

            question_id="question_1",
        )


def test_terminal_investigation_rejects_prediction():

    state = update_state(
        make_prediction_state(),

        stage="incomplete",

        terminal_status="incomplete",

        stop_reason="synthetic_test",
    )

    with pytest.raises(
        ValueError,

        match="terminal investigation",
    ):

        select_prediction(
            state,

            prediction_id="prediction_1",
        )
