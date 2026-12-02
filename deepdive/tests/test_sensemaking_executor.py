
import asyncio

from typing import Never

from unittest.mock import Mock, patch

import pytest

from agent_framework import (
    Executor,
    WorkflowBuilder,
    WorkflowContext,
    handler,
)

from api.schemas.sensemaking import (
    ActivitySpec,
    ActivitySubmission,
)

from api.tools.assessment import (
    evaluate_activity,
)

from api.orchestration.state import (
    InvestigationState,
    LearningEvent,
)

from api.orchestration.state_updates import (
    update_state,
)

from api.orchestration.executors.sensemaking import (
    execute_sensemaking,
    resolve_next_probe,
    build_support_focus,
    SensemakingExecutor,
)

from test_research_executor import (
    run_research,
    make_research_evidence,
)


def make_learning_state():

    return run_research()


def make_initial_activity(
    state=None,
):

    if state is None:

        state = make_learning_state()

    return ActivitySpec.model_validate({
        "id": "activity_initial",

        "investigation_id": (
            state.investigation_id
        ),

        "skill": "vocabulary",

        "type": "select",

        "prompt": (
            "What does travel mean "
            "in this passage?"
        ),

        "learning_support": None,

        "design": {
            "operation": (
                "interpret_word_meaning"
            ),

            "target_concept": (
                "Meaning of travel in context"
            ),

            "target_word": "travel",

            "material": {
                "text": state.passage,

                "origin": "original_reading",
            },

            "answer_justification": (
                "The passage describes plastic "
                "moving from one place to another."
            ),
        },

        "passage_ids": [
            state.passage_id,
        ],

        "evidence_ids": [],

        "options": [
            {
                "id": "a",

                "text": (
                    "Move from one place "
                    "to another."
                ),
            },

            {
                "id": "b",

                "text": (
                    "Stay in the same place."
                ),
            },

            {
                "id": "c",

                "text": (
                    "Become smaller."
                ),
            },
        ],

        "answer_key": "a",

        "feedback_by_option": {
            "a": "Correct.",

            "b": "Look at the movement described.",

            "c": "Think about where the plastic goes.",
        },

        "hint": (
            "Look at the words through and into."
        ),

        "guidance_version": 0,

        "support_mode": "standard",
    })


def generate_initial(
    state=None,
):

    if state is None:

        state = make_learning_state()

    activity = make_initial_activity(
        state
    )

    return asyncio.run(
        execute_sensemaking(
            state,

            activity_generator=Mock(
                return_value=activity
            ),
        )
    )


def make_answered_state(
    *,
    selected_option_id,
    hint_used=False,
):

    state = generate_initial()

    submission = ActivitySubmission(
        activity_id=(
            state.pending_activity.id
        ),

        selected_option_id=(
            selected_option_id
        ),
    )

    assessment = evaluate_activity(
        state.pending_activity,

        submission,

        hint_used=hint_used,

        first_attempt=True,
    )

    event = LearningEvent(
        probe_plan=state.active_probe,

        activity=state.pending_activity,

        submission=submission,

        assessment=assessment,
    )

    return update_state(
        state,

        stage="learning",

        learning_events=[event],

        pending_activity=None,

        active_probe=None,
    )


def test_initial_probe_is_selected():

    state = make_learning_state()

    probe = resolve_next_probe(
        state
    )

    assert probe.stage == (
        "initial_probe"
    )

    assert probe.target_skill == (
        "vocabulary"
    )


def test_sensemaking_generates_pending_activity():

    result = generate_initial()

    assert result.stage == (
        "awaiting_activity_response"
    )

    assert result.pending_activity is not None

    assert result.active_probe.stage == (
        "initial_probe"
    )

    assert result.completed_activities == 0


def test_sensemaking_preserves_original_state():

    state = make_learning_state()

    result = generate_initial(
        state
    )

    assert state.stage == "learning"

    assert state.pending_activity is None

    assert result.pending_activity is not None


def test_sensemaking_preserves_identity():

    state = make_learning_state()

    result = generate_initial(
        state
    )

    assert (
        result.investigation_id
        == state.investigation_id
    )

    assert (
        result.student_id
        == state.student_id
    )


def test_sensemaking_records_execution_trace():

    result = generate_initial()

    assert result.execution_trace[-1] == (
        "sensemaking"
    )


def test_generation_does_not_create_observation():

    result = generate_initial()

    assert result.learning_events == []

    assert result.completed_activities == 0


def test_sensemaking_receives_original_context():

    state = make_learning_state()

    generator = Mock(
        return_value=make_initial_activity(
            state
        )
    )

    asyncio.run(
        execute_sensemaking(
            state,

            activity_generator=generator,
        )
    )

    generator.assert_called_once()

    arguments = generator.call_args.kwargs

    assert arguments["passage"] == state.passage

    assert arguments["prediction"] == state.prediction

    assert arguments["question"] == (
        state.question.question
    )

    assert arguments["evidence"] == state.evidence

    assert arguments["target_skill"] == (
        "vocabulary"
    )

    assert arguments["probe_plan"].stage == (
        "initial_probe"
    )


