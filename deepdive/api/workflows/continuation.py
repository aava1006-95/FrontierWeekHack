
from api.planning.question_validation import (
    normalize_question,
)


def prepare_followups(
    *,
    curiosity_store,
    investigation_id,
    student_id,
    root_node_id,
    current_question,
    questions,
):
    """
    Persist generated follow-up questions.

    Suggestions do not become student choices
    until explicitly selected.
    """

    current_normalized = normalize_question(
        current_question
    )

    options = []

    seen = set()

    for question in questions:

        content = question.question.strip()

        normalized = normalize_question(
            content
        )

        if not normalized:

            continue

        if normalized == current_normalized:

            continue

        if normalized in seen:

            continue

        if not content.endswith("?"):

            continue

        seen.add(normalized)

        node_id = (
            curiosity_store.suggest_followup(
                investigation_id=investigation_id,

                student_id=student_id,

                parent_node_id=root_node_id,

                question=content,
            )
        )

        options.append({
            "node_id": node_id,

            "question": content,

            "origin": "ai_suggested",
        })

        if len(options) >= 3:

            break

    return options


def choose_followup(options):

    if not options:

        print(
            "\nYour discoveries are saved. "
            "You can explore again another time."
        )

        return None

    print("\n" + "=" * 50)
    print("WHAT WOULD YOU LIKE TO DISCOVER NEXT?")
    print("=" * 50)

    for index, option in enumerate(
        options,

        start=1,
    ):

        print(
            f"\n{index}. {option['question']}"
        )

    print(
        "\n0. Finish exploring for now"
    )

    choices = {
        str(index): option

        for index, option in enumerate(
            options,

            start=1,
        )
    }

    while True:

        choice = input(
            "\nChoose your next exploration: "
        ).strip()

        if choice == "0":

            return None

        if choice in choices:

            return choices[choice]

        print(
            "Please choose an available question "
            "or enter 0 to finish."
        )


def run_followup_selection(
    *,
    curiosity_store,
    investigation_id,
    student_id,
    root_node_id,
    current_question,
    questions,
):

    options = prepare_followups(
        curiosity_store=curiosity_store,

        investigation_id=investigation_id,

        student_id=student_id,

        root_node_id=root_node_id,

        current_question=current_question,

        questions=questions,
    )

    selected = choose_followup(
        options
    )

    if selected is not None:

        curiosity_store.select_followup(
            investigation_id=investigation_id,

            student_id=student_id,

            node_id=selected["node_id"],
        )

        print(
            "\nGreat! We've saved this question "
            "for your next exploration."
        )

        print(
            selected["question"]
        )

    else:

        print(
            "\nYour discovery journey is saved."
        )

    return {
        "suggestions": options,

        "selected_followup": selected,

        "student_decision": (
            "continue_later"

            if selected is not None

            else "finish_for_now"
        ),
    }

