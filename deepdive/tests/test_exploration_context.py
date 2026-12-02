
import json

from api.planning.learning_planner import (
    build_learning_plan,
    SKILL_PRIORITY,
)

from api.planning.exploration_context import (
    build_exploration_context,
    unique_texts,
)


def make_plan():

    memory = {
        "dimensions": {
            skill: {
                "practice_responses": 0,
                "practice_answer_key_matches": 0,
                "independent_responses": 0,
                "independent_answer_key_matches": 0,
                "hints_used": 0,
            }

            for skill in SKILL_PRIORITY
        }
    }

    return build_learning_plan(
        learning_memory=memory,

        curriculum_objective=(
            "Distinguish claims from evidence "
            "and recognize cause and effect."
        ),

        eligible_skills=SKILL_PRIORITY,
    )


def make_profile():

    return {
        "student_id": "private_student_identifier",

        "display_name": "Private Student Name",

        "candidate_interest_topics": [
            {
                "topic": "marine animals",
                "selected_question_count": 2,
            },
            {
                "topic": "microplastics",
                "selected_question_count": 1,
            },
        ],

        "selected_questions": [
            {
                "question": "Why do turtles eat plastic?",
                "node_id": "private_node_identifier",
            },
            {
                "question": "Can tiny plastics hurt whales?",
                "node_id": "private_node_identifier_2",
            },
        ],

        "unresolved_questions": [
            {
                "question": "Can tiny plastics hurt whales?"
            }
        ],

        "unresolved_research_gaps": [
            {
                "content": (
                    "Long-term accumulation remains unknown."
                )
            }
        ],

        "pending_followups": [
            {
                "question": (
                    "Can plastic stay inside whales for years?"
                )
            }
        ],

        "unselected_suggestions": [
            {
                "question": "Private ignored suggestion."
            }
        ],

        "investigation_history": [
            {
                "prediction": "Private original prediction."
            }
        ],
    }


def make_context(profile=None):

    if profile is None:

        profile = make_profile()

    return build_exploration_context(
        curiosity_profile=profile,

        learning_plan=make_plan(),
    )


def test_context_contains_candidate_topics():

    context = make_context()

    assert context["curiosity"][
        "candidate_topics"
    ] == [
        "marine animals",
        "microplastics",
    ]


def test_context_contains_selected_questions():

    context = make_context()

    assert "Why do turtles eat plastic?" in (
        context["curiosity"][
            "recent_selected_questions"
        ]
    )


def test_context_contains_research_gaps():

    context = make_context()

    assert context["curiosity"][
        "unresolved_research_gaps"
    ] == [
        "Long-term accumulation remains unknown."
    ]


def test_context_preserves_pending_followups():

    context = make_context()

    assert context["curiosity"][
        "pending_followups"
    ] == [
        "Can plastic stay inside whales for years?"
    ]


def test_context_contains_learning_intention():

    context = make_context()

    intention = context["learning_intention"]

    assert intention["target_skill"] == "vocabulary"

    assert intention["selection_reason"] == (
        "unobserved_skill"
    )

    assert intention["support_mode"] == "standard"


def test_structured_identity_fields_are_excluded():

    context = make_context()

    serialized = json.dumps(context)

    assert "private_student_identifier" not in serialized

    assert "Private Student Name" not in serialized

    assert "private_node_identifier" not in serialized


def test_unselected_suggestions_are_excluded():

    context = make_context()

    serialized = json.dumps(context)

    assert "Private ignored suggestion." not in serialized


def test_original_prediction_is_not_forwarded():

    context = make_context()

    serialized = json.dumps(context)

    assert "Private original prediction." not in serialized


def test_empty_curiosity_history():

    context = make_context({})

    assert context["has_exploration_history"] is False

    assert context["curiosity"][
        "candidate_topics"
    ] == []

    assert context["generation_preferences"][
        "offer_continuation_when_relevant"
    ] is False

    assert context["generation_preferences"][
        "offer_new_exploration"
    ] is True


def test_context_item_counts_are_bounded():

    profile = make_profile()

    profile["candidate_interest_topics"] = [
        {"topic": f"topic {index}"}

        for index in range(20)
    ]

    profile["selected_questions"] = [
        {"question": f"Question {index}?"}

        for index in range(20)
    ]

    profile["unresolved_research_gaps"] = [
        {"content": f"Research gap {index}"}

        for index in range(20)
    ]

    profile["pending_followups"] = [
        {"question": f"Follow-up {index}?"}

        for index in range(20)
    ]

    context = make_context(profile)

    curiosity = context["curiosity"]

    assert len(curiosity["candidate_topics"]) == 5

    assert len(
        curiosity["recent_selected_questions"]
    ) == 4

    assert len(
        curiosity["unresolved_research_gaps"]
    ) == 3

    assert len(
        curiosity["pending_followups"]
    ) == 3


def test_context_text_is_deduplicated():

    result = unique_texts(
        [
            "Marine Animals",
            " marine  animals ",
            "Microplastics",
            "",
        ],

        max_items=5,

        max_length=160,
    )

    assert result == [
        "Marine Animals",
        "Microplastics",
    ]


def test_context_text_length_is_bounded():

    result = unique_texts(
        ["a" * 1000],

        max_items=3,

        max_length=160,
    )

    assert len(result[0]) == 160


def test_student_choice_is_preserved():

    context = make_context()

    preferences = context[
        "generation_preferences"
    ]

    assert preferences[
        "preserve_student_choice"
    ] is True

    assert preferences[
        "offer_new_exploration"
    ] is True

    assert preferences[
        "keep_literacy_objective_implicit"
    ] is True


def test_context_is_deterministic():

    profile = make_profile()

    first = make_context(profile)

    second = make_context(profile)

    assert first == second
