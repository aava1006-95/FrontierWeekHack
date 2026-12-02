
import argparse

import json

from api.storage.instructional_profile import (
    InstructionalProfileStore,
)


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Inspect persistent instructional "
            "response history."
        )
    )

    parser.add_argument(
        "--student",

        required=True,
    )

    parser.add_argument(
        "--json",

        action="store_true",
    )

    args = parser.parse_args()

    profile = InstructionalProfileStore().get_profile(
        student_id=args.student
    )

    if args.json:

        print(
            json.dumps(
                profile,

                indent=2,
            )
        )

        return

    print("\n" + "=" * 65)

    print(
        "DEEPDIVE - INSTRUCTIONAL RESPONSE PROFILE"
    )

    print("=" * 65)

    print(
        "\nStudent:",
        profile["display_name"],
    )

    print("\n--- SUMMARY ---")

    for key, value in profile["summary"].items():

        print(
            f"{key.replace('_', ' ').title()}: "
            f"{value}"
        )

    print("\n--- INSTRUCTIONAL STRATEGIES ---")

    if not profile["strategy_history"]:

        print(
            "No structured teaching strategies "
            "have been recorded yet."
        )

    for strategy, summary in (
        profile["strategy_history"].items()
    ):

        print(
            "\nStrategy:",
            strategy,
        )

        for key, value in summary.items():

            print(
                f"  {key.replace('_', ' ')}: "
                f"{value}"
            )

    print("\n--- INSTRUCTIONAL EVENTS ---")

    for event in profile["instructional_events"]:

        print(
            f"\n[{event['stage'].upper()}]"
        )

        print("Skill:", event["skill"])

        print(
            "Concept:",
            event["target_concept"],
        )

        print(
            "Strategy:",
            event["support_strategy"],
        )

        print(
            "Support mode:",
            event["support_mode"],
        )

        if event["learning_support"]:

            print(
                "Teaching:",
                event["learning_support"],
            )

        print(
            "Material:",
            event["material_text"],
        )

        print("Result:", event["result"])

        print(
            "Hint used:",
            event["hint_used"],
        )

        print(
            "Practice context:",
            event["practice_context"],
        )

    print("\n--- LINKED TRANSFER CHECKS ---")

    for link in profile["linked_transfers"]:

        print(
            "\nConcept:",
            link["target_concept"],
        )

        print(
            "Strategy:",
            link["support_strategy"],
        )

        print(
            "Scaffold response:",
            link["scaffold_result"],
        )

        print(
            "Transfer response:",
            link["transfer_result"],
        )

    print("\n--- INTERPRETATION LIMITATIONS ---")

    for limitation in profile["limitations"]:

        print(f"- {limitation}")


if __name__ == "__main__":

    main()
