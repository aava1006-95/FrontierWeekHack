
import argparse
import json

from api.storage.classroom_store import (
    ClassroomStore,
    DEMO_CLASSROOM_ID,
)

from api.storage.learning_store import (
    DEMO_TEACHER_ID,
)

from api.storage.curiosity_store import (
    CuriosityStore,
)

from api.storage.curiosity_profile import (
    CuriosityProfileStore,
)

from api.storage.classroom_curiosity import (
    ClassroomCuriosityStore,
)


def display_classroom(summary):

    print("\n" + "=" * 65)
    print("DEEPDIVE - CLASSROOM CURIOSITY")
    print("=" * 65)

    print(
        "\nClassroom:",
        summary["classroom"]["display_name"],
    )

    print("\n--- CLASSROOM OVERVIEW ---")

    for key, value in summary["summary"].items():

        print(
            key.replace("_", " ").title() + ":",
            value,
        )

    print("\n--- CANDIDATE CLASSROOM TOPICS ---")

    if not summary["candidate_topics"]:

        print("No candidate topics recorded yet.")

    for topic in summary["candidate_topics"]:

        print(
            f"\n{topic['topic'].title()}"
        )

        print(
            "  Students:",
            topic["student_count"],
        )

        print(
            "  Selected questions:",
            topic["question_count"],
        )

    print("\n--- STUDENT QUESTIONS ---")

    for student in summary["students"]:

        print(f"\n{student['display_name']}")

        if not student["questions"]:

            print(
                "  No classroom questions recorded."
            )

        for question in student["questions"]:

            print(
                "  Question:",
                question["question"],
            )

            print(
                "  Investigation:",
                question["investigation_id"],
            )

            print(
                "  Status:",
                question["investigation_status"],
            )

            print(
                "  Candidate topics:",
                ", ".join(
                    question["candidate_topics"]
                ) or "Not available",
            )

    print("\n--- INTERPRETATION LIMITATIONS ---")

    for limitation in summary["interpretation"]:

        print(f"- {limitation}")


def display_student(profile):

    print("\n" + "=" * 65)
    print("DEEPDIVE - STUDENT CURIOSITY PROFILE")
    print("=" * 65)

    print(
        "\nStudent:",
        profile["display_name"],
    )

    print("\n--- EXPLORATION SUMMARY ---")

    for key, value in profile["summary"].items():

        print(
            key.replace("_", " ").title() + ":",
            value,
        )

    print("\n--- CANDIDATE INTEREST TOPICS ---")

    if not profile["candidate_interest_topics"]:

        print("No candidate topics recorded yet.")

    for topic in profile["candidate_interest_topics"]:

        print(
            f"{topic['topic']}: "
            f"{topic['selected_question_count']} "
            "selected questions"
        )

    print("\n--- SELECTED QUESTIONS ---")

    for question in profile["selected_questions"]:

        print(
            f"\n- {question['question']}"
        )

        print(
            "  Status:",
            question["status"],
        )

        print(
            "  Origin:",
            question["origin"],
        )

    print("\n--- PENDING FOLLOW-UPS ---")

    if not profile["pending_followups"]:

        print("No pending follow-ups.")

    for question in profile["pending_followups"]:

        print(
            f"- {question['question']}"
        )

    print("\n--- UNRESOLVED RESEARCH GAPS ---")

    if not profile["unresolved_research_gaps"]:

        print("No recorded research gaps.")

    for gap in profile["unresolved_research_gaps"]:

        print(
            f"- {gap['content']}"
        )

    print("\n--- INVESTIGATION HISTORY ---")

    for investigation in profile["investigation_history"]:

        print(
            f"\n- {investigation['question']}"
        )

        print(
            "  Investigation:",
            investigation["investigation_id"],
        )

        print(
            "  Status:",
            investigation["status"],
        )

        print(
            "  Curiosity graph:",
            investigation["has_curiosity_graph"],
        )

    print("\n--- INTERPRETATION LIMITATIONS ---")

    for limitation in profile["interpretation"]:

        print(f"- {limitation}")


def display_graph(graph):

    print("\n" + "=" * 65)
    print("DEEPDIVE - LIVING CURIOSITY MAP")
    print("=" * 65)

    print(
        "\nInvestigation:",
        graph["investigation_id"],
    )

    print(
        "Investigation status:",
        graph["investigation_status"],
    )

    print(
        "Nodes:",
        len(graph["nodes"]),
    )

    print(
        "Connections:",
        len(graph["edges"]),
    )

    print(
        "Discoveries:",
        graph["discovery_count"],
    )

    if not graph["nodes"]:

        print(
            "\nNo graph has been registered "
            "for this investigation."
        )

        return

    print("\n--- GRAPH NODES ---")

    for node in graph["nodes"]:

        print(
            f"\n[{node['node_type'].upper()}]"
        )

        print(node["content"])

        print(
            "  Origin:",
            node["origin"],
        )

        print(
            "  Status:",
            node["status"],
        )

        print(
            "  Node ID:",
            node["node_id"],
        )

        if node["node_type"] == "discovery":

            metadata = node["metadata"]

            source = metadata["source"]

            print(
                "  Publisher:",
                source["publisher"],
            )

            print(
                "  Source:",
                source["title"],
            )

            print(
                "  URL:",
                source["url"],
            )

            print(
                "  Supporting quote:",
                metadata["supporting_quote"],
            )

    print("\n--- GRAPH CONNECTIONS ---")

    nodes_by_id = {
        node["node_id"]: node

        for node in graph["nodes"]
    }

    for edge in graph["edges"]:

        source = nodes_by_id[
            edge["from_node_id"]
        ]

        target = nodes_by_id[
            edge["to_node_id"]
        ]

        print(
            f"\n{source['content']}"
        )

        print(
            f"  --[{edge['relationship']}]-->"
        )

        print(
            f"  {target['content']}"
        )


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Inspect synthetic DeepDive "
            "curiosity records."
        )
    )

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument(
        "--classroom",
        action="store_true",
    )

    mode.add_argument(
        "--student",
        metavar="STUDENT_ID",
    )

    mode.add_argument(
        "--graph",
        metavar="INVESTIGATION_ID",
    )

    parser.add_argument(
        "--student-id",
        help="Required when inspecting a graph.",
    )

    parser.add_argument(
        "--json",
        action="store_true",
    )

    args = parser.parse_args()

    if args.graph and not args.student_id:

        parser.error(
            "--graph requires --student-id"
        )

    classroom = ClassroomStore()

    classroom.ensure_demo_classroom()

    if args.classroom:

        store = ClassroomCuriosityStore(
            classroom.db_path
        )

        result = store.get_summary(
            classroom_id=DEMO_CLASSROOM_ID,

            teacher_id=DEMO_TEACHER_ID,
        )

        display = display_classroom

    elif args.student:

        store = CuriosityProfileStore(
            classroom.db_path
        )

        result = store.get_profile(
            student_id=args.student,
        )

        display = display_student

    else:

        store = CuriosityStore(
            classroom.db_path
        )

        result = store.get_graph(
            investigation_id=args.graph,

            student_id=args.student_id,
        )

        display = display_graph

    if args.json:

        print(
            json.dumps(
                result,
                indent=2,
            )
        )

    else:

        display(result)


if __name__ == "__main__":

    main()
