
from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    append_execution_trace,
)


FINISH_EXPLORING = "finish"


def require_continuation_state(
    state: InvestigationState,
):

    if state.is_terminal:

        raise ValueError(
            "Investigation is terminal"
        )

    if state.stage != "awaiting_continuation":

        raise ValueError(
            "Investigation is not awaiting continuation"
        )

    if state.prediction_reflection is None:

        raise ValueError(
            "Continuation requires reflection"
        )

    if state.continuation is None:

        raise ValueError(
            "Continuation suggestions are not prepared"
        )

    if state.continuation["student_decision"] is not None:

        raise ValueError(
            "Continuation decision already recorded"
        )


def get_continuation_view(
    state: InvestigationState,
) -> dict:

    require_continuation_state(
        state
    )

    options = [
        {
            "id": suggestion["id"],

            "text": suggestion["question"],
        }

        for suggestion in (
            state.continuation["suggestions"]
        )
    ]

    options.append({
        "id": FINISH_EXPLORING,

        "text": "Finish exploring for now",
    })

    return {
        "prompt": (
            "What would you like to discover next?"
        ),

        "options": options,
    }


def select_continuation(
    state: InvestigationState,
    *,
    selection_id: str,
) -> InvestigationState:

    require_continuation_state(
        state
    )

    selected = None

    if selection_id != FINISH_EXPLORING:

        matches = [
            suggestion

            for suggestion in (
                state.continuation["suggestions"]
            )

            if suggestion["id"] == selection_id
        ]

        if len(matches) != 1:

            raise ValueError(
                "Invalid continuation selection"
            )

        selected = matches[0]

    continuation = {
        **state.continuation,

        "selected_followup": selected,

        "student_decision": (
            "continue_later"

            if selected is not None

            else "finish_for_now"
        ),
    }

    return append_execution_trace(
        state,

        "student_continuation_selection",

        continuation=continuation,

        stage="mentoring",
    )
