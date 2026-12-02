
import asyncio

from unittest.mock import Mock, patch

import pytest

from typing import Never

from agent_framework import (
    Executor,
    WorkflowBuilder,
    WorkflowContext,
    handler,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    update_state,
)

from api.orchestration.executors.curiosity import (
    execute_curiosity,
    CuriosityExecutor,
)

from api.schemas.curiosity import (
    CuriosityOutput,
    QuestionOption,
)

from api.schemas.planning import (
    LearningPlan,
    SkillObservationSummary,
)


def make_learning_plan():

    return LearningPlan(
        curriculum_objective=(
            "Interpret vocabulary in context."
        ),

        eligible_skills=[
            "vocabulary",
        ],

        target_skill="vocabulary",

        selection_reason="unobserved_skill",

        selection_rationale=(
            "No previous vocabulary observations."
        ),

        activity_goal=(
            "Interpret the meaning of a word."
        ),

        learning_evidence_needed=(
            "An observed response to a vocabulary activity."
        ),

        target_history=SkillObservationSummary(
            skill="vocabulary",

            practice_responses=0,

            practice_answer_key_matches=0,

            independent_responses=0,

            independent_answer_key_matches=0,

            hints_used=0,
        ),

        max_activities=3,

        limitations=[
            "Responses do not establish mastery."
        ],
    )


def make_prepared_state():

    return InvestigationState(
        investigation_id="investigation_001",

        student_id="student_001",

        passage_id="passage_001",

        passage=(
            "Plastic waste can travel "
            "through rivers into oceans."
        ),

        objective_id="objective_001",

        curriculum_objective=(
            "Interpret vocabulary in context."
        ),

        stage="prepared",

        learning_plan=make_learning_plan(),

        exploration_context={
            "curiosity": {
                "recent_selected_questions": [],
                "pending_followups": [],
            }
        },
    )


def make_questions():

    question_texts = [
        "How does plastic reach oceans?",
        "Why does plastic collect near rivers?",
        "How can people reduce plastic waste?",
    ]

    return CuriosityOutput(
        questions=[
            QuestionOption(
                id=f"question_{index}",

                question=text,

                type="cause_effect",

                passage_id="passage_001",

                objective_id="objective_001",

                search_topics=[
                    "plastic pollution"
                ],

                prediction_options=[
                    "Rain carries plastic.",
                    "Wind moves plastic.",
                    "People leave plastic outside.",
                ],
            )

            for index, text in enumerate(
                question_texts,
                start=1,
            )
        ]
    )


def test_curiosity_generates_question_choices():

    generator = Mock(
        return_value=make_questions()
    )

    result = asyncio.run(
        execute_curiosity(
            make_prepared_state(),

            question_generator=generator,
        )
    )

    assert result.stage == "awaiting_question"

    assert len(
        result.question_choices.questions
    ) == 3


def test_curiosity_preserves_student_identity():

    state = make_prepared_state()

    result = asyncio.run(
        execute_curiosity(
            state,

            question_generator=Mock(
                return_value=make_questions()
            ),
        )
    )

    assert (
        result.student_id
        == state.student_id
    )

    assert (
        result.investigation_id
        == state.investigation_id
    )


def test_curiosity_preserves_original_state():

    state = make_prepared_state()

    result = asyncio.run(
        execute_curiosity(
            state,

            question_generator=Mock(
                return_value=make_questions()
            ),
        )
    )

    assert state.stage == "prepared"

    assert state.question_choices is None

    assert result.question_choices is not None


def test_curiosity_does_not_select_for_student():

    result = asyncio.run(
        execute_curiosity(
            make_prepared_state(),

            question_generator=Mock(
                return_value=make_questions()
            ),
        )
    )

    assert result.question is None

    assert result.prediction is None

    assert result.evidence is None


def test_curiosity_passes_exploration_context():

    state = make_prepared_state()

    generator = Mock(
        return_value=make_questions()
    )

    asyncio.run(
        execute_curiosity(
            state,

            question_generator=generator,
        )
    )

    generator.assert_called_once_with(
        passage=state.passage,

        objective=state.curriculum_objective,

        passage_id=state.passage_id,

        objective_id=state.objective_id,

        exploration_context=state.exploration_context,
    )


def test_curiosity_records_execution_trace():

    result = asyncio.run(
        execute_curiosity(
            make_prepared_state(),

            question_generator=Mock(
                return_value=make_questions()
            ),
        )
    )

    assert result.execution_trace == [
        "curiosity"
    ]


def test_curiosity_rejects_wrong_stage():

    state = update_state(
        make_prepared_state(),

        stage="initialized",
    )

    generator = Mock()

    with pytest.raises(
        ValueError,
        match="requires prepared state",
    ):

        asyncio.run(
            execute_curiosity(
                state,

                question_generator=generator,
            )
        )

    generator.assert_not_called()


def test_curiosity_requires_learning_plan():

    state = update_state(
        make_prepared_state(),

        learning_plan=None,
    )

    with pytest.raises(
        ValueError,
        match="requires a learning plan",
    ):

        asyncio.run(
            execute_curiosity(
                state,

                question_generator=Mock(),
            )
        )


def test_curiosity_rejects_duplicate_generation():

    state = update_state(
        make_prepared_state(),

        question_choices=make_questions(),
    )

    generator = Mock()

    with pytest.raises(
        ValueError,
        match="choices already exist",
    ):

        asyncio.run(
            execute_curiosity(
                state,

                question_generator=generator,
            )
        )

    generator.assert_not_called()


def test_curiosity_rejects_wrong_passage():

    questions = make_questions()

    questions.questions[0].passage_id = (
        "wrong_passage"
    )

    with pytest.raises(
        ValueError,
        match="Invalid passage ID",
    ):

        asyncio.run(
            execute_curiosity(
                make_prepared_state(),

                question_generator=Mock(
                    return_value=questions
                ),
            )
        )


def test_curiosity_rejects_duplicate_questions():

    questions = make_questions()

    questions.questions[1].question = (
        questions.questions[0].question
    )

    with pytest.raises(ValueError):

        asyncio.run(
            execute_curiosity(
                make_prepared_state(),

                question_generator=Mock(
                    return_value=questions
                ),
            )
        )


def test_curiosity_propagates_agent_failure():

    state = make_prepared_state()

    generator = Mock(
        side_effect=RuntimeError(
            "Synthetic agent failure"
        )
    )

    with pytest.raises(
        RuntimeError,
        match="Synthetic agent failure",
    ):

        asyncio.run(
            execute_curiosity(
                state,

                question_generator=generator,
            )
        )

    assert state.stage == "prepared"

    assert state.question_choices is None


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


def test_curiosity_executor_framework_handoff():

    async def execute():

        curiosity = CuriosityExecutor(
            id="curiosity"
        )

        output = OutputExecutor(
            id="output"
        )

        workflow = (
            WorkflowBuilder(
                start_executor=curiosity
            )

            .add_edge(
                curiosity,
                output,
            )

            .build()
        )

        result = await workflow.run(
            make_prepared_state()
        )

        return result.get_outputs()

    with patch(
        "api.orchestration.executors."
        "curiosity.generate_questions",

        return_value=make_questions(),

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

    assert state.stage == "awaiting_question"

    assert state.execution_trace == [
        "curiosity"
    ]

    assert len(
        state.question_choices.questions
    ) == 3
