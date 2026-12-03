
from api.orchestration.state import (
    InvestigationState,
    LearningEvent,
)

from api.orchestration.state_updates import (
    append_execution_trace,
    update_state,
)

from api.orchestration.executors.sensemaking import (
    resolve_next_probe,
)

from api.schemas.sensemaking import (
    ActivitySubmission,
)

from api.planning.activity_presentation import presentation_metadata

from api.tools.assessment import (
    evaluate_activity,
)


def require_pending_activity(
    state: InvestigationState,
):
    """Validate the student interaction boundary."""

    if state.is_terminal:

        raise ValueError(
            "Investigation is terminal"
        )

    if state.stage != "awaiting_activity_response":

        raise ValueError(
            "Investigation is not awaiting an activity response"
        )

    if state.pending_activity is None:

        raise ValueError(
            "No pending activity"
        )

    if state.active_probe is None:

        raise ValueError(
            "No active instructional probe"
        )

    return state.pending_activity


def get_activity_view(
    state: InvestigationState,
) -> dict:
    """Return student-facing activity content only."""

    activity = require_pending_activity(
        state
    )

    material = None

    if activity.design is not None:

        material = (
            activity.design.material.text
        )

    return {
        "activity_id": activity.id,

        "presentation": presentation_metadata(activity),

        "material": material,

        "learning_support": (
            activity.learning_support
        ),

        "prompt": activity.prompt,

        "options": [
            {
                "id": option.id,

                "text": option.text,
            }

            for option in activity.options
        ],

        "hint_available": (
            state.active_probe.allows_hint
            and activity.hint is not None
        ),

        "hint_used": (
            state.pending_hint_used
        ),

        "hint": (
            activity.hint

            if state.pending_hint_used

            else None
        ),
    }


def request_activity_hint(
    state: InvestigationState,
    *,
    activity_id: str,
) -> InvestigationState:
    """Reveal and record a permitted hint."""

    activity = require_pending_activity(
        state
    )

    if activity.id != activity_id:

        raise ValueError(
            "Activity ID mismatch"
        )

    if (
        not state.active_probe.allows_hint

        or activity.hint is None
    ):

        raise ValueError(
            "Hints are not available"
        )

    if state.pending_hint_used:

        # Reopening an existing hint does not
        # create another instructional event.

        return state

    return append_execution_trace(
        state,

        "student_hint_requested",

        pending_hint_used=True,
    )


def submit_activity_response(
    state: InvestigationState,
    *,
    activity_id: str,
    selected_option_id: str,
) -> InvestigationState:
    """Evaluate a response and route the investigation."""

    activity = require_pending_activity(
        state
    )

    if activity.id != activity_id:

        raise ValueError(
            "Activity ID mismatch"
        )

    submission = ActivitySubmission(
        activity_id=activity_id,

        selected_option_id=(
            selected_option_id
        ),
    )

    assessment = evaluate_activity(
        activity,

        submission,

        hint_used=state.pending_hint_used,

        first_attempt=True,
    )

    completed_event = LearningEvent(
        probe_plan=state.active_probe,

        activity=activity,

        submission=submission,

        assessment=assessment,
    )

    updated_state = append_execution_trace(
        state,

        "student_activity_response",

        learning_events=[
            *state.learning_events,

            completed_event,
        ],

        active_probe=None,

        pending_activity=None,

        pending_hint_used=False,

        stage="learning",
    )

    next_probe = resolve_next_probe(
        updated_state
    )

    if next_probe is not None:

        return updated_state

    if (
        completed_event.probe_plan.stage
        == "transfer_check"
    ):

        stop_reason = (
            "transfer_check_completed"
        )

    elif (
        updated_state.completed_activities

        >= updated_state.learning_plan.max_activities
    ):

        stop_reason = "activity_limit"

    else:

        stop_reason = (
            "scaffold_sequence_completed"
        )

    return update_state(
        updated_state,

        stage="awaiting_reflection",

        stop_reason=stop_reason,
    )
