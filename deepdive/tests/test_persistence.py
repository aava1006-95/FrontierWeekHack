
import pytest

from api.schemas.sensemaking import (
    ActivitySpec,
    ActivitySubmission,
)

from api.storage.database import (
    database_connection,
)

from api.storage.learning_store import (
    LearningStore,
    LITERACY_DIMENSIONS,
    DEMO_STUDENT_ID,
)

from test_sensemaking import make_activity


@pytest.fixture
def store(tmp_path):

    db_path = tmp_path / "test.db"

    learning_store = LearningStore(db_path)

    learning_store.ensure_demo_identities()

    learning_store.start_investigation(
        investigation_id="investigation_001",
        student_id=DEMO_STUDENT_ID,
        question="How does plastic affect marine animals?",
        prediction="Animals might mistake plastic for food.",
        passage="Plastic waste can travel into oceans.",
    )

    return learning_store


def submit(
    store,
    *,
    activity=None,
    event_id="event_001",
    selected="a",
    hint_used=False,
    first_attempt=True,
):

    if activity is None:
        activity = make_activity()

    submission = ActivitySubmission(
        activity_id=activity.id,
        selected_option_id=selected,
    )

    return store.record_activity(
        event_id=event_id,
        activity=activity,
        submission=submission,
        hint_used=hint_used,
        first_attempt=first_attempt,
    )


def vocabulary_profile(store):

    return store.get_learning_profile(
        DEMO_STUDENT_ID
    )["dimensions"]["vocabulary"]


def independent_activity(**updates):

    data = make_activity().model_dump()

    data.update({
        "type": "independent_exit",
        "support_mode": "independent",
        "hint": None,
        "learning_support": None,
    })

    data.update(updates)

    return ActivitySpec.model_validate(data)


def test_new_student_has_five_dimensions(store):

    profile = store.get_learning_profile(
        DEMO_STUDENT_ID
    )

    assert set(profile["dimensions"]) == set(
        LITERACY_DIMENSIONS
    )

    assert len(profile["dimensions"]) == 5

    for dimension in profile["dimensions"].values():

        assert dimension["total_observations"] == 0

        assert dimension["practice_attempts"] == 0

        assert dimension["independent_attempts"] == 0

        assert dimension["last_observed_at"] is None

    assert profile["teacher_guidance"] is None


def test_standard_activity_is_practice(store):

    assert submit(store) is True

    profile = vocabulary_profile(store)

    assert profile["practice_attempts"] == 1

    assert profile["practice_correct"] == 1

    assert profile["independent_attempts"] == 0


def test_hint_use_is_recorded(store):

    submit(store, hint_used=True)

    profile = vocabulary_profile(store)

    assert profile["hints_used"] == 1

    assert profile["practice_correct"] == 1

    assert profile["independent_correct"] == 0


def test_independent_activity_is_separate(store):

    submit(
        store,
        activity=independent_activity(),
    )

    profile = vocabulary_profile(store)

    assert profile["independent_attempts"] == 1

    assert profile["independent_correct"] == 1

    assert profile["practice_attempts"] == 0



def test_independent_activity_rejects_explicit_support(store):

    with pytest.raises(
        ValueError,

        match="Independent exit cannot contain learning support",
    ):

        independent_activity(
            learning_support=(
                "Ingestion means swallowing something."
            ),
        )

    profile = vocabulary_profile(store)

    assert profile["total_observations"] == 0

    assert profile["independent_attempts"] == 0

    assert profile["practice_attempts"] == 0


def test_explicit_support_is_recorded_as_practice(store):

    data = make_activity().model_dump()

    data["support_mode"] = "targeted"

    data["learning_support"] = (
        "Ingestion means swallowing something."
    )

    activity = ActivitySpec.model_validate(data)

    assert submit(store, activity=activity) is True

    profile = vocabulary_profile(store)

    assert profile["total_observations"] == 1

    assert profile["practice_attempts"] == 1

    assert profile["practice_correct"] == 1

    assert profile["independent_attempts"] == 0

    assert profile["independent_correct"] == 0


