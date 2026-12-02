
from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    append_execution_trace,
)


UNSURE_PREDICTION = "I'm not sure yet"


def get_question_options(
    state: InvestigationState,
) -> list[dict]:
    """Return available student question choices."""

    if state.stage != "awaiting_question":

        raise ValueError(
            "Investigation is not awaiting "
            "question selection"
        )

    if state.question_choices is None:

        raise ValueError(
            "No question choices available"
        )

    return [
        {
            "id": question.id,

            "text": question.question,
        }

        for question in (
            state.question_choices.questions
        )
    ]


def select_question(
    state: InvestigationState,
    *,
    question_id: str,
) -> InvestigationState:
    """Apply an explicit student question choice."""

    if state.is_terminal:

        raise ValueError(
            "Cannot select a question "
            "for a terminal investigation"
        )

    if state.stage != "awaiting_question":

        raise ValueError(
            "Investigation is not awaiting "
            "question selection"
        )

    if state.question_choices is None:

        raise ValueError(
            "No question choices available"
        )

    if state.question is not None:

        raise ValueError(
            "Question already selected"
        )

    matches = [
        question

        for question in (
            state.question_choices.questions
        )

        if question.id == question_id
    ]

    if len(matches) != 1:

        raise ValueError(
            "Invalid question selection"
        )

    return append_execution_trace(
        state,

        "student_question_selection",

        question=matches[0],

        stage="awaiting_prediction",
    )


def get_prediction_options(
    state: InvestigationState,
) -> list[dict]:
    """Return available prediction choices."""

    if state.stage != "awaiting_prediction":

        raise ValueError(
            "Investigation is not awaiting "
            "prediction selection"
        )

    if state.question is None:

        raise ValueError(
            "No selected question"
        )

    options = [
        {
            "id": f"prediction_{index}",

            "text": prediction,
        }

        for index, prediction in enumerate(
            state.question.prediction_options,

            start=1,
        )
    ]

    options.append(
        {
            "id": "unsure",

            "text": UNSURE_PREDICTION,
        }
    )

    return options


def select_prediction(
    state: InvestigationState,
    *,
    prediction_id: str,
) -> InvestigationState:
    """Apply an explicit student prediction choice."""

    if state.is_terminal:

        raise ValueError(
            "Cannot select a prediction "
            "for a terminal investigation"
        )

    if state.stage != "awaiting_prediction":

        raise ValueError(
            "Investigation is not awaiting "
            "prediction selection"
        )

    if state.question is None:

        raise ValueError(
            "No selected question"
        )

    if state.prediction is not None:

        raise ValueError(
            "Prediction already selected"
        )

    options = get_prediction_options(
        state
    )

    matches = [
        option

        for option in options

        if option["id"] == prediction_id
    ]

    if len(matches) != 1:

        raise ValueError(
            "Invalid prediction selection"
        )

    return append_execution_trace(
        state,

        "student_prediction_selection",

        prediction=matches[0]["text"],

        stage="researching",
    )
