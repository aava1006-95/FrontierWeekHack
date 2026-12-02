
from copy import deepcopy

from unittest.mock import patch

import pytest

from api.schemas.curiosity import (
    QuestionOption,
)

from api.schemas.research import EvidencePack

from api.storage.classroom_store import (
    ClassroomStore,
)

from api.storage.curiosity_store import (
    CuriosityStore,
)

from api.storage.curiosity_profile import (
    CuriosityProfileStore,
)

from api.planning.continuation import (
    build_continuation_context,
)

from api.planning.reflection import (
    build_prediction_reflection,
)

from api.workflows.continuation import (
    choose_followup,
    prepare_followups,
    run_followup_selection,
)


STUDENT_ID = "student_demo_001"

INVESTIGATION_ID = "continuation_test_001"

ROOT_QUESTION = (
    "Why do marine animals eat plastic?"
)


def make_question(
    text,
    question_id="q1",
):

    return QuestionOption(
        id=question_id,

        question=text,

        type="cause_effect",

        passage_id="p1",

        objective_id="o1",

        search_topics=[
            "marine animals"
        ],

        prediction_options=[
            "Prediction one.",
            "Prediction two.",
            "Prediction three.",
        ],
    )


def make_questions():

    return [
        make_question(
            "What plastic objects resemble jellyfish?",
            "q2",
        ),

        make_question(
            "How does plastic affect fish?",
            "q3",
        ),

        make_question(
            "How does plastic enter the food chain?",
            "q4",
        ),
    ]


def make_evidence():

    return EvidencePack(
        question_id="q1",

        status="insufficient",

        cards=[
            {
                "id": "card1",

                "accessible_claim": (
                    "Some animals mistake "
                    "plastic for food."
                ),

                "source_id": "fixture_source",

                "passage_id": "fixture_passage",

                "supporting_quote": (
                    "Some animals mistake "
                    "plastic for food."
                ),

                "support_type": "fact",
            }
        ],

        sources=[
            {
                "source_id": "fixture_source",

                "title": "Synthetic fixture",

                "publisher": "Test fixture",

                "url": "https://example.invalid",

                "retrieved_at": (
                    "2026-01-01T00:00:00Z"
                ),
            }
        ],

        missing_context=[
            "Which plastic objects resemble food?"
        ],
    )


def make_context():

    return {
        "context_version": "exploration_v1",

        "has_exploration_history": False,

        "curiosity": {
            "recent_selected_questions": [],
        },

        "learning_intention": {
            "target_skill": "vocabulary",
        },

        "generation_preferences": {},

        "interpretation_constraints": [],
    }


def make_reflection():

    return build_prediction_reflection(
        investigation_id=INVESTIGATION_ID,

        original_prediction="Prediction one.",

        reflection_choice="needs_more_information",

        selected_evidence_id="card1",

        evidence=make_evidence(),
    )


@pytest.fixture
def stores(tmp_path):

    path = tmp_path / "continuation.db"

    classroom = ClassroomStore(path)

    classroom.ensure_demo_classroom()

    learning = classroom.learning

    curiosity = CuriosityStore(path)

    question = make_question(
        ROOT_QUESTION
    )

    learning.start_investigation(
        investigation_id=INVESTIGATION_ID,

        student_id=STUDENT_ID,

        question=question.question,

        prediction="Prediction one.",

        passage="Synthetic learning passage.",
    )

    root_id = curiosity.register_root_question(
        investigation_id=INVESTIGATION_ID,

        student_id=STUDENT_ID,

        question=question,
    )

    evidence = make_evidence()

    learning.save_checkpoint(
        investigation_id=INVESTIGATION_ID,

        state={
            "question": question.model_dump(
                mode="json"
            ),

            "evidence": evidence.model_dump(
                mode="json"
            ),
        },
    )

    curiosity.record_research_outcome(
        investigation_id=INVESTIGATION_ID,

        student_id=STUDENT_ID,

        evidence=evidence,
    )

    return {
        "curiosity": curiosity,

        "profiles": CuriosityProfileStore(path),

        "root_id": root_id,
    }


def arguments(stores, questions=None):

    return {
        "curiosity_store": stores["curiosity"],

        "investigation_id": INVESTIGATION_ID,

        "student_id": STUDENT_ID,

        "root_node_id": stores["root_id"],

        "current_question": ROOT_QUESTION,

        "questions": (
            make_questions()
            if questions is None
            else questions
        ),
    }


