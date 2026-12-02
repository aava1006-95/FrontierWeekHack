
from copy import deepcopy

from api.schemas.research import EvidencePack

from api.schemas.reflection import (
    PredictionReflection,
)

from api.planning.exploration_context import (
    unique_texts,
    MAX_RECENT_QUESTIONS,
    MAX_QUESTION_LENGTH,
    MAX_RESEARCH_GAPS,
    MAX_GAP_LENGTH,
)

from api.planning.reflection import (
    build_research_gap_context,
)


def build_continuation_context(
    *,
    exploration_context,
    current_question,
    evidence,
    reflection,
):
    """
    Extend the initial exploration context with
    information from the current investigation.

    Do not modify the original planning context.
    """

    evidence = EvidencePack.model_validate(
        evidence
    )

    reflection = (
        PredictionReflection.model_validate(
            reflection
        )
    )

    context = deepcopy(
        exploration_context
    )

    context["generation_phase"] = (
        "post_investigation"
    )

    curiosity = context["curiosity"]

    curiosity["recent_selected_questions"] = (
        unique_texts(
            [
                current_question,

                *curiosity.get(
                    "recent_selected_questions",
                    [],
                ),
            ],

            max_items=MAX_RECENT_QUESTIONS,

            max_length=MAX_QUESTION_LENGTH,
        )
    )

    gap_context = build_research_gap_context(
        evidence
    )

    context["current_investigation"] = {

        "question": current_question,

        "discoveries": [
            {
                "claim": card.accessible_claim,

                "support_type": card.support_type,
            }

            for card in evidence.cards
        ],

        "research_status": evidence.status,

        "research_coverage": (
            gap_context["research_coverage"]
        ),

        "unresolved_research_gaps": (
            unique_texts(
                gap_context["research_gaps"],

                max_items=MAX_RESEARCH_GAPS,

                max_length=MAX_GAP_LENGTH,
            )
        ),

        "student_reflection": (
            reflection.reflection_choice
        ),
    }

    context["has_exploration_history"] = True

    context["generation_preferences"].update({
        "offer_continuation_when_relevant": True,

        "offer_new_exploration": True,

        "prioritize_current_investigation": True,
    })

    context["interpretation_constraints"].extend([
        "The current investigation has ended.",

        "Generate possible future questions, "
        "not answers to those questions.",

        "Do not repeat the current investigation "
        "question.",

        "Do not assume the student's prediction "
        "was proven or disproven.",

        "Student reflection is self-reported "
        "thinking, not a literacy assessment.",

        "Unresolved research gaps may inspire "
        "questions but are not confirmed facts.",

        "The student may choose to stop exploring.",
    ])

    return context
