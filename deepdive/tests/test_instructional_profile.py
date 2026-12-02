
import json

import pytest

from api.schemas.sensemaking import (
    ActivitySpec,
    ActivitySubmission,
)

from api.storage.database import (
    database_connection,
)

from api.storage.instructional_profile import (
    InstructionalProfileStore,
)

from api.storage.learning_store import (
    LearningStore,
    DEMO_STUDENT_ID,
)

from test_probe_validation import (
    make_activity,
    make_transfer,
)

from test_probe_workflow import (
    store,
    execute_sequence,
    make_distinct_scaffold,
    INVESTIGATION_ID,
)


def get_profile(store):

    return InstructionalProfileStore(
        store.db_path
    ).get_profile(
        student_id=DEMO_STUDENT_ID
    )


def run_supported_sequence(
    monkeypatch,
    store,
    answers=None,
):

    return execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),

            make_transfer(),
        ],

        answers=(
            ["2", "1", "1"]

            if answers is None

            else answers
        ),
    )


def test_empty_instructional_profile(store):

    profile = get_profile(store)

    assert profile["summary"][
        "instructional_events"
    ] == 0

    assert profile["strategy_history"] == {}

    assert profile["linked_transfers"] == []


def test_unknown_student_is_rejected(store):

    with pytest.raises(
        ValueError,

        match="Unknown student",
    ):

        InstructionalProfileStore(
            store.db_path
        ).get_profile(
            student_id="unknown_student"
        )


def test_all_probe_stages_are_recorded(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    profile = get_profile(store)

    assert profile["summary"][
        "instructional_events"
    ] == 3

    assert [
        event["stage"]

        for event in profile["instructional_events"]
    ] == [
        "initial_probe",

        "scaffolded_application",

        "transfer_check",
    ]


def test_teaching_strategy_is_preserved(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    history = get_profile(store)[
        "strategy_history"
    ]

    strategy = history[
        "contextual_word_example"
    ]

    assert strategy["applications"] == 1

    assert strategy["answer_key_matches"] == 1


def test_teaching_support_is_preserved(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    events = get_profile(store)[
        "instructional_events"
    ]

    scaffold = events[1]

    assert scaffold["teaching_provided"] is True

    assert "Retain means" in (
        scaffold["learning_support"]
    )

    assert events[2]["teaching_provided"] is False


def test_transfer_response_is_linked_to_scaffold(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    profile = get_profile(store)

    assert profile["summary"][
        "linked_scaffold_transfer_sequences"
    ] == 1

    link = profile["linked_transfers"][0]

    assert link["scaffold_activity_id"] == (
        "activity_002"
    )

    assert link["transfer_activity_id"] == (
        "activity_003"
    )

    assert link["transfer_result"] == "correct"


def test_transfer_counts_are_separate(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    strategy = get_profile(store)[
        "strategy_history"
    ][
        "contextual_word_example"
    ]

    assert strategy[
        "linked_transfer_responses"
    ] == 1

    assert strategy[
        "linked_transfer_matches"
    ] == 1


def test_unsuccessful_transfer_is_preserved(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,

        answers=["2", "1", "2"],
    )

    profile = get_profile(store)

    strategy = profile["strategy_history"][
        "contextual_word_example"
    ]

    assert strategy["answer_key_matches"] == 1

    assert strategy[
        "linked_transfer_responses"
    ] == 1

    assert strategy[
        "linked_transfer_matches"
    ] == 0

    assert profile["linked_transfers"][0][
        "transfer_result"
    ] == "incorrect"


def test_direct_transfer_has_no_scaffold_link(
    monkeypatch,
    store,
):

    execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_transfer(),
        ],

        answers=["1", "1"],
    )

    profile = get_profile(store)

    assert profile["summary"][
        "transfer_checks"
    ] == 1

    assert profile["strategy_history"] == {}

    assert profile["linked_transfers"] == []


def test_unsuccessful_scaffold_is_preserved(
    monkeypatch,
    store,
):

    execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),
        ],

        answers=["2", "2"],
    )

    profile = get_profile(store)

    strategy = profile["strategy_history"][
        "contextual_word_example"
    ]

    assert strategy["applications"] == 1

    assert strategy["unexpected_responses"] == 1

    assert strategy["answer_key_matches"] == 0

    assert strategy[
        "linked_transfer_responses"
    ] == 0


def test_hint_usage_is_preserved(
    monkeypatch,
    store,
):

    execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),
        ],

        answers=["h", "1", "2"],
    )

    events = get_profile(store)[
        "instructional_events"
    ]

    assert events[0]["hint_used"] is True


def test_legacy_observation_not_assigned_strategy(store):

    data = make_activity()

    del data["design"]

    activity = ActivitySpec.model_validate(
        data
    )

    store.record_activity(
        event_id="legacy_event",

        activity=activity,

        submission=ActivitySubmission(
            activity_id=activity.id,

            selected_option_id="a",
        ),
    )

    profile = get_profile(store)

    assert profile["summary"][
        "legacy_observations"
    ] == 1

    assert profile["summary"][
        "instructional_events"
    ] == 0

    assert profile["strategy_history"] == {}


def test_missing_probe_metadata_is_reported(
    monkeypatch,
    store,
):

    execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_transfer(),
        ],

        answers=["1", "1"],
    )

    with database_connection(
        store.db_path
    ) as db:

        row = db.execute(
            """
            SELECT state_json

            FROM investigations

            WHERE investigation_id = ?
            """,

            (INVESTIGATION_ID,),
        ).fetchone()

    state = json.loads(
        row["state_json"]
    )

    state["activity_planning"].pop()

    store.save_checkpoint(
        investigation_id=INVESTIGATION_ID,

        state=state,
    )

    profile = get_profile(store)

    assert profile["summary"][
        "observations_missing_probe_metadata"
    ] == 1

    assert profile["summary"][
        "instructional_events"
    ] == 1


def test_profile_survives_store_recreation(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    original = get_profile(store)

    reopened = LearningStore(
        store.db_path
    )

    assert get_profile(reopened) == original


def test_profile_is_student_scoped(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    with database_connection(
        store.db_path
    ) as db:

        db.execute(
            """
            INSERT INTO students (
                student_id,
                display_name
            )

            VALUES (?, ?)
            """,

            (
                "another_student",

                "Another Student",
            ),
        )

    other = InstructionalProfileStore(
        store.db_path
    ).get_profile(
        student_id="another_student"
    )

    assert other["instructional_events"] == []

    assert other["strategy_history"] == {}


def test_repeated_profile_reads_are_stable(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    assert get_profile(store) == get_profile(store)


def test_profile_does_not_change_learning_counts(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    before = store.get_learning_profile(
        DEMO_STUDENT_ID
    )

    get_profile(store)

    after = store.get_learning_profile(
        DEMO_STUDENT_ID
    )

    assert before == after


def test_profile_includes_interpretation_limits(
    monkeypatch,
    store,
):

    run_supported_sequence(
        monkeypatch,

        store,
    )

    limitations = " ".join(
        get_profile(store)["limitations"]
    )

    assert "caused" in limitations

    assert "mastery" in limitations

    assert "learning difficulty" in limitations
