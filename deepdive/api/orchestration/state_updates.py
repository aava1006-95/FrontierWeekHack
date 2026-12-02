
from api.orchestration.state import (
    InvestigationState,
)


IMMUTABLE_FIELDS = frozenset({
    "state_version",
    "investigation_id",
    "student_id",
    "classroom_id",
    "teacher_id",
    "passage_id",
    "passage",
    "objective_id",
    "curriculum_objective",
})


def update_state(
    state: InvestigationState,
    **changes,
) -> InvestigationState:

    if state.is_terminal:

        raise ValueError(
            "Cannot update terminal investigation"
        )

    payload = state.model_dump(
        mode="python"
    )

    for field in changes:

        if field in IMMUTABLE_FIELDS:

            if changes[field] != payload[field]:

                raise ValueError(
                    f"Cannot change immutable field: {field}"
                )

    payload.update(changes)

    return InvestigationState.model_validate(
        payload
    )


def append_execution_trace(
    state: InvestigationState,
    executor_id: str,
    **changes,
) -> InvestigationState:

    if not executor_id.strip():

        raise ValueError(
            "Executor ID cannot be blank"
        )

    return update_state(
        state,

        execution_trace=[
            *state.execution_trace,
            executor_id,
        ],

        **changes,
    )
