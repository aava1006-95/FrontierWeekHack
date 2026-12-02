from api.orchestration.state_updates import (
    append_execution_trace,
)
from api.orchestration.state import (
    InvestigationState,
)


def require_teacher_review_state(
    state: InvestigationState,
):

    if state.is_terminal:

        raise ValueError(
            "Investigation is terminal"
        )

    if state.stage != "awaiting_teacher_review":

        raise ValueError(
            "Investigation is not awaiting teacher review"
        )

    if state.mentor_brief is None:

        raise ValueError(
            "No Mentor brief available"
        )

    if state.teacher_review_decision is not None:

        raise ValueError(
            "Teacher review already recorded"
        )

    return state.mentor_brief


def get_teacher_review_view(
    state: InvestigationState,
) -> dict:
    """Return the recommendation for teacher review."""

    brief = require_teacher_review_state(
        state
    )

    return {
        "investigation_id": (
            state.investigation_id
        ),

        "investigation_summary": (
            brief.investigation_summary
        ),

        "strengths": [
            {
                "skill": signal.skill,

                "summary": signal.summary,

                "confidence": signal.confidence,
            }

            for signal in brief.strengths
        ],

        "support_opportunities": [
            {
                "skill": signal.skill,

                "summary": signal.summary,

                "confidence": signal.confidence,
            }

            for signal in brief.support_opportunities
        ],

        "recommendation": (
            brief.recommendation.model_dump(
                mode="json"
            )
        ),

        "suggested_guidance": (
            brief.suggested_guidance
        ),

        "limitations": (
            list(brief.limitations)
        ),

        "requires_teacher_approval": True,
    }

def submit_teacher_review(
    state: InvestigationState,
    *,
    decision: str,
    edited_guidance: str | None = None,
) -> InvestigationState:
    """Record an explicit teacher review decision."""

    brief = require_teacher_review_state(
        state
    )

    accepted_guidance = None

    if decision == "approved":

        if edited_guidance is not None:

            raise ValueError(
                "Use edited decision for modified guidance"
            )

        accepted_guidance = (
            brief.suggested_guidance
        )

    elif decision == "edited":

        if edited_guidance is None:

            raise ValueError(
                "Edited guidance is required"
            )

        accepted_guidance = (
            edited_guidance.strip()
        )

        if not 5 <= len(
            accepted_guidance
        ) <= 500:

            raise ValueError(
                "Edited guidance must contain "
                "5-500 characters"
            )

    elif decision == "rejected":

        if edited_guidance is not None:

            raise ValueError(
                "Rejected review cannot accept guidance"
            )

    else:

        raise ValueError(
            "Invalid teacher review decision"
        )

    return append_execution_trace(
        state,

        "teacher_review",

        teacher_review_decision=decision,

        accepted_guidance=accepted_guidance,

        stage="completed",

        terminal_status="completed",
    )
