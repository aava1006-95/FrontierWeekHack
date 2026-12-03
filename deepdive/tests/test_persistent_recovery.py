
import asyncio

import pytest

from api.orchestration.checkpoints import (
    create_checkpoint_storage,
    get_allowed_checkpoint_types,
)

from api.orchestration.session import (
    PersistentInvestigationSession,
)

from api.orchestration.interaction_requests import (
    QuestionSelectionRequest,
    PredictionSelectionRequest,
    ActivityInteractionRequest,
    ActivityInteractionResponse,
    TeacherReviewRequest,
    TeacherReviewResponse,
)

from test_investigation_preparation import (
    db_path,
    prepare,
)

from test_persistent_graph import (
    persistent_agent_mocks,
    get_snapshot,
)

from test_orchestration_persistence import (
    count_rows,
)


def create_session(
    state,
    db_path,
    checkpoint_root,
):

    return PersistentInvestigationSession(
        investigation_id=(
            state.investigation_id
        ),

        db_path=db_path,

        checkpoint_root=checkpoint_root,
    )


async def respond(
    session,
    response,
):

    request = session.pending_request

    assert request is not None

    return await session.respond(
        request_id=request.request_id,

        response=response,
    )


async def answer(
    session,
    selected_option_id,
):

    request = session.pending_request

    assert isinstance(
        request.data,
        ActivityInteractionRequest,
    )

    return await respond(
        session,

        ActivityInteractionResponse(
            activity_id=(
                request.data.activity[
                    "activity_id"
                ]
            ),

            action="submit_response",

            selected_option_id=(
                selected_option_id
            ),
        ),
    )


async def reach_activity(
    session,
    state,
):

    await session.start(state)

    await respond(
        session,
        "question_1",
    )

    await respond(
        session,
        "prediction_1",
    )

    assert isinstance(
        session.pending_request.data,

        ActivityInteractionRequest,
    )


async def reach_teacher(
    session,
    state,
):

    await reach_activity(
        session,
        state,
    )

    await answer(
        session,
        "a",
    )

    await answer(
        session,
        "b",
    )

    await respond(
        session,
        "thinking_changed",
    )

    await respond(
        session,
        "finish",
    )

    assert isinstance(
        session.pending_request.data,

        TeacherReviewRequest,
    )


def test_checkpoint_allowlist_contains_application_types():

    allowed = get_allowed_checkpoint_types()

    assert (
        "api.orchestration.state:InvestigationState"
        in allowed
    )

    assert (
        "api.orchestration.state:LearningEvent"
        in allowed
    )

    assert (
        "api.schemas.sensemaking:ActivitySpec"
        in allowed
    )

    assert (
        "api.orchestration.interaction_requests"
        ":TeacherReviewRequest"
        in allowed
    )


@pytest.mark.parametrize(
    "investigation_id",
    [
        "../another_student",
        "/absolute/path",
        "",
        "folder/child",
    ],
)
def test_invalid_checkpoint_path_is_rejected(
    tmp_path,
    investigation_id,
):

    with pytest.raises(
        ValueError,

        match="Invalid checkpoint investigation ID",
    ):

        create_checkpoint_storage(
            investigation_id=investigation_id,

            checkpoint_root=tmp_path,
        )


def test_full_state_checkpoint_creation(
    db_path,
    tmp_path,
):

    state = prepare(db_path)

    root = tmp_path / "checkpoints"

    async def execute():

        session = create_session(
            state,
            db_path,
            root,
        )

        await session.start(state)

        assert isinstance(
            session.pending_request.data,

            QuestionSelectionRequest,
        )

        assert session.checkpoint_id

        assert not session.is_complete

    with persistent_agent_mocks(state):

        asyncio.run(execute())

    directory = (
        root / state.investigation_id
    )

    assert any(
        path.is_file()

        for path in directory.rglob("*")
    )