def test_repeated_attempt_is_not_independent(store):

    submit(
        store,
        activity=independent_activity(),
        first_attempt=False,
    )

    profile = vocabulary_profile(store)

    assert profile["practice_attempts"] == 1

    assert profile["independent_attempts"] == 0


def test_duplicate_event_does_not_inflate_profile(store):

    assert submit(store) is True

    assert submit(store) is False

    profile = vocabulary_profile(store)

    assert profile["total_observations"] == 1

    assert profile["practice_correct"] == 1


def test_conflicting_event_is_rejected(store):

    submit(store)

    with pytest.raises(ValueError):
        submit(store, selected="b")

    profile = vocabulary_profile(store)

    assert profile["total_observations"] == 1


def test_new_event_id_cannot_duplicate_activity(store):

    submit(store)

    with pytest.raises(ValueError):
        submit(store, event_id="event_002")

    assert vocabulary_profile(store)[
        "total_observations"
    ] == 1


def test_profile_survives_store_recreation(store):

    submit(store)

    reopened = LearningStore(store.db_path)

    reopened.ensure_demo_identities()

    profile = vocabulary_profile(reopened)

    assert profile["practice_attempts"] == 1

    assert profile["practice_correct"] == 1


def test_multiple_investigations_accumulate(store):

    submit(store)

    store.start_investigation(
        investigation_id="investigation_002",
        student_id=DEMO_STUDENT_ID,
        question="Where does ocean plastic come from?",
        prediction="Rivers may carry plastic.",
        passage="Rivers transport waste.",
    )

    data = make_activity().model_dump()

    data["investigation_id"] = "investigation_002"

    activity = ActivitySpec.model_validate(data)

    submit(
        store,
        activity=activity,
        event_id="event_002",
        selected="b",
    )

    profile = vocabulary_profile(store)

    assert profile["total_observations"] == 2

    assert profile["practice_attempts"] == 2

    assert profile["practice_correct"] == 1


def test_actual_activity_and_response_are_saved(store):

    submit(store, selected="b")

    with database_connection(store.db_path) as db:

        row = db.execute(
            """
            SELECT
                a.activity_json,
                a.guidance_version,
                o.selected_option_id,
                o.result
            FROM activities a
            JOIN observations o
                ON a.investigation_id = o.investigation_id
                AND a.activity_id = o.activity_id
            """
        ).fetchone()

    saved_activity = ActivitySpec.model_validate_json(
        row["activity_json"]
    )

    assert saved_activity.prompt == make_activity().prompt

    assert row["selected_option_id"] == "b"

    assert row["result"] == "incorrect"

    assert row["guidance_version"] == 0


def test_invalid_submission_is_not_saved(store):

    with pytest.raises(ValueError):
        submit(store, selected="invalid")

    assert vocabulary_profile(store)[
        "total_observations"
    ] == 0

    with database_connection(store.db_path) as db:

        count = db.execute(
            "SELECT COUNT(*) FROM activities"
        ).fetchone()[0]

    assert count == 0


def test_unknown_guidance_version_is_rejected(store):

    data = make_activity().model_dump()

    data["guidance_version"] = 99

    activity = ActivitySpec.model_validate(data)

    with pytest.raises(ValueError):
        submit(store, activity=activity)

    assert vocabulary_profile(store)[
        "total_observations"
    ] == 0


def test_investigation_completion_is_idempotent(store):

    state = {
        "investigation_id": "investigation_001",
        "question_shared": False,
    }

    assert store.complete_investigation(
        investigation_id="investigation_001",
        state=state,
    ) is True

    assert store.complete_investigation(
        investigation_id="investigation_001",
        state=state,
    ) is False

    with pytest.raises(ValueError):
        submit(store)
