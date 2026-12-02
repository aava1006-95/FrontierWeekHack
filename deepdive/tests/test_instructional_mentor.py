
import json

from contextlib import contextmanager

from copy import deepcopy

from types import SimpleNamespace

import pytest

from api.agents import mentor

from api.storage.instructional_profile import (
    InstructionalProfileStore,
)

from api.storage.instructional_memory import (
    summarize_instructional_profile,
)

from api.storage.learning_store import (
    DEMO_STUDENT_ID,
)

from test_probe_workflow import (
    store,
    execute_sequence,
    make_distinct_scaffold,
    INVESTIGATION_ID,
)

from test_probe_validation import (
    make_activity,
    make_transfer,
    make_evidence,
)


def make_brief():

    return {
        "investigation_id": INVESTIGATION_ID,

        "investigation_summary": (
            "The student practiced interpreting "
            "a word in different contexts."
        ),

        "strengths": [
            {
                "skill": "vocabulary",

                "observation_ids": [
                    "activity_003"
                ],

                "summary": (
                    "The student selected the "
                    "expected answer in a new example."
                ),

                "confidence": "limited",
            }
        ],

        "support_opportunities": [
            {
                "skill": "vocabulary",

                "observation_ids": [
                    "activity_001"
                ],

                "summary": (
                    "Offer another opportunity "
                    "to interpret a word in context."
                ),

                "confidence": "limited",
            }
        ],

        "recommendation": {
            "target_skill": "vocabulary",

            "strategy": (
                "Use contextual vocabulary examples."
            ),

            "suggested_activity": (
                "Practice another word in two "
                "different reading contexts."
            ),

            "rationale": (
                "Collect another observation "
                "under recorded support conditions."
            ),
        },

        "suggested_guidance": (
            "Provide short vocabulary activities "
            "using different contexts."
        ),

        "limitations": [
            "Answer selections do not establish mastery."
        ],

        "requires_teacher_approval": True,
    }


def install_fake_mentor(
    monkeypatch,
    outputs,
):

    calls = []

    class FakeResponses:

        def create(self, *, input):

            payload = json.loads(input)

            calls.append(
                deepcopy(payload)
            )

            return SimpleNamespace(
                status="completed",

                output_text=json.dumps(
                    outputs[len(calls) - 1]
                ),
            )

    class FakeProject:

        @contextmanager
        def get_openai_client(
            self,
            *,
            agent_name,
        ):

            assert agent_name == "deepdive-mentor"

            yield SimpleNamespace(
                responses=FakeResponses()
            )

    @contextmanager
    def fake_project_client():

        yield FakeProject()

    monkeypatch.setattr(
        mentor,

        "create_project_client",

        fake_project_client,
    )

    return calls


def make_investigation(
    monkeypatch,
    store,
):

    profiles = InstructionalProfileStore(
        store.db_path
    )

    before = summarize_instructional_profile(
        profiles.get_profile(
            student_id=DEMO_STUDENT_ID
        )
    )

    state, _ = execute_sequence(
        monkeypatch,

        store,

        outputs=[
            make_activity(),

            make_distinct_scaffold(),

            make_transfer(),
        ],

        answers=["2", "1", "1"],
    )

    state.update({
        "investigation_id": INVESTIGATION_ID,

        "question": {
            "question": (
                "What happens to plastic in rivers?"
            )
        },

        "prediction": (
            "Some plastic might stay in rivers."
        ),

        "evidence": make_evidence().model_dump(
            mode="json"
        ),

        "instructional_memory_before": before,

        "instructional_memory_after": (
            summarize_instructional_profile(
                profiles.get_profile(
                    student_id=DEMO_STUDENT_ID
                )
            )
        ),
    })

    return state


def test_mentor_receives_instructional_history(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    calls = install_fake_mentor(
        monkeypatch,
        [make_brief()],
    )

    mentor.generate_mentor_brief(
        state
    )

    payload = calls[0]

    assert payload[
        "previous_instructional_history"
    ]["summary"]["instructional_events"] == 0

    assert payload[
        "updated_instructional_history"
    ]["summary"]["instructional_events"] == 3


def test_mentor_receives_actual_activity_design(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    calls = install_fake_mentor(
        monkeypatch,
        [make_brief()],
    )

    mentor.generate_mentor_brief(
        state
    )

    design = calls[0][
        "activity_context"
    ][0]["activity_design"]

    assert design["target_word"] == "retain"

    assert design["material"]["text"] == (
        "Some rivers retain plastic."
    )


def test_mentor_receives_probe_stages(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    calls = install_fake_mentor(
        monkeypatch,
        [make_brief()],
    )

    mentor.generate_mentor_brief(
        state
    )

    stages = [
        activity["probe_plan"]["stage"]

        for activity in calls[0][
            "activity_context"
        ]
    ]

    assert stages == [
        "initial_probe",

        "scaffolded_application",

        "transfer_check",
    ]


def test_mentor_receives_transfer_conditions(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    calls = install_fake_mentor(
        monkeypatch,
        [make_brief()],
    )

    mentor.generate_mentor_brief(
        state
    )

    transfer = calls[0][
        "activity_context"
    ][-1]

    assert transfer["activity_type"] == (
        "independent_exit"
    )

    assert transfer["support_mode"] == (
        "independent"
    )

    assert transfer["learning_support"] is None

    assert transfer["hint_used"] is False

    assert transfer["result"] == "correct"


def test_mentor_planning_context_is_compact(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    calls = install_fake_mentor(
        monkeypatch,
        [make_brief()],
    )

    mentor.generate_mentor_brief(
        state
    )

    entry = calls[0]["activity_planning"][0]

    assert "support_focus" not in entry

    assert "probe_plan" not in entry

    assert entry["target_skill"] == "vocabulary"


def test_mentor_receives_interpretation_limits(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    calls = install_fake_mentor(
        monkeypatch,
        [make_brief()],
    )

    mentor.generate_mentor_brief(
        state
    )

    constraints = " ".join(
        calls[0]["interpretation_constraints"]
    )

    assert "caused" in constraints

    assert "mastery" in constraints

    assert "again" in constraints


def test_historical_observation_reference_rejected(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    invalid = make_brief()

    invalid["strengths"][0][
        "observation_ids"
    ] = ["historical_activity"]

    calls = install_fake_mentor(
        monkeypatch,
        [invalid, invalid],
    )

    with pytest.raises(
        RuntimeError,

        match="Mentor brief validation failed",
    ):

        mentor.generate_mentor_brief(
            state
        )

    assert len(calls) == 2

    assert "Unknown observation ID" in (
        calls[1]["repair_instruction"]
    )


def test_teacher_approval_remains_required(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    install_fake_mentor(
        monkeypatch,
        [make_brief()],
    )

    brief = mentor.generate_mentor_brief(
        state
    )

    assert brief.requires_teacher_approval is True


def test_legacy_mentor_context_remains_supported(
    monkeypatch,
    store,
):

    state = make_investigation(
        monkeypatch,
        store,
    )

    state.pop(
        "instructional_memory_before"
    )

    state.pop(
        "instructional_memory_after"
    )

    state.pop("probe_policy")

    for event in state["learning_events"]:

        event.pop("probe_plan")

        event["activity"].pop("design")

    calls = install_fake_mentor(
        monkeypatch,
        [make_brief()],
    )

    mentor.generate_mentor_brief(
        state
    )

    assert calls[0][
        "previous_instructional_history"
    ] is None

    assert calls[0][
        "activity_context"
    ][0]["activity_design"] is None