def test_restore_pending_prediction(
    db_path,
    tmp_path,
):

    state = prepare(db_path)

    root = tmp_path / "checkpoints"

    async def start():

        session = create_session(
            state,
            db_path,
            root,
        )

        await session.start(state)

        await respond(
            session,
            "question_1",
        )

        request = session.pending_request

        assert isinstance(
            request.data,

            PredictionSelectionRequest,
        )

        return (
            request.request_id,

            request.data.question,

            request.data.options,
        )

    async def restore(
        expected,
    ):

        session = create_session(
            state,
            db_path,
            root,
        )

        await session.restore()

        request = session.pending_request

        assert request.request_id == expected[0]

        assert request.data.question == expected[1]

        assert request.data.options == expected[2]

        assert count_rows(
            db_path,
            "investigations",
        ) == 0

        await respond(
            session,
            "prediction_1",
        )

        assert isinstance(
            session.pending_request.data,

            ActivityInteractionRequest,
        )

    with persistent_agent_mocks(state) as mocks:

        expected = asyncio.run(start())

        asyncio.run(
            restore(expected)
        )

        mocks[0][0].assert_called_once()

        mocks[0][1].assert_called_once()

        mocks[0][2].assert_called_once()


def test_restore_pending_hint_and_assess(
    db_path,
    tmp_path,
):

    state = prepare(db_path)

    root = tmp_path / "checkpoints"

    async def start():

        session = create_session(
            state,
            db_path,
            root,
        )

        await reach_activity(
            session,
            state,
        )

        await respond(
            session,

            ActivityInteractionResponse(
                activity_id="activity_initial",

                action="request_hint",
            ),
        )

        request = session.pending_request

        assert request.data.activity["hint_used"]

        return (
            request.request_id,

            request.data.activity["hint"],
        )

    async def restore(
        expected,
    ):

        session = create_session(
            state,
            db_path,
            root,
        )

        await session.restore()

        request = session.pending_request

        assert request.request_id == expected[0]

        assert request.data.activity["hint_used"]

        assert (
            request.data.activity["hint"]
            == expected[1]
        )

        await answer(
            session,
            "a",
        )

        assert (
            session.pending_request.data.activity[
                "activity_id"
            ]
            == "activity_scaffold"
        )

        _, snapshot = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert (
            snapshot["learning_events"][0]
            ["assessment"]["observation"]["hint_used"]
        )

        assert count_rows(
            db_path,
            "observations",
        ) == 1

    with persistent_agent_mocks(state) as mocks:

        expected = asyncio.run(start())

        asyncio.run(
            restore(expected)
        )

        mocks[0][0].assert_called_once()

        mocks[0][1].assert_called_once()

        # Initial activity plus scaffold.
        assert mocks[0][2].call_count == 2


def test_restore_preserves_previous_observations(
    db_path,
    tmp_path,
):

    state = prepare(db_path)

    root = tmp_path / "checkpoints"

    async def start():

        session = create_session(
            state,
            db_path,
            root,
        )

        await reach_activity(
            session,
            state,
        )

        await answer(
            session,
            "b",
        )

        assert count_rows(
            db_path,
            "observations",
        ) == 1

    async def restore():

        session = create_session(
            state,
            db_path,
            root,
        )

        await session.restore()

        assert (
            session.pending_request.data.activity[
                "activity_id"
            ]
            == "activity_scaffold"
        )

        assert count_rows(
            db_path,
            "observations",
        ) == 1

        await answer(
            session,
            "a",
        )

        assert count_rows(
            db_path,
            "observations",
        ) == 2

        await answer(
            session,
            "b",
        )

        assert count_rows(
            db_path,
            "observations",
        ) == 3

        _, snapshot = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert snapshot["stage"] == (
            "awaiting_reflection"
        )

    with persistent_agent_mocks(state) as mocks:

        asyncio.run(start())

        asyncio.run(restore())

        assert mocks[0][2].call_count == 3


