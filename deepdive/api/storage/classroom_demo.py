
import argparse
import json

from api.storage.classroom_store import (
    ClassroomStore,
    DEMO_CLASSROOM_ID,
)

from api.storage.learning_store import (
    DEMO_TEACHER_ID,
)


def display_classroom_profile(profile):

    print("\n" + "=" * 65)
    print("DEEPDIVE - TEACHER STUDIO")
    print("=" * 65)

    classroom = profile["classroom"]
    totals = profile["totals"]

    print(
        "\nClassroom:",
        classroom["display_name"],
    )

    print(
        "Enrolled students:",
        profile["student_count"],
    )

    print(
        "Students with observations:",
        profile["students_with_observations"],
    )

    print("\n--- CLASSROOM OVERVIEW ---")

    print(
        "Total learning observations:",
        totals["total_observations"],
    )

    print(
        "Practice responses:",
        totals["practice_attempts"],
    )

    print(
        "Practice answer-key matches:",
        totals["practice_correct"],
    )

    print(
        "Independent checks:",
        totals["independent_attempts"],
    )

    print(
        "Independent answer-key matches:",
        totals["independent_correct"],
    )

    print(
        "Hints requested:",
        totals["hints_used"],
    )

    print("\n--- CLASSROOM LITERACY DIMENSIONS ---")

    for skill, data in profile["dimensions"].items():

        title = skill.replace("_", " ").title()

        print(f"\n{title}")

        print(
            "  Student coverage:",
            f"{data['students_observed']}/"
            f"{data['enrolled_students']}",
        )

        if data["total_observations"] == 0:

            print("  Status: Not yet observed")

            continue

        print(
            "  Practice answer-key matches:",
            f"{data['practice_correct']}/"
            f"{data['practice_attempts']}",
        )

        print(
            "  Independent answer-key matches:",
            f"{data['independent_correct']}/"
            f"{data['independent_attempts']}",
        )

        print(
            "  Hints requested:",
            data["hints_used"],
        )

    print("\n--- INDIVIDUAL STUDENTS ---")

    for student in profile["students"]:

        print(
            f"\n{student['display_name']}"
        )

        print(
            "  Total observations:",
            student["total_observations"],
        )

        for skill, data in student["dimensions"].items():

            title = skill.replace("_", " ").title()

            if data["total_observations"] == 0:

                print(
                    f"  {title}: Not yet observed"
                )

                continue

            print(
                f"  {title}: "
                f"{data['practice_correct']}/"
                f"{data['practice_attempts']} "
                f"practice matches; "
                f"{data['independent_attempts']} "
                f"independent checks; "
                f"{data['hints_used']} hints"
            )

    print("\n--- INTERPRETATION LIMITATIONS ---")

    for limitation in profile["interpretation"]:

        print(f"- {limitation}")


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Inspect the synthetic DeepDive "
            "classroom learning profile."
        )
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Output the structured classroom profile.",
    )

    args = parser.parse_args()

    store = ClassroomStore()

    store.ensure_demo_classroom()

    profile = store.get_classroom_profile(
        classroom_id=DEMO_CLASSROOM_ID,
        teacher_id=DEMO_TEACHER_ID,
    )

    if args.json:

        print(
            json.dumps(
                profile,
                indent=2,
            )
        )

    else:

        display_classroom_profile(profile)


if __name__ == "__main__":

    main()
