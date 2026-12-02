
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

from api.schemas.mentor import MentorBrief

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    update_state,
)

from api.orchestration.executors.mentor import (
    build_mentor_investigation,
    execute_mentor,
    MentorExecutor,
)

from api.orchestration.executors.continuation import (
    execute_continuation,
)

from api.orchestration.reflection_interactions import (
    submit_reflection,
)

from api.orchestration.continuation_interactions import (
    select_continuation,
)

from api.orchestration.teacher_interactions import (
    get_teacher_review_view,
)

from test_reflection_continuation_graph import (
    make_reflection_state,
    make_followup_questions,
)


def make_mentoring_state():

    reflected = submit_reflection(
        make_reflection_state(),

        reflection_choice="thinking_changed",
    )

    continuation = asyncio.run(
        execute_continuation(
            reflected,

            question_generator=Mock(
                return_value=make_followup_questions()
            ),
        )
    )

    return select_continuation(
        continuation,

        selection_id="finish",
    )


def make_mentor_brief(state):

    first_event = state.learning_events[0]

    return MentorBrief.model_validate({
        "investigation_id": (
            state.investigation_id
        ),

        "investigation_summary": (
            "The student investigated plastic pollution "
            "and practiced interpreting vocabulary "
            "in different reading contexts."
        ),

        "strengths": [
            {
                "skill": (
                    first_event.activity.skill
                ),

                "observation_ids": [
                    first_event.activity.id,
                ],

                "summary": (
                    "The student selected the expected "
                    "meaning in the initial activity."
                ),

                "confidence": "limited",
            },
        ],

        "support_opportunities": [],

        "recommendation": {
            "target_skill": "vocabulary",

            "strategy": (
                "Continue contextual vocabulary practice."
            ),

            "suggested_activity": (
                "Present unfamiliar reading examples "
                "related to environmental topics."
            ),

            "rationale": (
                "Further observations would provide "
                "additional information about vocabulary "
                "interpretation across contexts."
            ),
        },

        "suggested_guidance": (
            "Continue contextual vocabulary practice "
            "using varied reading examples."
        ),

        "limitations": [
            "Multiple-choice responses do not establish mastery.",
            "The observed responses do not establish "
            "instructional causation.",
        ],

        "requires_teacher_approval": True,
    })


def generate_brief(state=None):

    if state is None:

        state = make_mentoring_state()

    return asyncio.run(
        execute_mentor(
            state,

            brief_generator=Mock(
                return_value=make_mentor_brief(
                    state
                )
            ),
        )
    )


def test_mentor_adapter_preserves_investigation():

    state = make_mentoring_state()

    payload = build_mentor_investigation(
        state
    )

    assert payload["investigation_id"] == (
        state.investigation_id
    )

    assert payload["question"]["question"] == (
        state.question.question
    )

    assert payload["prediction"] == (
        state.prediction
    )

    assert payload["evidence"] == (
        state.evidence.model_dump(
            mode="json"
        )
    )


def test_mentor_adapter_preserves_observations():

    state = make_mentoring_state()

    payload = build_mentor_investigation(
        state
    )

    assert len(payload["observations"]) == (
        state.completed_activities
    )

    assert payload["observations"] == [
        event.assessment.observation.model_dump(
            mode="json"
        )

        for event in state.learning_events
    ]


def test_mentor_adapter_preserves_instructional_context():

    state = make_mentoring_state()

    payload = build_mentor_investigation(
        state
    )

    assert payload["probe_policy"] == "probe_v1"

    assert len(payload["activity_planning"]) == 2

    assert (
        payload["activity_planning"][0]
        ["probe_plan"]["stage"]
        == "initial_probe"
    )

    assert (
        payload["activity_planning"][1]
        ["probe_plan"]["stage"]
        == "transfer_check"
    )

    assert payload["stop_reason"] == (
        "transfer_check_completed"
    )


def test_mentor_adapter_preserves_reflection():

    state = make_mentoring_state()

    payload = build_mentor_investigation(
        state
    )

    reflection = payload["prediction_reflection"]

    assert reflection["reflection_choice"] == (
        "thinking_changed"
    )

    assert not reflection["scored"]

    assert reflection["selected_evidence_id"] is None


def test_mentor_adapter_preserves_memory():

    state = make_mentoring_state()

    state = update_state(
        state,

        learning_memory_before={
            "synthetic_history": True,
        },

        instructional_memory_before={
            "synthetic_instructional_history": True,
        },
    )

    payload = build_mentor_investigation(
        state
    )

    assert payload["learning_memory_before"] == (
        state.learning_memory_before
    )

    assert payload["instructional_memory_before"] == (
        state.instructional_memory_before
    )


def test_mentor_adapter_excludes_student_identity():

    payload = build_mentor_investigation(
        make_mentoring_state()
    )

    assert "student_id" not in payload

    assert "teacher_id" not in payload

    assert "classroom_id" not in payload


