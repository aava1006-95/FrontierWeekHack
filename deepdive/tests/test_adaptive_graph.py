
import asyncio

from unittest.mock import patch

import pytest

from api.schemas.sensemaking import ActivitySpec

from api.orchestration.state_updates import (
    update_state,
)

from api.orchestration.adaptive_graph import (
    run_adaptive_test_workflow,
)

from test_curiosity_executor import (
    make_prepared_state,
    make_questions,
)

from test_research_executor import (
    make_research_evidence,
)

from test_sensemaking_executor import (
    make_initial_activity,
)


def make_scaffold_activity(state):

    payload = make_initial_activity(
        state
    ).model_dump(mode="python")

    payload.update({
        "id": "activity_scaffold",

        "support_mode": "targeted",

        "learning_support": (
            "Things that travel go somewhere else. "
            "Think about a bus going between towns."
        ),

        "prompt": (
            "What does travel mean in this example?"
        ),

        "passage_ids": [],

        "evidence_ids": [],

        "hint": (
            "Think about the journey between towns."
        ),
    })

    payload["design"]["material"] = {
        "origin": "instructional_example",

        "text": (
            "Buses travel between towns every day."
        ),
    }

    payload["design"]["answer_justification"] = (
        "The buses go from one town to another."
    )

    return ActivitySpec.model_validate(
        payload
    )


def make_transfer_activity(state):

    payload = make_initial_activity(
        state
    ).model_dump(mode="python")

    payload.update({
        "id": "activity_transfer",

        "type": "independent_exit",

        "support_mode": "independent",

        "learning_support": None,

        "hint": None,

        "passage_ids": [],

        "evidence_ids": [],

        "prompt": (
            "What does travel mean here?"
        ),

        "options": [
            {
                "id": "a",

                "text": "Remain in one location.",
            },

            {
                "id": "b",

                "text": "Go from one place to another.",
            },

            {
                "id": "c",

                "text": "Change into a different object.",
            },
        ],

        "answer_key": "b",

        "feedback_by_option": {
            "a": "Think about the journey described.",

            "b": "Correct.",

            "c": "The sentence describes movement.",
        },
    })

    payload["design"]["material"] = {
        "origin": "instructional_example",

        "text": (
            "Some birds travel long distances "
            "during winter."
        ),
    }

    payload["design"]["answer_justification"] = (
        "The birds move across long distances."
    )

    return ActivitySpec.model_validate(
        payload
    )


def execute_graph(
    *,
    responses,
    evidence=None,
    max_activities=3,
):

    state = make_prepared_state()

    plan = state.learning_plan.model_copy(
        update={
            "max_activities": max_activities,
        }
    )

    state = update_state(
        state,

        learning_plan=plan,
    )

    if evidence is None:

        evidence = make_research_evidence()

    initial_activity = make_initial_activity(
        state
    )

    scaffold_activity = make_scaffold_activity(
        state
    )

    transfer_activity = make_transfer_activity(
        state
    )

    def generate_activity(**kwargs):

        probe = kwargs["probe_plan"]

        if probe.stage == "initial_probe":

            return initial_activity

        if probe.stage == "scaffolded_application":

            return scaffold_activity

        if probe.stage == "transfer_check":

            return transfer_activity

        raise ValueError(
            "Unexpected instructional probe"
        )

    with (
        patch(
            "api.orchestration.executors."
            "curiosity.generate_questions",

            return_value=make_questions(),

        ) as curiosity_mock,

        patch(
            "api.orchestration.executors."
            "research.research",

            return_value=evidence,

        ) as research_mock,

        patch(
            "api.orchestration.executors."
            "sensemaking.generate_activity",

            side_effect=generate_activity,

        ) as sensemaking_mock,
    ):

        output = asyncio.run(
            run_adaptive_test_workflow(
                state,

                question_id="question_1",

                prediction_id="prediction_1",

                responses=responses,
            )
        )

    return (
        output,
        curiosity_mock.call_count,
        research_mock.call_count,
        sensemaking_mock.call_count,
    )


def test_complete_scaffold_transfer_sequence():

    output, curiosity, research, sensemaking = (
        execute_graph(
            responses=[
                {"selected_option_id": "b"},
                {"selected_option_id": "a"},
                {"selected_option_id": "b"},
            ]
        )
    )

    assert curiosity == 1

    assert research == 1

    assert sensemaking == 3

    assert output.stage == "awaiting_reflection"

    assert output.completed_activities == 3

    assert [
        event.probe_plan.stage
        for event in output.learning_events
    ] == [
        "initial_probe",
        "scaffolded_application",
        "transfer_check",
    ]

    assert [
        event.assessment.observation.result
        for event in output.learning_events
    ] == [
        "incorrect",
        "correct",
        "correct",
    ]