def test_restore_pending_teacher_review(
    db_path,
    tmp_path,
):

    state = prepare(db_path)

    root = tmp_path / "checkpoints"

    async def start():

        session = create_session(
            state,
            db_path,
            root,
        )

        await reach_teacher(
            session,
            state,
        )

        request = session.pending_request

        return (
            request.request_id,

            request.data.review,
        )

    async def restore(
        expected,
    ):

        session = create_session(
            state,
            db_path,
            root,
        )

        await session.restore()

        request = session.pending_request

        assert isinstance(
            request.data,

            TeacherReviewRequest,
        )

        assert request.request_id == expected[0]

        assert request.data.review == expected[1]

        assert count_rows(
            db_path,
            "observations",
        ) == 2

        await respond(
            session,

            TeacherReviewResponse(
                decision="approved"
            ),
        )

        assert session.is_complete

        assert (
            session.final_state.teacher_review_decision
            == "approved"
        )

        status, snapshot = get_snapshot(
            db_path,

            state.investigation_id,
        )

        assert status == "completed"

        assert snapshot["accepted_guidance"]

        assert count_rows(
            db_path,
            "observations",
        ) == 2

        assert count_rows(
            db_path,
            "teacher_guidance",
        ) == 1

    with persistent_agent_mocks(state) as mocks:

        expected = asyncio.run(start())

        asyncio.run(
            restore(expected)
        )

        mocks[0][0].assert_called_once()

        mocks[0][1].assert_called_once()

        assert mocks[0][2].call_count == 2

        mocks[1].assert_called_once()

        mocks[2].assert_called_once()


def test_stale_request_id_is_rejected(
    db_path,
    tmp_path,
):

    state = prepare(db_path)

    root = tmp_path / "checkpoints"

    async def execute():

        session = create_session(
            state,
            db_path,
            root,
        )

        await session.start(state)

        old_request_id = (
            session.pending_request.request_id
        )

        await respond(
            session,
            "question_1",
        )

        with pytest.raises(
            ValueError,

            match="Stale or unknown request ID",
        ):

            await session.respond(
                request_id=old_request_id,

                response="question_1",
            )

    with persistent_agent_mocks(state):

        asyncio.run(execute())


def test_existing_checkpoint_prevents_restart(
    db_path,
    tmp_path,
):

    state = prepare(db_path)

    root = tmp_path / "checkpoints"

    async def execute():

        first = create_session(
            state,
            db_path,
            root,
        )

        await first.start(state)

        second = create_session(
            state,
            db_path,
            root,
        )

        with pytest.raises(
            ValueError,

            match="Checkpoint already exists",
        ):

            await second.start(state)

    with persistent_agent_mocks(state) as mocks:

        asyncio.run(execute())

        mocks[0][0].assert_called_once()


def test_missing_checkpoint_is_rejected(
    db_path,
    tmp_path,
):

    state = prepare(db_path)

    async def execute():

        session = create_session(
            state,

            db_path,

            tmp_path / "checkpoints",
        )

        with pytest.raises(
            ValueError,

            match="No investigation checkpoint",
        ):

            await session.restore()

    asyncio.run(execute())


def test_checkpoint_sessions_are_isolated(
    db_path,
    tmp_path,
):

    first_state = prepare(db_path)

    second_state = prepare(db_path)

    root = tmp_path / "checkpoints"

    async def start_first():

        session = create_session(
            first_state,
            db_path,
            root,
        )

        await session.start(
            first_state
        )

        return session.pending_request.request_id

    async def start_second():

        session = create_session(
            second_state,
            db_path,
            root,
        )

        await session.start(
            second_state
        )

        return session.pending_request.request_id

    with persistent_agent_mocks(first_state):

        first_id = asyncio.run(
            start_first()
        )

    with persistent_agent_mocks(second_state):

        second_id = asyncio.run(
            start_second()
        )

    assert first_id != second_id

    async def restore():

        first = create_session(
            first_state,
            db_path,
            root,
        )

        await first.restore()

        assert (
            first.pending_request.request_id
            == first_id
        )

        second = create_session(
            second_state,
            db_path,
            root,
        )

        await second.restore()

        assert (
            second.pending_request.request_id
            == second_id
        )

    asyncio.run(restore())
