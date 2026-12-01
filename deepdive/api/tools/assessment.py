
from api.schemas.sensemaking import (
    ActivitySpec,
    ActivitySubmission,
    Observation,
    SensemakingResult,
)


def evaluate_activity(
    activity: ActivitySpec,
    submission: ActivitySubmission,
    *,
    hint_used: bool = False,
    first_attempt: bool = True,
) -> SensemakingResult:
    """Evaluate a student response using the answer key."""

    if submission.activity_id != activity.id:
        raise ValueError("Activity ID mismatch")

    option_ids = {
        option.id for option in activity.options
    }

    selected = submission.selected_option_id

    if selected not in option_ids:
        raise ValueError("Invalid answer option")

    if activity.type == "independent_exit" and hint_used:
        raise ValueError(
            "Hints are not allowed during independent exit"
        )

    correct = selected == activity.answer_key

    support_hypothesis = None

    if correct:

        if activity.type == "independent_exit":
            next_action = "finish"

        elif hint_used or not first_attempt:
            next_action = "retry_activity"

        else:
            next_action = "verify_claim"

    elif activity.skill == "vocabulary":

        support_hypothesis = (
            "Possible difficulty understanding "
            "vocabulary in context."
        )

        next_action = "scaffold_vocab"

    elif activity.skill == "sentence_comprehension":

        support_hypothesis = (
            "Possible difficulty interpreting "
            "relationships within a sentence."
        )

        next_action = "scaffold_sentence"

    else:

        support_hypothesis = (
            "An additional evidence reasoning "
            "check may be helpful."
        )

        next_action = "retry_activity"

    observation = Observation(
        activity_id=activity.id,
        skill=activity.skill,
        result="correct" if correct else "incorrect",
        hint_used=hint_used,
        first_attempt=first_attempt,
        support_hypothesis=support_hypothesis,
        evidence_ids=activity.evidence_ids,
    )

    return SensemakingResult(
        observation=observation,
        feedback=activity.feedback_by_option[selected],
        next_action=next_action,
    )