def test_correct_response_skips_scaffold():

    output, _, _, sensemaking = execute_graph(
        responses=[
            {"selected_option_id": "a"},
            {"selected_option_id": "b"},
        ]
    )

    assert sensemaking == 2

    assert [
        event.probe_plan.stage
        for event in output.learning_events
    ] == [
        "initial_probe",
        "transfer_check",
    ]

    assert output.stop_reason == (
        "transfer_check_completed"
    )


def test_hinted_correct_response_routes_to_scaffold():

    output, _, _, sensemaking = execute_graph(
        responses=[
            {
                "selected_option_id": "a",

                "request_hint": True,
            },

            {"selected_option_id": "a"},

            {"selected_option_id": "b"},
        ]
    )

    assert sensemaking == 3

    first_event = output.learning_events[0]

    assert (
        first_event.assessment.observation.hint_used
    )

    assert output.learning_events[1].probe_plan.stage == (
        "scaffolded_application"
    )


def test_incorrect_scaffold_stops_sequence():

    output, _, _, sensemaking = execute_graph(
        responses=[
            {"selected_option_id": "b"},
            {"selected_option_id": "b"},
        ]
    )

    assert sensemaking == 2

    assert output.stage == "awaiting_reflection"

    assert output.stop_reason == (
        "scaffold_sequence_completed"
    )


def test_activity_budget_limits_graph_cycle():

    output, _, _, sensemaking = execute_graph(
        responses=[
            {"selected_option_id": "b"},
        ],

        max_activities=1,
    )

    assert sensemaking == 1

    assert output.completed_activities == 1

    assert output.stop_reason == "activity_limit"


def test_blocked_research_skips_sensemaking():

    output, curiosity, research, sensemaking = (
        execute_graph(
            responses=[],

            evidence=make_research_evidence(
                status="blocked",

                include_cards=False,
            ),
        )
    )

    assert curiosity == 1

    assert research == 1

    assert sensemaking == 0

    assert output.stage == "blocked"

    assert output.is_terminal

    assert output.learning_events == []


def test_empty_research_skips_sensemaking():

    output, _, _, sensemaking = execute_graph(
        responses=[],

        evidence=make_research_evidence(
            status="insufficient",

            include_cards=False,
        ),
    )

    assert sensemaking == 0

    assert output.stage == "incomplete"

    assert output.stop_reason == (
        "no_reliable_evidence"
    )


def test_partial_evidence_allows_learning():

    output, _, _, sensemaking = execute_graph(
        responses=[
            {"selected_option_id": "a"},
            {"selected_option_id": "b"},
        ],

        evidence=make_research_evidence(
            status="insufficient",

            gaps=[
                "More information is needed."
            ],
        ),
    )

    assert sensemaking == 2

    assert output.stage == "awaiting_reflection"

    assert (
        output.research_gap_context[
            "research_gap_count"
        ]
        == 1
    )


def test_transfer_preserves_independent_conditions():

    output, _, _, _ = execute_graph(
        responses=[
            {"selected_option_id": "a"},
            {"selected_option_id": "b"},
        ]
    )

    transfer = output.learning_events[-1]

    assert transfer.activity.type == (
        "independent_exit"
    )

    assert transfer.activity.support_mode == (
        "independent"
    )

    assert transfer.activity.learning_support is None

    assert transfer.activity.hint is None

    assert not (
        transfer.assessment.observation.hint_used
    )


def test_incorrect_transfer_still_finishes_sequence():

    output, _, _, sensemaking = execute_graph(
        responses=[
            {"selected_option_id": "a"},
            {"selected_option_id": "a"},
        ]
    )

    assert sensemaking == 2

    assert (
        output.learning_events[-1]
        .assessment.observation.result
        == "incorrect"
    )

    assert output.stage == "awaiting_reflection"

    assert output.stop_reason == (
        "transfer_check_completed"
    )


def test_graph_preserves_execution_trace():

    output, _, _, _ = execute_graph(
        responses=[
            {"selected_option_id": "b"},
            {"selected_option_id": "a"},
            {"selected_option_id": "b"},
        ]
    )

    assert output.execution_trace == [
        "curiosity",
        "student_question_selection",
        "student_prediction_selection",
        "research",
        "sensemaking",
        "student_activity_response",
        "sensemaking",
        "student_activity_response",
        "sensemaking",
        "student_activity_response",
    ]


def test_graph_output_serialization():

    output, _, _, _ = execute_graph(
        responses=[
            {"selected_option_id": "a"},
            {"selected_option_id": "b"},
        ]
    )

    restored = type(output).model_validate_json(
        output.model_dump_json()
    )

    assert restored == output

    assert restored.pending_activity is None

    assert restored.active_probe is None

    assert not restored.pending_hint_used


def test_graph_requires_prepared_state():

    state = update_state(
        make_prepared_state(),

        stage="initialized",
    )

    with pytest.raises(
        ValueError,
        match="requires prepared state",
    ):

        asyncio.run(
            run_adaptive_test_workflow(
                state,

                question_id="question_1",

                prediction_id="prediction_1",

                responses=[],
            )
        )