def test_partial_research_preserves_learning_goal():

    state = run_research(
        evidence=make_research_evidence(
            status="insufficient",

            gaps=[
                "Further research is needed."
            ],
        )
    )

    probe = resolve_next_probe(
        state
    )

    focus = build_support_focus(
        state,
        probe,
    )

    assert state.learning_plan.activity_goal in focus

    assert "Research limitations:" in focus

    assert "Preserve unresolved research gaps" in focus


def test_incorrect_response_selects_scaffold():

    state = make_answered_state(
        selected_option_id="b"
    )

    probe = resolve_next_probe(
        state
    )

    assert probe.stage == (
        "scaffolded_application"
    )

    assert probe.support_mode == "targeted"

    assert probe.support_strategy == (
        "contextual_word_example"
    )


def test_correct_response_selects_transfer():

    state = make_answered_state(
        selected_option_id="a"
    )

    probe = resolve_next_probe(
        state
    )

    assert probe.stage == "transfer_check"

    assert probe.support_mode == "independent"

    assert not probe.allows_hint


def test_hinted_response_selects_scaffold():

    state = make_answered_state(
        selected_option_id="a",

        hint_used=True,
    )

    probe = resolve_next_probe(
        state
    )

    assert probe.stage == (
        "scaffolded_application"
    )

    assert probe.selection_reason == (
        "hint_supported_response"
    )


def test_activity_budget_is_respected():

    state = make_answered_state(
        selected_option_id="a"
    )

    plan = state.learning_plan.model_copy(
        update={
            "max_activities": 1,
        }
    )

    state = update_state(
        state,

        learning_plan=plan,
    )

    assert resolve_next_probe(state) is None


def test_sensemaking_rejects_wrong_stage():

    state = update_state(
        make_learning_state(),

        stage="researching",
    )

    generator = Mock()

    with pytest.raises(
        ValueError,

        match="requires learning state",
    ):

        asyncio.run(
            execute_sensemaking(
                state,

                activity_generator=generator,
            )
        )

    generator.assert_not_called()


def test_sensemaking_rejects_wrong_investigation():

    state = make_learning_state()

    activity = make_initial_activity(
        state
    )

    activity.investigation_id = (
        "wrong_investigation"
    )

    with pytest.raises(
        ValueError,

        match="Activity investigation mismatch",
    ):

        asyncio.run(
            execute_sensemaking(
                state,

                activity_generator=Mock(
                    return_value=activity
                ),
            )
        )


def test_sensemaking_rejects_missing_design():

    state = make_learning_state()

    activity = make_initial_activity(
        state
    )

    activity.design = None

    with pytest.raises(
        ValueError,

        match="requires design metadata",
    ):

        asyncio.run(
            execute_sensemaking(
                state,

                activity_generator=Mock(
                    return_value=activity
                ),
            )
        )


def test_sensemaking_propagates_agent_failure():

    state = make_learning_state()

    with pytest.raises(
        RuntimeError,

        match="Synthetic Sensemaking failure",
    ):

        asyncio.run(
            execute_sensemaking(
                state,

                activity_generator=Mock(
                    side_effect=RuntimeError(
                        "Synthetic Sensemaking failure"
                    )
                ),
            )
        )

    assert state.pending_activity is None

    assert state.stage == "learning"


class OutputExecutor(Executor):

    @handler
    async def process(
        self,

        state: InvestigationState,

        ctx: WorkflowContext[
            Never,
            InvestigationState,
        ],

    ) -> None:

        await ctx.yield_output(state)


def test_sensemaking_framework_handoff():

    initial_state = make_learning_state()

    activity = make_initial_activity(
        initial_state
    )

    async def execute():

        sensemaking = SensemakingExecutor(
            id="sensemaking"
        )

        output = OutputExecutor(
            id="output"
        )

        workflow = (
            WorkflowBuilder(
                start_executor=sensemaking
            )

            .add_edge(
                sensemaking,
                output,
            )

            .build()
        )

        result = await workflow.run(
            initial_state
        )

        return result.get_outputs()

    with patch(
        "api.orchestration.executors."
        "sensemaking.generate_activity",

        return_value=activity,

    ) as generator:

        outputs = asyncio.run(
            execute()
        )

    generator.assert_called_once()

    assert len(outputs) == 1

    state = outputs[0]

    assert isinstance(
        state,
        InvestigationState,
    )

    assert state.stage == (
        "awaiting_activity_response"
    )

    assert state.pending_activity.id == (
        activity.id
    )
