
import json

from contextlib import contextmanager

from copy import deepcopy

from types import SimpleNamespace

import pytest

from api.agents import sensemaking

from api.schemas.sensemaking import ActivitySpec

from test_probe_validation import (
    PASSAGE,
    PASSAGE_ID,
    make_evidence,
    make_initial_probe,
    make_followup_probe,
    make_activity,
    make_transfer,
)


class FakeResponses:

    def __init__(self, outputs):

        self.outputs = outputs

        self.calls = []


    def create(self, *, input):

        payload = json.loads(input)

        self.calls.append(
            deepcopy(payload)
        )

        index = len(self.calls) - 1

        output = deepcopy(
            self.outputs[index]
        )

        if isinstance(output, str):

            return SimpleNamespace(
                status="completed",

                output_text=output,
            )

        output["id"] = payload["activity_id"]

        output["investigation_id"] = (
            payload["investigation_id"]
        )

        return SimpleNamespace(
            status="completed",

            output_text=json.dumps(output),
        )


def install_fake_client(
    monkeypatch,
    outputs,
):

    responses = FakeResponses(outputs)

    client = SimpleNamespace(
        responses=responses
    )

    class FakeProject:

        @contextmanager
        def get_openai_client(
            self,
            *,
            agent_name,
        ):

            assert agent_name == (
                "deepdive-sensemaking"
            )

            yield client

    @contextmanager
    def fake_project_client():

        yield FakeProject()

    monkeypatch.setattr(
        sensemaking,

        "create_project_client",

        fake_project_client,
    )

    return responses


def generate(
    *,
    probe=None,
    previous=None,
    support_mode="standard",
    target_skill="vocabulary",
):

    return sensemaking.generate_activity(
        investigation_id="investigation_001",

        passage=PASSAGE,

        passage_id=PASSAGE_ID,

        question=(
            "What happens to plastic in rivers?"
        ),

        prediction=(
            "Some plastic might stay in the river."
        ),

        evidence=make_evidence(),

        target_skill=target_skill,

        support_mode=support_mode,

        probe_plan=probe,

        previous_activities=previous,
    )


def test_initial_probe_generation(monkeypatch):

    fake = install_fake_client(
        monkeypatch,

        [make_activity()],
    )

    result = generate(
        probe=make_initial_probe()
    )

    assert result.design.target_word == "retain"

    assert len(fake.calls) == 1

    assert fake.calls[0]["probe_plan"]["stage"] == (
        "initial_probe"
    )


def test_instructional_contract_sent_to_agent(
    monkeypatch,
):

    fake = install_fake_client(
        monkeypatch,

        [make_activity()],
    )

    generate(
        probe=make_initial_probe()
    )

    contract = fake.calls[0][
        "probe_plan"
    ][
        "instructional_contract"
    ]

    assert contract["operation"] == (
        "interpret_word_meaning"
    )


def test_transfer_generation(monkeypatch):

    fake = install_fake_client(
        monkeypatch,

        [make_transfer()],
    )

    result = generate(
        probe=make_followup_probe(),

        previous=[
            ActivitySpec.model_validate(
                make_activity()
            )
        ],

        support_mode="independent",
    )

    assert result.type == "independent_exit"

    assert result.hint is None

    assert result.learning_support is None

    assert result.evidence_ids == []

    assert result.passage_ids == []

    assert len(fake.calls) == 1


def test_previous_material_sent_to_agent(
    monkeypatch,
):

    fake = install_fake_client(
        monkeypatch,

        [make_transfer()],
    )

    generate(
        probe=make_followup_probe(),

        previous=[
            ActivitySpec.model_validate(
                make_activity()
            )
        ],

        support_mode="independent",
    )

    previous = fake.calls[0][
        "previous_activities"
    ][0]

    assert previous["design"]["target_word"] == (
        "retain"
    )

    assert previous["design"]["material"]["text"] == (
        "Some rivers retain plastic."
    )


def test_invalid_probe_response_is_repaired(
    monkeypatch,
):

    invalid = make_activity()

    invalid["prompt"] = (
        "Where does plastic travel?"
    )

    fake = install_fake_client(
        monkeypatch,

        [
            invalid,

            make_activity(),
        ],
    )

    result = generate(
        probe=make_initial_probe()
    )

    assert len(fake.calls) == 2

    assert "repair_instruction" in fake.calls[1]

    assert "target word" in fake.calls[1][
        "repair_instruction"
    ]

    assert result.design.target_word == "retain"


def test_repeated_invalid_response_fails(
    monkeypatch,
):

    invalid = make_activity()

    invalid["design"] = None

    fake = install_fake_client(
        monkeypatch,

        [
            invalid,

            invalid,
        ],
    )

    with pytest.raises(
        RuntimeError,

        match="Activity validation failed",
    ):

        generate(
            probe=make_initial_probe()
        )

    assert len(fake.calls) == 2


def test_invalid_json_can_be_repaired(
    monkeypatch,
):

    fake = install_fake_client(
        monkeypatch,

        [
            "not valid JSON",

            make_activity(),
        ],
    )

    result = generate(
        probe=make_initial_probe()
    )

    assert result.design is not None

    assert len(fake.calls) == 2


def test_independent_mode_requires_probe(
    monkeypatch,
):

    fake = install_fake_client(
        monkeypatch,

        [],
    )

    with pytest.raises(
        ValueError,

        match="Independent mode requires",
    ):

        generate(
            support_mode="independent"
        )

    assert fake.calls == []


def test_probe_skill_mismatch_prevents_agent_call(
    monkeypatch,
):

    fake = install_fake_client(
        monkeypatch,

        [],
    )

    with pytest.raises(
        ValueError,

        match="Target skill does not match",
    ):

        generate(
            probe=make_initial_probe(),

            target_skill="evidence_organization",
        )

    assert fake.calls == []


def test_probe_mode_mismatch_prevents_agent_call(
    monkeypatch,
):

    fake = install_fake_client(
        monkeypatch,

        [],
    )

    with pytest.raises(
        ValueError,

        match="Support mode does not match",
    ):

        generate(
            probe=make_initial_probe(),

            support_mode="targeted",
        )

    assert fake.calls == []


def test_missing_previous_activity_prevents_agent_call(
    monkeypatch,
):

    fake = install_fake_client(
        monkeypatch,

        [],
    )

    with pytest.raises(
        ValueError,

        match="Previous probe activity not found",
    ):

        generate(
            probe=make_followup_probe(),

            support_mode="independent",
        )

    assert fake.calls == []


def test_legacy_generation_remains_available(
    monkeypatch,
):

    legacy = make_activity()

    del legacy["design"]

    fake = install_fake_client(
        monkeypatch,

        [legacy],
    )

    result = generate()

    assert result.design is None

    assert result.type == "select"

    assert fake.calls[0]["probe_plan"] is None
