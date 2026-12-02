
from copy import deepcopy

from types import SimpleNamespace

import pytest

from api.schemas.sensemaking import ActivitySpec

from api.storage.database import (
    database_connection,
)

from api.storage.learning_store import (
    LearningStore,
    DEMO_STUDENT_ID,
)

from api.storage.learning_memory import (
    summarize_learning_profile,
)

from api.planning.learning_planner import (
    build_learning_plan,
)

from api.workflows import investigation

from test_probe_validation import (
    make_activity,
    make_transfer,
    make_scaffold,
    make_evidence,
    PASSAGE_ID,
)


INVESTIGATION_ID = "investigation_001"


@pytest.fixture
def store(tmp_path):

    learning_store = LearningStore(
        tmp_path / "probe_workflow.db"
    )

    learning_store.ensure_demo_identities()

    learning_store.start_investigation(
        investigation_id=INVESTIGATION_ID,

        student_id=DEMO_STUDENT_ID,

        question=(
            "What happens to plastic in rivers?"
        ),

        prediction=(
            "Some plastic might stay in rivers."
        ),

        passage=investigation.DEMO_PASSAGE,
    )

    return learning_store



def make_distinct_scaffold():

    data = make_scaffold()

    data["design"]["material"]["text"] = (
        "Some containers retain rainwater "
        "even after the rain stops."
    )

    data["learning_support"] = (
        "Retain means keeping something "
        "rather than releasing it. "
        "Think about water staying in a container."
    )

    return data

def execute_sequence(
    monkeypatch,
    store,
    *,
    outputs,
    answers,
    budget=3,
):

    memory = summarize_learning_profile(
        store.get_learning_profile(
            DEMO_STUDENT_ID
        )
    )

    plan = build_learning_plan(
        learning_memory=memory,

        curriculum_objective=(
            "Interpret word meanings in context."
        ),

        eligible_skills=["vocabulary"],

        max_activities=budget,
    )

    question = SimpleNamespace(
        question=(
            "What happens to plastic in rivers?"
        ),

        passage_id=PASSAGE_ID,
    )

    calls = []

    def fake_generate_activity(**kwargs):

        calls.append(kwargs)

        index = len(calls) - 1

        data = deepcopy(
            outputs[index]
        )

        data["id"] = (
            f"activity_{index + 1:03}"
        )

        data["investigation_id"] = (
            INVESTIGATION_ID
        )

        return ActivitySpec.model_validate(
            data
        )

    monkeypatch.setattr(
        investigation,

        "generate_activity",

        fake_generate_activity,
    )

    answer_iterator = iter(answers)

    monkeypatch.setattr(
        "builtins.input",

        lambda prompt="": next(
            answer_iterator
        ),
    )

    state = {
        "investigation_id": INVESTIGATION_ID,

        "activity_planning": [],

        "learning_events": [],

        "observations": [],
    }

    result = investigation.run_adaptive_learning(
        investigation_id=INVESTIGATION_ID,

        selected_question=question,

        prediction=(
            "Some plastic might stay in rivers."
        ),

        evidence=make_evidence(),

        store=store,

        learning_memory=memory,

        investigation=state,

        learning_plan=plan,
    )

    return result, calls


def vocabulary_profile(store):

    return store.get_learning_profile(
        DEMO_STUDENT_ID
    )["dimensions"]["vocabulary"]


def test_correct_response_routes_to_transfer(
    monkeypatch,
    store,
):

    result, calls = execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_transfer(),
        ],

        answers=["1", "1"],
    )

    stages = [
        call["probe_plan"].stage

        for call in calls
    ]

    assert stages == [
        "initial_probe",

        "transfer_check",
    ]

    assert len(result["observations"]) == 2

    assert result["stop_reason"] == (
        "transfer_check_completed"
    )


def test_incorrect_response_routes_to_scaffold(
    monkeypatch,
    store,
):

    result, calls = execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),

            make_transfer(),
        ],

        answers=["2", "1", "1"],
    )

    stages = [
        call["probe_plan"].stage

        for call in calls
    ]

    assert stages == [
        "initial_probe",

        "scaffolded_application",

        "transfer_check",
    ]

    assert len(result["observations"]) == 3


