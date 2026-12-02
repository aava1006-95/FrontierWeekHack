
from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    append_execution_trace,
)

from api.planning.reflection import (
    build_prediction_reflection,
    build_research_gap_context,
)

from api.workflows.prediction_reflection import (
    REFLECTION_OPTIONS,
)


def require_reflection_state(
    state: InvestigationState,
):

    if state.is_terminal:

        raise ValueError(
            "Investigation is terminal"
        )

    if state.stage != "awaiting_reflection":

        raise ValueError(
            "Investigation is not awaiting reflection"
        )

    if state.prediction is None:

        raise ValueError(
            "Reflection requires original prediction"
        )

    if (
        state.evidence is None
        or state.evidence.status == "blocked"
        or not state.evidence.cards
    ):

        raise ValueError(
            "Reflection requires available evidence"
        )

    if not state.learning_events:

        raise ValueError(
            "Reflection requires completed learning activities"
        )

    if state.prediction_reflection is not None:

        raise ValueError(
            "Reflection already recorded"
        )


def get_reflection_view(
    state: InvestigationState,
) -> dict:

    require_reflection_state(state)

    gap_context = build_research_gap_context(
        state.evidence
    )

    return {
        "original_prediction": state.prediction,

        "prompt": "Did your idea change?",

        "options": [
            {
                "id": choice,

                "text": label,
            }

            for choice, label in (
                REFLECTION_OPTIONS.values()
            )
        ],

        "more_to_discover": (
            gap_context["research_coverage"]
            == "open_questions_remain"
        ),
    }


def submit_reflection(
    state: InvestigationState,
    *,
    reflection_choice: str,
) -> InvestigationState:

    require_reflection_state(state)

    allowed_choices = {
        choice

        for choice, _ in (
            REFLECTION_OPTIONS.values()
        )
    }

    if reflection_choice not in allowed_choices:

        raise ValueError(
            "Invalid reflection choice"
        )

    reflection = build_prediction_reflection(
        investigation_id=(
            state.investigation_id
        ),

        original_prediction=state.prediction,

        reflection_choice=reflection_choice,

        selected_evidence_id=None,

        evidence=state.evidence,
    )

    return append_execution_trace(
        state,

        "student_reflection",

        prediction_reflection=reflection,

        stage="awaiting_continuation",
    )
