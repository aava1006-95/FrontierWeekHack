
from api.schemas.planning import LearningPlan

from api.schemas.probe import ProbePlan

from api.schemas.sensemaking import Observation

from api.planning.instructional_contracts import (
    get_instructional_contract,
)


MAX_PROBE_ACTIVITIES = 3


def build_initial_probe(
    learning_plan: LearningPlan,
):

    learning_plan = LearningPlan.model_validate(
        learning_plan
    )

    contract = get_instructional_contract(
        learning_plan.target_skill
    )

    return ProbePlan(
        target_skill=contract.skill,

        stage="initial_probe",

        selection_reason=(
            "initial_learning_target"
        ),

        previous_activity_id=None,

        support_mode="standard",

        support_strategy=None,

        instructional_contract=contract,

        activity_goal=contract.learning_goal,

        requires_new_material=False,

        allows_hint=True,

        allows_learning_support=True,

        observation_boundary=(
            contract.observation_boundary
        ),
    )


def select_next_probe(
    *,
    previous_probe: ProbePlan,
    observation: Observation,
    completed_activities: int,
    max_activities: int = MAX_PROBE_ACTIVITIES,
):
    """
    Select one bounded instructional follow-up.

    A response is an observation, not a diagnosis.

    Transfer checks require separate unfamiliar
    material and activity validation before delivery.
    """

    previous_probe = ProbePlan.model_validate(
        previous_probe
    )

    observation = Observation.model_validate(
        observation
    )

    if not (
        1 <= max_activities <= MAX_PROBE_ACTIVITIES
    ):

        raise ValueError(
            "Invalid probe activity budget"
        )

    if not (
        1 <= completed_activities <= max_activities
    ):

        raise ValueError(
            "Invalid completed activity count"
        )

    if (
        observation.skill
        != previous_probe.target_skill
    ):

        raise ValueError(
            "Observation skill does not match probe"
        )

    if not observation.activity_id.strip():

        raise ValueError(
            "Observation requires an activity ID"
        )

    if (
        observation.activity_id
        == previous_probe.previous_activity_id
    ):

        raise ValueError(
            "Probe cannot reuse the previous "
            "activity observation"
        )

    if (
        observation.hint_used
        and not previous_probe.allows_hint
    ):

        raise ValueError(
            "Observation contradicts probe "
            "hint permissions"
        )

    if not observation.first_attempt:

        raise ValueError(
            "Probe routing requires a first-attempt "
            "observation"
        )

    if completed_activities >= max_activities:

        return None

    if previous_probe.stage == "transfer_check":

        return None

    contract = (
        previous_probe.instructional_contract
    )

    if (
        observation.result == "correct"
        and not observation.hint_used
    ):

        return ProbePlan(
            target_skill=contract.skill,

            stage="transfer_check",

            selection_reason=(
                "correct_without_hint"
            ),

            previous_activity_id=(
                observation.activity_id
            ),

            support_mode="independent",

            support_strategy=None,

            instructional_contract=contract,

            activity_goal=(
                "Apply the same literacy operation "
                "to unfamiliar material without "
                "additional instructional support "
                "or hints."
            ),

            requires_new_material=True,

            allows_hint=False,

            allows_learning_support=False,

            observation_boundary=(
                "The response describes an "
                "unhinted answer selection on "
                "unfamiliar application material. "
                "It does not establish mastery "
                "or independent written production."
            ),
        )

    # Allow at most one targeted scaffold
    # in this initial instructional sequence.

    if previous_probe.stage == "scaffolded_application":

        return None

    if observation.result == "incorrect":

        selection_reason = "incorrect_response"

    elif observation.result == "uncertain":

        selection_reason = "uncertain_response"

    else:

        selection_reason = (
            "hint_supported_response"
        )

    return ProbePlan(
        target_skill=contract.skill,

        stage="scaffolded_application",

        selection_reason=selection_reason,

        previous_activity_id=(
            observation.activity_id
        ),

        support_mode="targeted",

        support_strategy=(
            contract.support_strategy
        ),

        instructional_contract=contract,

        activity_goal=(
            "Provide focused teaching for the "
            "same literacy operation, then offer "
            "a different application opportunity "
            "without assuming a specific "
            "learning difficulty."
        ),

        requires_new_material=True,

        allows_hint=True,

        allows_learning_support=True,

        observation_boundary=(
            contract.observation_boundary
        ),
    )
