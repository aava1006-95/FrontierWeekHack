
import asyncio
import json

from contextlib import contextmanager

from unittest.mock import patch

from api.orchestration.persistent_graph import (
    build_persistent_workflow,
)

from api.orchestration.interaction_requests import (
    ActivityInteractionResponse,
    ReflectionInteractionRequest,
    ContinuationInteractionRequest,
    TeacherReviewRequest,
    TeacherReviewResponse,
)

from api.storage.database import (
    database_connection,
)

from api.storage.curiosity_store import (
    CuriosityStore,
)

from api.storage.curiosity_profile import (
    CuriosityProfileStore,
)

from test_investigation_preparation import (
    db_path,
    prepare,
)

from test_interactive_graph import (
    mocked_agents,
    get_request,
    respond,
    submit_answer,
)

from test_reflection_continuation_graph import (
    make_followup_questions,
)

from test_mentor_executor import (
    make_mentor_brief,
    make_mentoring_state,
)

from test_orchestration_persistence import (
    count_rows,
    make_persistent_research_state,
    complete_research,
    make_completed_learning,
)

from test_research_executor import (
    make_research_evidence,
)

from api.orchestration.persistence import (
    InvestigationPersistence,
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


def get_snapshot(
    db_path,
    investigation_id,
):

    with database_connection(
        db_path
    ) as db:

        row = db.execute(
            """
            SELECT status, state_json
            FROM investigations
            WHERE investigation_id = ?
            """,

            (investigation_id,),
        ).fetchone()

    assert row is not None

    return (
        row["status"],

        json.loads(
            row["state_json"]
        ),
    )


@contextmanager
def persistent_agent_mocks(
    state,
    evidence=None,
):

    # Prepare the synthetic brief outside
    # the running asynchronous event loop.

    mentoring = make_mentoring_state()

    brief = make_mentor_brief(
        mentoring
    )

    brief.investigation_id = (
        state.investigation_id
    )

    with (
        mocked_agents(
            state,
            evidence=evidence,
        ) as agents,

        patch(
            "api.orchestration.executors."
            "continuation.generate_questions",

            return_value=make_followup_questions(),
        ) as continuation,

        patch(
            "api.orchestration.executors."
            "mentor.generate_mentor_brief",

            return_value=brief,
        ) as mentor,
    ):

        yield agents, continuation, mentor


async def reach_activity(
    workflow,
    state,
):

    result = await workflow.run(
        state
    )

    question = get_request(result)

    result = await respond(
        workflow,

        question,

        "question_1",
    )

    prediction = get_request(result)

    result = await respond(
        workflow,

        prediction,

        "prediction_1",
    )

    return get_request(result)


async def reach_teacher(
    workflow,
    state,
    *,
    continuation_id="finish",
):

    initial = await reach_activity(
        workflow,
        state,
    )

    result = await submit_answer(
        workflow,

        initial,

        "a",
    )

    transfer = get_request(result)

    result = await submit_answer(
        workflow,

        transfer,

        "b",
    )

    reflection = get_request(result)

    assert isinstance(
        reflection.data,
        ReflectionInteractionRequest,
    )

    result = await respond(
        workflow,

        reflection,

        "thinking_changed",
    )

    continuation = get_request(result)

    assert isinstance(
        continuation.data,
        ContinuationInteractionRequest,
    )

    result = await respond(
        workflow,

        continuation,

        continuation_id,
    )

    teacher = get_request(result)

    assert isinstance(
        teacher.data,
        TeacherReviewRequest,
    )

    return teacher


def test_no_investigation_before_prediction(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        result = await workflow.run(state)

        question = get_request(result)

        assert count_rows(
            db_path,
            "investigations",
        ) == 0

        result = await respond(
            workflow,

            question,

            "question_1",
        )

        get_request(result)

        assert count_rows(
            db_path,
            "investigations",
        ) == 0

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_prediction_registers_investigation(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        await reach_activity(
            workflow,
            state,
        )

        assert count_rows(
            db_path,
            "investigations",
        ) == 1

        status, snapshot = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert status == "started"

        assert snapshot["prediction"]

        assert snapshot["question"]["id"] == (
            "question_1"
        )

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_pending_activity_is_persisted(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        await reach_activity(
            workflow,
            state,
        )

        _, snapshot = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert snapshot["stage"] == (
            "awaiting_activity_response"
        )

        assert snapshot["pending_activity"]["id"] == (
            "activity_initial"
        )

        assert count_rows(
            db_path,
            "observations",
        ) == 0

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_research_is_persisted_before_activity(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        await reach_activity(
            workflow,
            state,
        )

        graph = CuriosityStore(
            db_path
        ).get_graph(
            investigation_id=(
                state.investigation_id
            ),

            student_id=state.student_id,
        )

        assert graph["discovery_count"] == 2

        assert graph["root_node_id"]

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_hint_is_persisted_before_reveal(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        activity = await reach_activity(
            workflow,
            state,
        )

        result = await respond(
            workflow,

            activity,

            ActivityInteractionResponse(
                activity_id="activity_initial",

                action="request_hint",
            ),
        )

        hinted = get_request(result)

        _, snapshot = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert snapshot["pending_hint_used"]

        assert hinted.data.activity["hint"]

        assert count_rows(
            db_path,
            "observations",
        ) == 0

    with persistent_agent_mocks(state) as mocks:

        asyncio.run(execute())

        mocks[0][2].assert_called_once()


def test_response_is_persisted_before_next_activity(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        initial = await reach_activity(
            workflow,
            state,
        )

        result = await submit_answer(
            workflow,

            initial,

            "b",
        )

        scaffold = get_request(result)

        assert (
            scaffold.data.activity["activity_id"]
            == "activity_scaffold"
        )

        assert count_rows(
            db_path,
            "observations",
        ) == 1

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_reflection_is_persisted_before_continuation(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        initial = await reach_activity(
            workflow,
            state,
        )

        result = await submit_answer(
            workflow,
            initial,
            "a",
        )

        transfer = get_request(result)

        result = await submit_answer(
            workflow,
            transfer,
            "b",
        )

        reflection = get_request(result)

        result = await respond(
            workflow,

            reflection,

            "thinking_changed",
        )

        get_request(result)

        _, snapshot = get_snapshot(
            db_path,
            state.investigation_id,
        )

        assert snapshot[
            "prediction_reflection"
        ]["reflection_choice"] == (
            "thinking_changed"
        )

        assert count_rows(
            db_path,
            "observations",
        ) == 2

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_continuation_selection_persists_graph_nodes(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        await reach_teacher(
            workflow,
            state,

            continuation_id="continuation_2",
        )

        graph = CuriosityStore(
            db_path
        ).get_graph(
            investigation_id=(
                state.investigation_id
            ),

            student_id=state.student_id,
        )

        followups = [
            node

            for node in graph["nodes"]

            if node["origin"] == "ai_suggested"
        ]

        assert len(followups) == 3

        selected = [
            node

            for node in followups

            if node["status"] == "selected"
        ]

        assert len(selected) == 1

        assert selected[0]["content"] == (
            "How does plastic affect river animals?"
        )

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_mentor_receives_updated_persistent_memory(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        await reach_teacher(
            workflow,
            state,
        )

    with persistent_agent_mocks(state) as mocks:

        asyncio.run(execute())

        mentor = mocks[2]

        mentor.assert_called_once()

        payload = mentor.call_args.args[0]

        vocabulary = (
            payload["learning_memory_after"]
            ["dimensions"]["vocabulary"]
        )

        assert vocabulary["practice_responses"] == 1

        assert vocabulary["independent_responses"] == 1

        assert (
            payload["instructional_memory_after"]
            ["summary"]["instructional_events"]
            == 2
        )


def test_mentor_brief_persisted_before_review(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        await reach_teacher(
            workflow,
            state,
        )

        status, snapshot = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert status == "started"

        assert snapshot["stage"] == (
            "awaiting_teacher_review"
        )

        assert snapshot["mentor_brief"]

        assert snapshot["teacher_review_decision"] is None

        assert count_rows(
            db_path,
            "observations",
        ) == 2

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_teacher_approval_persists_final_outcome(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        teacher = await reach_teacher(
            workflow,
            state,
        )

        result = await respond(
            workflow,

            teacher,

            TeacherReviewResponse(
                decision="approved"
            ),
        )

        final = result.get_outputs()[0]

        status, snapshot = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert final.is_terminal

        assert status == "completed"

        assert snapshot["teacher_review_decision"] == (
            "approved"
        )

        assert snapshot["accepted_guidance"]

        assert count_rows(
            db_path,
            "observations",
        ) == 2

        assert count_rows(
            db_path,
            "teacher_guidance",
        ) == 0

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_blocked_research_persists_terminal_outcome(
    db_path,
):

    state = prepare(db_path)

    evidence = make_research_evidence(
        status="blocked",

        include_cards=False,
    )

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        result = await workflow.run(state)

        question = get_request(result)

        result = await respond(
            workflow,
            question,
            "question_1",
        )

        prediction = get_request(result)

        result = await respond(
            workflow,
            prediction,
            "prediction_1",
        )

        final = result.get_outputs()[0]

        assert final.stage == "blocked"

        status, _ = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert status == "blocked"

        assert count_rows(
            db_path,
            "observations",
        ) == 0

    with persistent_agent_mocks(
        state,
        evidence=evidence,
    ):

        asyncio.run(execute())


def test_continuation_sync_is_idempotent(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    state = submit_reflection(
        state,

        reflection_choice="thinking_changed",
    )

    with patch(
        "api.orchestration.executors."
        "continuation.generate_questions",

        return_value=make_followup_questions(),
    ):

        state = asyncio.run(
            execute_continuation(state)
        )

    state = select_continuation(
        state,

        selection_id="continuation_2",
    )

    persistence = InvestigationPersistence(
        db_path
    )

    first = persistence.synchronize(state)

    second = persistence.synchronize(state)

    assert first["continuation_nodes"] == (
        second["continuation_nodes"]
    )

    assert first["new_learning_events"] == 3

    assert second["new_learning_events"] == 0

    assert count_rows(
        db_path,
        "curiosity_nodes",
    ) == 4


def test_selected_followup_influences_future_context(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        teacher = await reach_teacher(
            workflow,
            state,

            continuation_id="continuation_2",
        )

        await respond(
            workflow,

            teacher,

            TeacherReviewResponse(
                decision="rejected"
            ),
        )

    with persistent_agent_mocks(state):

        asyncio.run(execute())

    next_state = prepare(db_path)

    pending = (
        next_state.exploration_context
        ["curiosity"]["pending_followups"]
    )

    assert (
        "How does plastic affect river animals?"
        in pending
    )

    assert (
        next_state.learning_plan.target_skill
        == "sentence_comprehension"
    )


def test_persistent_graph_database_integrity(
    db_path,
):

    state = prepare(db_path)

    async def execute():

        workflow = build_persistent_workflow(
            db_path=db_path
        )

        teacher = await reach_teacher(
            workflow,
            state,
        )

        await respond(
            workflow,

            teacher,

            TeacherReviewResponse(
                decision="rejected"
            ),
        )

    with persistent_agent_mocks(state):

        asyncio.run(execute())

    with database_connection(
        db_path
    ) as db:

        integrity = db.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        violations = db.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    assert integrity == "ok"

    assert violations == []
