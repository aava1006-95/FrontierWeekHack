
from api.planning.reflection import (
    build_prediction_reflection,
    build_research_gap_context,
)


REFLECTION_OPTIONS = {
    "1": (
        "thinking_unchanged",
        "I still think my first idea makes sense.",
    ),

    "2": (
        "thinking_changed",
        "My thinking has changed.",
    ),

    "3": (
        "needs_more_information",
        "I need more information.",
    ),

    "4": (
        "still_unsure",
        "I'm still not sure.",
    ),
}


def collect_reflection_choice():

    print(
        "\nAfter exploring the discoveries, "
        "what do you think now?\n"
    )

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


def collect_evidence_choice(evidence):

    if not evidence.cards:

        return None

    print(
        "\nWas there a discovery that helped "
        "you think about your idea?"
    )

    options = {
        str(index): card.id

        for index, card in enumerate(
            evidence.cards,

            start=1,
        )
    }

    for index, card in enumerate(
        evidence.cards,

        start=1,
    ):

        print(
            f"\n{index}. "
            f"{card.accessible_claim}"
        )

    print(
        "\n0. I'm not sure / skip"
    )

    while True:

        choice = input(
            "\nChoose a discovery: "
        ).strip()

        if choice == "0":

            return None

        if choice in options:

            return options[choice]

        print(
            "Please select an available "
            "discovery or enter 0."
        )


def run_prediction_reflection(
    *,
    investigation_id,
    original_prediction,
    evidence,
):

    print("\n" + "=" * 50)
    print("LET'S REVISIT YOUR FIRST IDEA!")
    print("=" * 50)

    print(
        "\nYour original prediction:"
    )

    print(original_prediction)

    reflection_choice = (
        collect_reflection_choice()
    )

    selected_evidence_id = (
        collect_evidence_choice(
            evidence
        )
    )

    reflection = build_prediction_reflection(
        investigation_id=investigation_id,

        original_prediction=(
            original_prediction
        ),

        reflection_choice=(
            reflection_choice
        ),

        selected_evidence_id=(
            selected_evidence_id
        ),

        evidence=evidence,
    )

    gap_context = build_research_gap_context(
        evidence
    )

    if gap_context["research_gaps"]:

        print(
            "\nThere are still some things "
            "we haven't discovered!"
        )

        for gap in gap_context[
            "research_gaps"
        ]:

            print(f"- {gap}")

    print(
        "\nIt's okay if your ideas change "
        "or you still have questions."
    )

    return reflection