def test_scaffold_and_transfer_preserve_skill(
    monkeypatch,
    store,
):

    result, calls = execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),

            make_transfer(),
        ],

        answers=["2", "1", "1"],
    )

    assert {
        item["target_skill"]

        for item in calls
    } == {"vocabulary"}

    assert {
        item["skill"]

        for item in result["observations"]
    } == {"vocabulary"}


def test_independent_transfer_is_persisted_separately(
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

    profile = vocabulary_profile(
        store
    )

    assert profile["total_observations"] == 2

    assert profile["practice_attempts"] == 1

    assert profile["practice_correct"] == 1

    assert profile["independent_attempts"] == 1

    assert profile["independent_correct"] == 1


def test_scaffold_response_is_practice(
    monkeypatch,
    store,
):

    execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),

            make_transfer(),
        ],

        answers=["2", "1", "1"],
    )

    profile = vocabulary_profile(
        store
    )

    assert profile["total_observations"] == 3

    assert profile["practice_attempts"] == 2

    assert profile["practice_correct"] == 1

    assert profile["independent_attempts"] == 1

    assert profile["independent_correct"] == 1


def test_hint_usage_routes_to_scaffold(
    monkeypatch,
    store,
):

    result, calls = execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),
        ],

        answers=["h", "1", "2"],
    )

    assert calls[1]["probe_plan"].stage == (
        "scaffolded_application"
    )

    assert calls[1]["probe_plan"].selection_reason == (
        "hint_supported_response"
    )

    assert result["observations"][0]["hint_used"]

    assert vocabulary_profile(store)[
        "hints_used"
    ] == 1


def test_unsuccessful_scaffold_ends_sequence(
    monkeypatch,
    store,
):

    result, calls = execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),
        ],

        answers=["2", "2"],
    )

    assert len(calls) == 2

    assert result["stop_reason"] == (
        "scaffold_sequence_completed"
    )

    assert vocabulary_profile(store)[
        "independent_attempts"
    ] == 0


def test_activity_budget_is_enforced(
    monkeypatch,
    store,
):

    result, calls = execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),
        ],

        answers=["2", "1"],

        budget=2,
    )

    assert len(calls) == 2

    assert result["stop_reason"] == (
        "activity_limit"
    )


def test_probe_decisions_are_checkpointed(
    monkeypatch,
    store,
):

    import json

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

    assert state["probe_policy"] == "probe_v1"

    assert len(
        state["activity_planning"]
    ) == 2

    assert state["learning_events"][1][
        "probe_plan"
    ]["stage"] == "transfer_check"

    assert state["stop_reason"] == (
        "transfer_check_completed"
    )


def test_partial_research_preserves_instructional_goal(
    monkeypatch,
    store,
):

    result, calls = execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_transfer(),
        ],

        answers=["1", "1"],
    )

    focus = calls[0]["support_focus"]

    assert "meaning of an important word" in focus

    assert "Research limitations" in focus

    assert "unresolved research gaps" in focus


def test_constructed_material_is_displayed(
    monkeypatch,
    store,
    capsys,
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

    output = capsys.readouterr().out

    assert "FROM OUR DISCOVERIES" in output

    assert "LET'S TRY AN EXAMPLE" in output

    assert "Some sponges retain water" in output


def test_invalid_transfer_is_not_delivered_or_saved(
    monkeypatch,
    store,
):

    invalid = make_transfer()

    invalid["design"]["material"]["text"] = (
        "Some rivers retain plastic."
    )

    with pytest.raises(
        ValueError,

        match="reuses previously",
    ):

        execute_sequence(
            monkeypatch,

            store,

            outputs=[
                make_activity(),

                invalid,
            ],

            answers=["1"],
        )

    profile = vocabulary_profile(
        store
    )

    assert profile["total_observations"] == 1

    assert profile["independent_attempts"] == 0
