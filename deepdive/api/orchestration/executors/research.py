
import asyncio

from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
)

from api.agents.research import research

from api.schemas.curiosity import ResearchRequest

from api.schemas.research import EvidencePack

from api.planning.reflection import (
    build_research_gap_context,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    append_execution_trace,
)


def build_research_request(
    state: InvestigationState,
) -> ResearchRequest:
    """Build a research task from the selected question."""

    if state.question is None:

        raise ValueError(
            "Research requires a selected question"
        )

    return ResearchRequest(
        question_id=state.question.id,

        sanitized_query=state.question.question,

        needed_context=(
            "Investigate these topics: "
            + ", ".join(
                state.question.search_topics
            )
        ),

        purpose=state.curriculum_objective,
    )


def validate_research_handoff(
    evidence: EvidencePack,
    *,
    question_id: str,
) -> EvidencePack:
    """Validate structural research handoff integrity."""

    evidence = EvidencePack.model_validate(
        evidence.model_dump(mode="python")
        if isinstance(evidence, EvidencePack)
        else evidence
    )

    if evidence.question_id != question_id:

        raise ValueError(
            "Evidence question mismatch"
        )

    if (
        evidence.status == "sufficient"
        and len(evidence.cards) < 2
    ):

        raise ValueError(
            "Sufficient research requires "
            "at least two evidence cards"
        )

    if (
        evidence.status == "blocked"
        and evidence.cards
    ):

        raise ValueError(
            "Blocked research cannot contain cards"
        )

    card_ids = [
        card.id
        for card in evidence.cards
    ]

    if len(card_ids) != len(set(card_ids)):

        raise ValueError(
            "Duplicate evidence IDs"
        )

    source_ids = [
        source.source_id
        for source in evidence.sources
    ]

    if len(source_ids) != len(set(source_ids)):

        raise ValueError(
            "Duplicate source IDs"
        )

    available_sources = set(source_ids)

    for card in evidence.cards:

        if card.source_id not in available_sources:

            raise ValueError(
                "Evidence references unavailable source"
            )

        if not card.passage_id.strip():

            raise ValueError(
                "Evidence requires a passage reference"
            )

    return evidence


async def execute_research(
    state: InvestigationState,
    *,
    researcher=None,
) -> InvestigationState:
    """Retrieve evidence and determine the next stage."""

    if state.is_terminal:

        raise ValueError(
            "Cannot execute Research "
            "for a terminal investigation"
        )

    if state.stage != "researching":

        raise ValueError(
            "Research requires researching state"
        )

    if state.question is None:

        raise ValueError(
            "Research requires a selected question"
        )

    if state.prediction is None:

        raise ValueError(
            "Research requires a student prediction"
        )

    if state.learning_plan is None:

        raise ValueError(
            "Research requires a learning plan"
        )

    if state.evidence is not None:

        raise ValueError(
            "Research evidence already exists"
        )

    research_function = (
        researcher
        if researcher is not None
        else research
    )

    request = build_research_request(
        state
    )

    print("[FRAMEWORK] Research started")

    result = await asyncio.to_thread(
        research_function,
        request,
    )

    evidence = validate_research_handoff(
        result,

        question_id=state.question.id,
    )

    gap_context = build_research_gap_context(
        evidence
    )

    changes = {
        "evidence": evidence,

        "research_gap_context": gap_context,
    }

    if evidence.status == "blocked":

        changes.update({
            "stage": "blocked",

            "terminal_status": "blocked",

            "stop_reason": "research_blocked",
        })

    elif not evidence.cards:

        changes.update({
            "stage": "incomplete",

            "terminal_status": "incomplete",

            "stop_reason": "no_reliable_evidence",
        })

    else:

        changes.update({
            "stage": "learning",
        })

    updated_state = append_execution_trace(
        state,

        "research",

        **changes,
    )

    print("[FRAMEWORK] Research completed")

    print(
        "[FRAMEWORK] Next stage:",
        updated_state.stage,
    )

    return updated_state


class ResearchExecutor(Executor):

    @handler
    async def process(
        self,

        state: InvestigationState,

        ctx: WorkflowContext[
            InvestigationState
        ],

    ) -> None:

        updated_state = await execute_research(
            state
        )

        await ctx.send_message(
            updated_state
        )
