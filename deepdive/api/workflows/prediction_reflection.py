
from api.planning.reflection import (
    build_prediction_reflection,
    build_research_gap_context,
)


REFLECTION_OPTIONS = {
    "1": (
        "thinking_unchanged",
        "I still think so.",
    ),

    "2": (
        "thinking_changed",
        "I changed my mind.",
    ),

    "3": (
        "needs_more_information",
        "I want to learn more.",
    ),

    "4": (
        "still_unsure",
        "I'm not sure yet.",
    ),
}


def collect_reflection_choice():

    print("\nDid your idea change?\n")

    for key, (_, label) in (
        REFLECTION_OPTIONS.items()
    ):

        print(f"{key}. {label}")

    while True:

        choice = input(
            "\nChoose an option: "
        ).strip()

        if choice in REFLECTION_OPTIONS:

            return REFLECTION_OPTIONS[
                choice
            ][0]

        print(
            "Please choose 1, 2, 3 or 4."
        )


def run_prediction_reflection(
    *,
    investigation_id,
    original_prediction,
    evidence,
):

    print("\n" + "=" * 50)
    print("THINK ABOUT YOUR FIRST IDEA")
    print("=" * 50)

    print("\nYour first idea:")

    print(original_prediction)

    reflection_choice = (
        collect_reflection_choice()
    )

    reflection = build_prediction_reflection(
        investigation_id=investigation_id,

        original_prediction=original_prediction,

        reflection_choice=reflection_choice,

        selected_evidence_id=None,

        evidence=evidence,
    )

    gap_context = build_research_gap_context(
        evidence
    )

    if (
        gap_context["research_coverage"]
        == "open_questions_remain"
    ):

        print(
            "\nThere's still more to discover!"
        )

    print(
        "\nIt's okay to change your mind "
        "or have more questions."
    )

    return reflection