def get_profile(stores):

    return stores["profiles"].get_profile(
        student_id=STUDENT_ID,
    )


def test_continuation_context_preserves_original():

    context = make_context()

    original = deepcopy(context)

    result = build_continuation_context(
        exploration_context=context,

        current_question=ROOT_QUESTION,

        evidence=make_evidence(),

        reflection=make_reflection(),
    )

    assert context == original

    assert result["generation_phase"] == (
        "post_investigation"
    )


def test_continuation_includes_current_question():

    context = build_continuation_context(
        exploration_context=make_context(),

        current_question=ROOT_QUESTION,

        evidence=make_evidence(),

        reflection=make_reflection(),
    )

    assert ROOT_QUESTION in (
        context["curiosity"][
            "recent_selected_questions"
        ]
    )


def test_continuation_preserves_research_uncertainty():

    context = build_continuation_context(
        exploration_context=make_context(),

        current_question=ROOT_QUESTION,

        evidence=make_evidence(),

        reflection=make_reflection(),
    )

    current = context["current_investigation"]

    assert current["research_coverage"] == (
        "open_questions_remain"
    )

    assert len(
        current["unresolved_research_gaps"]
    ) == 1

    assert current["student_reflection"] == (
        "needs_more_information"
    )


def test_followup_suggestions_are_persisted(stores):

    options = prepare_followups(
        **arguments(stores)
    )

    assert len(options) == 3

    profile = get_profile(stores)

    assert len(
        profile["unselected_suggestions"]
    ) == 3

    assert profile["summary"][
        "selected_followups"
    ] == 0


def test_current_question_is_not_repeated(stores):

    options = prepare_followups(
        **arguments(
            stores,

            questions=[
                make_question(
                    ROOT_QUESTION
                ),

                *make_questions(),
            ],
        )
    )

    assert all(
        option["question"] != ROOT_QUESTION

        for option in options
    )


def test_duplicate_followups_are_removed(stores):

    questions = make_questions()

    questions.append(
        questions[0]
    )

    options = prepare_followups(
        **arguments(
            stores,

            questions=questions,
        )
    )

    assert len(options) == 3

    assert len({
        option["question"]

        for option in options
    }) == 3


def test_non_question_followup_is_excluded(stores):

    options = prepare_followups(
        **arguments(
            stores,

            questions=[
                make_question(
                    "This is not a question."
                ),
            ],
        )
    )

    assert options == []


def test_student_can_finish_without_selection(stores):

    with patch(
        "builtins.input",

        return_value="0",
    ):

        result = run_followup_selection(
            **arguments(stores)
        )

    assert result["student_decision"] == (
        "finish_for_now"
    )

    assert result["selected_followup"] is None

    profile = get_profile(stores)

    assert profile["summary"][
        "selected_followups"
    ] == 0


def test_selected_followup_becomes_pending(stores):

    with patch(
        "builtins.input",

        return_value="1",
    ):

        result = run_followup_selection(
            **arguments(stores)
        )

    assert result["student_decision"] == (
        "continue_later"
    )

    profile = get_profile(stores)

    assert profile["summary"][
        "selected_followups"
    ] == 1

    assert profile["summary"][
        "pending_followups"
    ] == 1

    assert len(
        profile["unselected_suggestions"]
    ) == 2

    assert profile["pending_followups"][0][
        "origin"
    ] == "ai_suggested"


def test_followup_generation_does_not_duplicate_nodes(
    stores,
):

    first = prepare_followups(
        **arguments(stores)
    )

    second = prepare_followups(
        **arguments(stores)
    )

    assert first == second

    profile = get_profile(stores)

    assert len(
        profile["unselected_suggestions"]
    ) == 3


def test_invalid_selection_is_rejected(stores):

    options = prepare_followups(
        **arguments(stores)
    )

    with patch(
        "builtins.input",

        side_effect=["8", "invalid", "2"],
    ):

        selected = choose_followup(
            options
        )

    assert selected == options[1]


def test_empty_options_do_not_require_input():

    with patch(
        "builtins.input"
    ) as mock_input:

        selected = choose_followup([])

    assert selected is None

    mock_input.assert_not_called()
