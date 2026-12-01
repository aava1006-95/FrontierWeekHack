
import json

import pytest

from api.storage.database import database_connection

from api.storage.learning_store import (
    LearningStore,
    DEMO_STUDENT_ID,
)

from api.storage.learning_memory import (
    summarize_learning_profile,
    build_history_context,
)

from api.schemas.sensemaking import ActivitySubmission

from test_sensemaking import make_activity


@pytest.fixture
def store(tmp_path):

    store = LearningStore(
        tmp_path / "memory.db"
    )

    store.ensure_demo_identities()

    store.start_investigation(
        investigation_id="investigation_001",
        student_id=DEMO_STUDENT_ID,
        question="How does plastic affect animals?",
        prediction="Animals might swallow plastic.",
        passage="Plastic enters oceans.",
    )

    return store


def test_memory_has_no_student_identity(store):

    profile = store.get_learning_profile(
        DEMO_STUDENT_ID
    )

    memory = summarize_learning_profile(profile)

    assert len(memory["dimensions"]) == 5

    assert "student_id" not in memory

    assert "display_name" not in memory

    assert DEMO_STUDENT_ID not in json.dumps(memory)


def test_unobserved_skill_has_no_inferred_rating(store):

    profile = store.get_learning_profile(
        DEMO_STUDENT_ID
    )

    memory = summarize_learning_profile(profile)

    context = build_history_context(
        memory,
        "vocabulary",
    )

    assert "No previous observations" in context

    assert "Do not assume" in context


def test_history_reflects_recorded_practice(store):

    activity = make_activity()

    submission = ActivitySubmission(
        activity_id=activity.id,
        selected_option_id="a",
    )

    store.record_activity(
        event_id="event_001",
        activity=activity,
        submission=submission,
        hint_used=True,
    )

    profile = store.get_learning_profile(
        DEMO_STUDENT_ID
    )

    memory = summarize_learning_profile(profile)

    vocabulary = memory["dimensions"][
        "vocabulary"
    ]

    assert vocabulary["practice_responses"] == 1

    assert vocabulary[
        "practice_answer_key_matches"
    ] == 1

    assert vocabulary["independent_responses"] == 0

    assert vocabulary["hints_used"] == 1

    context = build_history_context(
        memory,
        "vocabulary",
    )

    assert "1 practice responses" in context

    assert "Do not infer mastery" in context


def test_checkpoint_survives_store_recreation(store):

    state = {
        "research_status": "insufficient",
        "observations": [],
    }

    store.save_checkpoint(
        investigation_id="investigation_001",
        state=state,
    )

    reopened = LearningStore(store.db_path)

    with database_connection(reopened.db_path) as db:

        row = db.execute(
            """
            SELECT status, state_json
            FROM investigations
            WHERE investigation_id = ?
            """,
            ("investigation_001",),
        ).fetchone()

    assert row["status"] == "started"

    assert json.loads(row["state_json"]) == state


def test_checkpoint_cannot_change_closed_session(store):

    store.complete_investigation(
        investigation_id="investigation_001",
        state={"stop_reason": "research_blocked"},
        status="blocked",
    )

    with pytest.raises(ValueError):

        store.save_checkpoint(
            investigation_id="investigation_001",
            state={"unexpected": True},
        )


def test_incomplete_investigation_retains_activity(store):

    activity = make_activity()

    store.record_activity(
        event_id="event_001",
        activity=activity,
        submission=ActivitySubmission(
            activity_id=activity.id,
            selected_option_id="a",
        ),
    )

    store.complete_investigation(
        investigation_id="investigation_001",
        state={"stop_reason": "workflow_error"},
        status="incomplete",
    )

    profile = store.get_learning_profile(
        DEMO_STUDENT_ID
    )

    assert profile["dimensions"]["vocabulary"][
        "total_observations"
    ] == 1


def test_sharing_decision_is_checkpointed(store):

    store.save_checkpoint(
        investigation_id="investigation_001",
        state={"question_shared": True},
        question_shared=True,
    )

    with database_connection(store.db_path) as db:

        row = db.execute(
            """
            SELECT question_shared
            FROM investigations
            WHERE investigation_id = ?
            """,
            ("investigation_001",),
        ).fetchone()

    assert row["question_shared"] == 1
