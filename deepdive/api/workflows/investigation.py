
import json

from api.agents.curiosity import generate_questions
from api.agents.research import research

from api.schemas.curiosity import (
    QuestionOption,
    ResearchRequest,
)


DEMO_PASSAGE = (
    "Plastic waste can travel through rivers "
    "into oceans. Marine animals sometimes "
    "mistake small pieces of plastic for food."
)

DEMO_OBJECTIVE = (
    "Distinguish claims from evidence "
    "and recognize cause and effect."
)


def create_research_request(
    question: QuestionOption,
    objective: str,
) -> ResearchRequest:
    """Convert a selected question into a research task."""

    return ResearchRequest(
        question_id=question.id,

        sanitized_query=question.question,

        needed_context=(
            "Investigate these topics: "
            + ", ".join(question.search_topics)
        ),

        purpose=objective,
    )


def select_question(questions):
    """Allow the student to select a question."""

    print("\nWhat makes you curious?\n")

    for index, question in enumerate(
        questions, start=1
    ):
        print(f"{index}. {question.question}")

    while True:

        choice = input(
            "\nChoose a question number: "
        ).strip()

        if choice.isdigit():

            index = int(choice) - 1

            if 0 <= index < len(questions):
                return questions[index]

        print("Please choose a valid question.")


def collect_prediction() -> str:
    """Collect a prediction before revealing evidence."""

    print("\nBefore we investigate:")

    prediction = input(
        "What do you think the answer might be?\n"
        "You can also enter 'not sure': "
    ).strip()

    return prediction or "not sure"


def display_evidence(pack):

    sources = {
        source.source_id: source
        for source in pack.sources
    }

    print("\n" + "=" * 50)
    print("YOUR RESEARCH EVIDENCE")
    print("=" * 50)

    print(f"\nResearch status: {pack.status}")

    for index, card in enumerate(
        pack.cards, start=1
    ):

        source = sources[card.source_id]

        print(f"\nEvidence {index}")
        print(card.accessible_claim)

        print(f"\nSource: {source.publisher}")
        print(f"Article: {source.title}")
        print(f"URL: {source.url}")

    if pack.missing_context:

        print("\nStill to investigate:")

        for item in pack.missing_context:
            print(f"- {item}")


def run_investigation():

    print("\n" + "=" * 50)
    print("DeepDive - Discover Something New")
    print("=" * 50)

    print("\nYour reading:")
    print(DEMO_PASSAGE)

    print("\nLearning objective:")
    print(DEMO_OBJECTIVE)

    print("\n[AGENT] Curiosity started")

    curiosity_result = generate_questions(
        passage=DEMO_PASSAGE,
        objective=DEMO_OBJECTIVE,
        passage_id="passage_001",
        objective_id="objective_001",
    )

    print("[AGENT] Curiosity completed")

    selected_question = select_question(
        curiosity_result.questions
    )

    print("\nYour selected question:")
    print(selected_question.question)

    prediction = collect_prediction()

    print("\n[CHECKPOINT] Prediction recorded")

    research_request = create_research_request(
        selected_question,
        DEMO_OBJECTIVE,
    )

    print("\n[HANDOFF] Curiosity -> Research")

    print(
        research_request.model_dump_json(indent=2)
    )

    print("\n[AGENT] Research started")

    evidence = research(research_request)

    print("[AGENT] Research completed")

    display_evidence(evidence)

    investigation = {
        "question": selected_question.model_dump(),
        "prediction": prediction,
        "evidence": evidence.model_dump(),
    }

    print("\n--- Investigation State ---\n")

    print(json.dumps(investigation, indent=2))

    return investigation


if __name__ == "__main__":
    run_investigation()
