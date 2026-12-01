
import json
from uuid import uuid4

from api.agents.sensemaking import generate_activity

from api.schemas.sensemaking import ActivitySubmission

from api.tools.assessment import evaluate_activity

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



def collect_prediction(question: QuestionOption) -> str:
    """Let the student choose a prediction."""

    print("\nWhat's your best guess?")
    print("It's okay if you're not sure yet!\n")

    predictions = [
        *question.prediction_options,
        "I'm not sure yet",
    ]

    for index, prediction in enumerate(
        predictions, start=1
    ):
        print(f"{index}. {prediction}")

    while True:

        choice = input(
            "\nChoose your best guess: "
        ).strip()

        if choice.isdigit():

            index = int(choice) - 1

            if 0 <= index < len(predictions):
                return predictions[index]

        print("Please choose one of the options.")


def display_evidence(pack):

    sources = {
        source.source_id: source
        for source in pack.sources
    }

    print("\n" + "=" * 50)
    print("LOOK WHAT WE DISCOVERED!")
    print("=" * 50)

    print(f"\nResearch status: {pack.status}")

    for index, card in enumerate(
        pack.cards, start=1
    ):

        source = sources[card.source_id]

        print(f"\nDiscovery {index}")
        print(card.accessible_claim)

        print(f"\nSource: {source.publisher}")
        print(f"Article: {source.title}")
        print(f"URL: {source.url}")

    if pack.missing_context:

        print("\nStill to investigate:")

        for item in pack.missing_context:
            print(f"- {item}")


def run_learning_activity(activity):

    print("\n" + "=" * 50)
    print("WHAT DID YOU DISCOVER?")
    print("=" * 50)

    print("\n" + activity.prompt)

    hint_used = False

    while True:

        for index, option in enumerate(
            activity.options, start=1
        ):
            print(f"{index}. {option.text}")

        if activity.hint and not hint_used:
            print("H. Show a hint")

        choice = input("\nYour answer: ").strip()

        if (
            choice.lower() == "h"
            and activity.hint
            and not hint_used
        ):
            print("\nHint:", activity.hint)
            hint_used = True
            continue

        if choice.isdigit():

            index = int(choice) - 1

            if 0 <= index < len(activity.options):

                selected = activity.options[index]
                break

        print("Please select a valid option.")

    submission = ActivitySubmission(
        activity_id=activity.id,
        selected_option_id=selected.id,
    )

    result = evaluate_activity(
        activity,
        submission,
        hint_used=hint_used,
        first_attempt=True,
    )

    print("\nFeedback:")
    print(result.feedback)

    print("\n[OBSERVATION]")
    print(
        result.observation.model_dump_json(indent=2)
    )

    print(
        f"\n[ROUTE] {result.next_action}"
    )

    return result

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

    prediction = collect_prediction(
        selected_question
    )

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

    if evidence.status != "sufficient":
        print("\nMore evidence is needed.")
        return

    investigation_id = (
        f"investigation_{uuid4().hex[:12]}"
    )

    print("\n[HANDOFF] Research -> Sensemaking")

    print("[AGENT] Sensemaking started")

    activity = generate_activity(
        investigation_id=investigation_id,
        passage=DEMO_PASSAGE,
        passage_id=selected_question.passage_id,
        question=selected_question.question,
        prediction=prediction,
        evidence=evidence,
        target_skill="evidence_organization",
    )

    print("[AGENT] Sensemaking completed")

    learning_result = run_learning_activity(
        activity
    )


    investigation = {
        "investigation_id": investigation_id,
        "question": selected_question.model_dump(),
        "prediction": prediction,
        "evidence": evidence.model_dump(),
        "observation": (
            learning_result.observation.model_dump()
        ),
        "next_action": learning_result.next_action,
    }

    print("\n--- Investigation State ---\n")

    print(json.dumps(investigation, indent=2))

    return investigation


if __name__ == "__main__":
    run_investigation()
