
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

from api.schemas.research import EvidencePack

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    update_state,
)

from api.orchestration.student_interactions import (
    select_prediction,
)

from api.orchestration.executors.research import (
    build_research_request,
    execute_research,
    ResearchExecutor,
)

from test_student_interactions import (
    make_prediction_state,
)

from test_prediction_reflection import (
    make_evidence,
)


def make_research_state():

    return select_prediction(
        make_prediction_state(),

        prediction_id="prediction_1",
    )


def make_research_evidence(
    status="sufficient",
    gaps=None,
    include_cards=True,
):

    evidence = make_evidence(
        status=status,

        gaps=gaps,

        include_cards=include_cards,
    )

    return EvidencePack.model_validate({
        **evidence.model_dump(),

        "question_id": "question_1",
    })


def run_research(
    state=None,
    evidence=None,
):

    if state is None:

        state = make_research_state()

    if evidence is None:

        evidence = make_research_evidence()

    return asyncio.run(
        execute_research(
            state,

            researcher=Mock(
                return_value=evidence
            ),
        )
    )


def test_research_request_preserves_question():

    state = make_research_state()

    request = build_research_request(
        state
    )

    assert request.question_id == (
        state.question.id
    )

    assert request.sanitized_query == (
        state.question.question
    )

    assert request.purpose == (
        state.curriculum_objective
    )


def test_research_request_preserves_topics():

    state = make_research_state()

    request = build_research_request(
        state
    )

    for topic in state.question.search_topics:

        assert topic in request.needed_context


def test_sufficient_research_routes_to_learning():

    result = run_research()

    assert result.stage == "learning"

    assert not result.is_terminal

    assert result.evidence.status == (
        "sufficient"
    )

    assert len(result.evidence.cards) == 2


def test_partial_research_routes_to_learning():

    evidence = make_research_evidence(
        status="insufficient",

        gaps=[
            "Further investigation is needed."
        ],
    )

    result = run_research(
        evidence=evidence
    )

    assert result.stage == "learning"

    assert result.evidence.status == (
        "insufficient"
    )

    assert (
        result.research_gap_context[
            "research_coverage"
        ]
        == "open_questions_remain"
    )


def test_research_gaps_are_preserved():

    result = run_research(
        evidence=make_research_evidence(
            gaps=[
                "An important question remains unanswered."
            ]
        )
    )

    assert (
        result.research_gap_context[
            "research_gap_count"
        ]
        == 1
    )

    assert (
        result.research_gap_context[
            "prediction_resolution"
        ]
        == "not_assessed"
    )


def test_blocked_research_terminates():

    result = run_research(
        evidence=make_research_evidence(
            status="blocked",

            include_cards=False,
        )
    )

    assert result.stage == "blocked"

    assert result.terminal_status == (
        "blocked"
    )

    assert result.stop_reason == (
        "research_blocked"
    )

    assert result.is_terminal


def test_no_evidence_marks_incomplete():

    result = run_research(
        evidence=make_research_evidence(
            status="insufficient",

            include_cards=False,
        )
    )

    assert result.stage == "incomplete"

    assert result.terminal_status == (
        "incomplete"
    )

    assert result.stop_reason == (
        "no_reliable_evidence"
    )


def test_research_preserves_original_state():

    state = make_research_state()

    result = run_research(
        state=state
    )

    assert state.stage == "researching"

    assert state.evidence is None

    assert result.evidence is not None


def test_research_preserves_investigation_identity():

    state = make_research_state()

    result = run_research(
        state=state
    )

    assert result.student_id == state.student_id

    assert (
        result.investigation_id
        == state.investigation_id
    )

    assert result.question == state.question

    assert result.prediction == state.prediction


def test_research_execution_trace():

    result = run_research()

    assert result.execution_trace == [
        "curiosity",
        "student_question_selection",
        "student_prediction_selection",
        "research",
    ]


def test_research_rejects_wrong_stage():

    generator = Mock()

    with pytest.raises(
        ValueError,

        match="requires researching state",
    ):

        asyncio.run(
            execute_research(
                make_prediction_state(),

                researcher=generator,
            )
        )

    generator.assert_not_called()


def test_research_requires_prediction():

    state = update_state(
        make_prediction_state(),

        stage="researching",
    )

    with pytest.raises(
        ValueError,

        match="requires a student prediction",
    ):

        run_research(state=state)


def test_research_rejects_duplicate_execution():

    state = update_state(
        make_research_state(),

        evidence=make_research_evidence(),
    )

    with pytest.raises(
        ValueError,

        match="evidence already exists",
    ):

        run_research(state=state)


def test_research_rejects_wrong_question():

    evidence = make_research_evidence()

    evidence.question_id = "wrong_question"

    with pytest.raises(
        ValueError,

        match="Evidence question mismatch",
    ):

        run_research(
            evidence=evidence
        )


def test_research_rejects_invalid_sufficient_status():

    evidence = make_research_evidence()

    evidence.cards = evidence.cards[:1]

    with pytest.raises(
        ValueError,

        match="at least two evidence cards",
    ):

        run_research(
            evidence=evidence
        )


def test_research_rejects_blocked_pack_with_cards():

    evidence = make_research_evidence()

    evidence.status = "blocked"

    with pytest.raises(
        ValueError,

        match="Blocked research cannot contain cards",
    ):

        run_research(
            evidence=evidence
        )


def test_research_rejects_duplicate_evidence_ids():

    evidence = make_research_evidence()

    evidence.cards[1].id = (
        evidence.cards[0].id
    )

    with pytest.raises(
        ValueError,

        match="Duplicate evidence IDs",
    ):

        run_research(
            evidence=evidence
        )


def test_research_rejects_unknown_source():

    evidence = make_research_evidence()

    evidence.cards[0].source_id = (
        "unknown_source"
    )

    with pytest.raises(
        ValueError,

        match="unavailable source",
    ):

        run_research(
            evidence=evidence
        )


def test_research_propagates_agent_failure():

    state = make_research_state()

    generator = Mock(
        side_effect=RuntimeError(
            "Synthetic Research failure"
        )
    )

    with pytest.raises(
        RuntimeError,

        match="Synthetic Research failure",
    ):

        asyncio.run(
            execute_research(
                state,

                researcher=generator,
            )
        )

    assert state.stage == "researching"

    assert state.evidence is None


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



def test_research_framework_handoff():

    initial_state = make_research_state()

    async def execute():

        researcher = ResearchExecutor(
            id="research"
        )

        output = OutputExecutor(
            id="output"
        )

        workflow = (
            WorkflowBuilder(
                start_executor=researcher
            )

            .add_edge(
                researcher,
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
        "research.research",

        return_value=make_research_evidence(),

    ) as mocked_research:

        outputs = asyncio.run(
            execute()
        )

    mocked_research.assert_called_once()

    assert len(outputs) == 1

    state = outputs[0]

    assert isinstance(
        state,
        InvestigationState,
    )

    assert state.stage == "learning"

    assert state.evidence is not None

    assert state.execution_trace[-1] == (
        "research"
    )