def test_mentor_generates_brief():

    result = generate_brief()

    assert result.mentor_brief is not None

    assert result.stage == (
        "awaiting_teacher_review"
    )


def test_mentor_requires_teacher_approval():

    result = generate_brief()

    assert (
        result.mentor_brief.requires_teacher_approval
    )

    assert result.teacher_review_decision is None

    assert not result.is_terminal


def test_mentor_preserves_original_state():

    original = make_mentoring_state()

    updated = generate_brief(
        original
    )

    assert original.mentor_brief is None

    assert original.stage == "mentoring"

    assert updated.mentor_brief is not None


def test_mentor_preserves_learning_events():

    original = make_mentoring_state()

    updated = generate_brief(
        original
    )

    assert updated.learning_events == (
        original.learning_events
    )

    assert updated.completed_activities == 2


def test_mentor_records_execution_trace():

    result = generate_brief()

    assert result.execution_trace[-1] == (
        "mentor"
    )


def test_mentor_rejects_wrong_stage():

    state = make_reflection_state()

    generator = Mock()

    with pytest.raises(
        ValueError,

        match="requires mentoring state",
    ):

        asyncio.run(
            execute_mentor(
                state,

                brief_generator=generator,
            )
        )

    generator.assert_not_called()


def test_mentor_requires_reflection():

    state = update_state(
        make_mentoring_state(),

        prediction_reflection=None,
    )

    with pytest.raises(
        ValueError,

        match="requires completed reflection",
    ):

        generate_brief(state)


def test_mentor_requires_continuation_decision():

    state = update_state(
        make_mentoring_state(),

        continuation=None,
    )

    with pytest.raises(
        ValueError,

        match="requires continuation decision",
    ):

        generate_brief(state)


def test_mentor_rejects_wrong_investigation():

    state = make_mentoring_state()

    brief = make_mentor_brief(state)

    brief.investigation_id = (
        "another_investigation"
    )

    with pytest.raises(
        ValueError,

        match="Mentor investigation mismatch",
    ):

        asyncio.run(
            execute_mentor(
                state,

                brief_generator=Mock(
                    return_value=brief
                ),
            )
        )


def test_mentor_rejects_unknown_observation():

    state = make_mentoring_state()

    brief = make_mentor_brief(state)

    brief.strengths[0].observation_ids = [
        "unknown_activity",
    ]

    with pytest.raises(
        ValueError,

        match="Unknown Mentor observation ID",
    ):

        asyncio.run(
            execute_mentor(
                state,

                brief_generator=Mock(
                    return_value=brief
                ),
            )
        )


def test_mentor_rejects_observation_skill_mismatch():

    state = make_mentoring_state()

    brief = make_mentor_brief(state)

    brief.strengths[0].skill = (
        "sentence_comprehension"
    )

    with pytest.raises(
        ValueError,

        match="Mentor observation skill mismatch",
    ):

        asyncio.run(
            execute_mentor(
                state,

                brief_generator=Mock(
                    return_value=brief
                ),
            )
        )


def test_mentor_propagates_agent_failure():

    state = make_mentoring_state()

    with pytest.raises(
        RuntimeError,

        match="Synthetic Mentor failure",
    ):

        asyncio.run(
            execute_mentor(
                state,

                brief_generator=Mock(
                    side_effect=RuntimeError(
                        "Synthetic Mentor failure"
                    )
                ),
            )
        )

    assert state.mentor_brief is None

    assert state.completed_activities == 2


def test_teacher_view_contains_recommendation():

    state = generate_brief()

    view = get_teacher_review_view(
        state
    )

    assert view["investigation_summary"]

    assert view["recommendation"]["strategy"]

    assert view["suggested_guidance"]

    assert view["limitations"]

    assert view["requires_teacher_approval"]


def test_teacher_view_excludes_internal_metadata():

    state = generate_brief()

    view = get_teacher_review_view(
        state
    )

    assert "learning_events" not in view

    assert "execution_trace" not in view

    assert "instructional_memory_before" not in view

    assert "observation_ids" not in (
        view["strengths"][0]
    )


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


def test_mentor_framework_handoff():

    initial_state = make_mentoring_state()

    brief = make_mentor_brief(
        initial_state
    )

    async def execute():

        mentor = MentorExecutor(
            id="mentor"
        )

        output = OutputExecutor(
            id="output"
        )

        workflow = (
            WorkflowBuilder(
                start_executor=mentor
            )

            .add_edge(
                mentor,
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
        "mentor.generate_mentor_brief",

        return_value=brief,

    ) as generator:

        outputs = asyncio.run(
            execute()
        )

    generator.assert_called_once()

    assert len(outputs) == 1

    final = outputs[0]

    assert isinstance(
        final,
        InvestigationState,
    )

    assert final.stage == (
        "awaiting_teacher_review"
    )

    assert final.mentor_brief == brief

    assert final.teacher_review_decision is None
