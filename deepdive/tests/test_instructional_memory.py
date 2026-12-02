
import json

from copy import deepcopy

from api.storage.instructional_memory import (
    summarize_instructional_profile,
    MAX_RECENT_EVENTS,
    MAX_RECENT_TRANSFERS,
    MAX_CONCEPT_LENGTH,
)


def make_event(index):

    return {
        "event_id": f"event_{index}",

        "investigation_id": "investigation_001",

        "activity_id": f"activity_{index}",

        "skill": "vocabulary",

        "stage": "scaffolded_application",

        "target_concept": f"concept {index}",

        "operation": "interpret_word_meaning",

        "support_strategy": (
            "contextual_word_example"
        ),

        "support_mode": "targeted",

        "teaching_provided": True,

        "learning_support": (
            "Historical teaching explanation."
        ),

        "material_text": (
            "Historical reading material."
        ),

        "material_origin": (
            "instructional_example"
        ),

        "result": "correct",

        "practice_context": "practice",

        "hint_used": False,

        "first_attempt": True,
    }


def make_transfer(index):

    return {
        "investigation_id": "investigation_001",

        "skill": "vocabulary",

        "target_concept": f"concept {index}",

        "support_strategy": (
            "contextual_word_example"
        ),

        "scaffold_activity_id": (
            f"scaffold_{index}"
        ),

        "transfer_activity_id": (
            f"transfer_{index}"
        ),

        "scaffold_result": "correct",

        "transfer_result": "incorrect",
    }


def make_profile(
    event_count=10,
    transfer_count=5,
):

    return {
        "student_id": "student_demo_001",

        "display_name": "Alex",

        "summary": {
            "instructional_events": event_count,

            "legacy_observations": 8,

            "observations_missing_probe_metadata": 0,
        },

        "strategy_history": (
            {
                "contextual_word_example": {
                    "applications": event_count,

                    "answer_key_matches": event_count,

                    "linked_transfer_responses": (
                        transfer_count
                    ),

                    "linked_transfer_matches": 0,
                }
            }

            if event_count

            else {}
        ),

        "instructional_events": [
            make_event(index)

            for index in range(event_count)
        ],

        "linked_transfers": [
            make_transfer(index)

            for index in range(transfer_count)
        ],
    }


def test_empty_history():

    memory = summarize_instructional_profile(
        make_profile(0, 0)
    )

    assert memory[
        "has_instructional_history"
    ] is False

    assert memory["recent_events"] == []

    assert memory["strategy_history"] == {}


def test_existing_history_is_detected():

    memory = summarize_instructional_profile(
        make_profile()
    )

    assert memory[
        "has_instructional_history"
    ] is True


def test_recent_event_limit():

    memory = summarize_instructional_profile(
        make_profile()
    )

    assert len(
        memory["recent_events"]
    ) == MAX_RECENT_EVENTS


def test_recent_transfer_limit():

    memory = summarize_instructional_profile(
        make_profile()
    )

    assert len(
        memory["recent_linked_transfers"]
    ) == MAX_RECENT_TRANSFERS


def test_latest_events_are_retained():

    memory = summarize_instructional_profile(
        make_profile()
    )

    assert memory["recent_events"][-1][
        "target_concept"
    ] == "concept 9"

    assert memory["recent_events"][0][
        "target_concept"
    ] == "concept 4"


def test_omitted_counts_are_reported():

    memory = summarize_instructional_profile(
        make_profile()
    )

    assert memory["recent_events_omitted"] == 4

    assert memory["recent_transfers_omitted"] == 2


def test_full_strategy_counts_are_preserved():

    memory = summarize_instructional_profile(
        make_profile()
    )

    strategy = memory["strategy_history"][
        "contextual_word_example"
    ]

    assert strategy["applications"] == 10

    assert strategy["linked_transfer_responses"] == 5


def test_student_identity_is_not_sent():

    memory = summarize_instructional_profile(
        make_profile()
    )

    assert "student_id" not in memory

    assert "display_name" not in memory


def test_event_identifiers_are_not_sent():

    memory = summarize_instructional_profile(
        make_profile()
    )

    event = memory["recent_events"][0]

    assert "event_id" not in event

    assert "activity_id" not in event

    assert "investigation_id" not in event


def test_historical_material_is_not_sent():

    memory = summarize_instructional_profile(
        make_profile()
    )

    event = memory["recent_events"][0]

    assert "material_text" not in event

    assert "learning_support" not in event


def test_concept_text_is_bounded():

    profile = make_profile()

    profile["instructional_events"][-1][
        "target_concept"
    ] = "x" * 1000

    memory = summarize_instructional_profile(
        profile
    )

    concept = memory["recent_events"][-1][
        "target_concept"
    ]

    assert len(concept) == MAX_CONCEPT_LENGTH


def test_transfer_result_is_preserved():

    memory = summarize_instructional_profile(
        make_profile()
    )

    transfer = memory[
        "recent_linked_transfers"
    ][0]

    assert transfer["scaffold_result"] == "correct"

    assert transfer["transfer_result"] == "incorrect"


def test_profile_is_not_mutated():

    profile = make_profile()

    original = deepcopy(profile)

    summarize_instructional_profile(
        profile
    )

    assert profile == original


def test_memory_is_serializable():

    memory = summarize_instructional_profile(
        make_profile()
    )

    assert json.loads(
        json.dumps(memory)
    ) == memory


def test_interpretation_limits_are_preserved():

    memory = summarize_instructional_profile(
        make_profile()
    )

    limitations = " ".join(
        memory["limitations"]
    )

    assert "causal effect" in limitations

    assert "mastery" in limitations

    assert "learning difficulties" in limitations
