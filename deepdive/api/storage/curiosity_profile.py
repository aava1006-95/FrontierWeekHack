
import json

from collections import Counter

from api.storage.database import (
    database_connection,
    initialize_database,
    get_database_path,
)


SELECTED_QUESTION_STATUSES = {
    "selected",
    "explored",
    "unresolved",
}


def normalize_topic(topic):

    if not isinstance(topic, str):

        return ""

    return " ".join(
        topic.strip().casefold().split()
    )


def is_selected_question(node):
    """
    Identify questions associated with an
    explicit student exploration decision.

    Research gaps and unselected suggestions
    must not count as student interests.
    """

    if node["node_type"] != "question":

        return False

    if node["origin"] in (
        "ai_selected",
        "student_authored",
    ):

        return True

    return (
        node["origin"] == "ai_suggested"
        and node["status"] in
        SELECTED_QUESTION_STATUSES
    )


class CuriosityProfileStore:

    def __init__(self, db_path=None):

        self.db_path = (
            db_path
            if db_path is not None
            else get_database_path()
        )

        initialize_database(self.db_path)

    def get_profile(
        self,
        *,
        student_id,
    ):

        with database_connection(self.db_path) as db:

            db.execute("BEGIN")

            student = db.execute(
                """
                SELECT
                    student_id,
                    display_name
                FROM students
                WHERE student_id = ?
                """,
                (student_id,),
            ).fetchone()

            if student is None:

                raise ValueError("Unknown student")

            investigations = db.execute(
                """
                SELECT
                    investigation_id,
                    question,
                    prediction,
                    status,
                    question_shared,
                    created_at
                FROM investigations
                WHERE student_id = ?
                ORDER BY
                    created_at,
                    investigation_id
                """,
                (student_id,),
            ).fetchall()

            rows = db.execute(
                """
                SELECT n.*
                FROM curiosity_nodes n

                JOIN investigations i
                    ON n.investigation_id =
                       i.investigation_id

                WHERE i.student_id = ?

                ORDER BY
                    n.created_at,
                    n.node_id
                """,
                (student_id,),
            ).fetchall()

            nodes = []

            for row in rows:

                node = dict(row)

                node["metadata"] = json.loads(
                    node.pop("metadata_json")
                )

                nodes.append(node)

        topics = Counter()

        selected_questions = []

        pending_followups = []

        unresolved_questions = []

        unresolved_research_gaps = []

        suggested_questions = []

        investigations_with_graphs = set()

        authored_questions = 0

        selected_root_questions = 0

        selected_followups = 0

        for node in nodes:

            investigations_with_graphs.add(
                node["investigation_id"]
            )

            if node["node_type"] == "research_gap":

                if node["status"] == "unresolved":

                    unresolved_research_gaps.append({
                        "node_id": node["node_id"],

                        "investigation_id": (
                            node["investigation_id"]
                        ),

                        "content": node["content"],
                    })

                continue

            question_record = {
                "node_id": node["node_id"],

                "investigation_id": (
                    node["investigation_id"]
                ),

                "parent_node_id": (
                    node["parent_node_id"]
                ),

                "question": node["content"],

                "origin": node["origin"],

                "status": node["status"],
            }

            if not is_selected_question(node):

                if node["status"] == "suggested":

                    suggested_questions.append(
                        question_record
                    )

                continue

            selected_questions.append(
                question_record
            )

            if node["origin"] == "student_authored":

                authored_questions += 1

            if node["parent_node_id"] is None:

                selected_root_questions += 1

            else:

                selected_followups += 1

                if node["status"] == "selected":

                    pending_followups.append(
                        question_record
                    )

            if node["status"] == "unresolved":

                unresolved_questions.append(
                    question_record
                )

            # Count a normalized topic at most once
            # per explicitly selected question.

            question_topics = {
                normalize_topic(topic)

                for topic in
                node["metadata"].get(
                    "search_topics", []
                )

                if normalize_topic(topic)
            }

            topics.update(question_topics)

        candidate_topics = [
            {
                "topic": topic,
                "selected_question_count": count,
                "origin": "ai_search_topic",
            }

            for topic, count in sorted(
                topics.items(),
                key=lambda item: (
                    -item[1],
                    item[0],
                ),
            )
        ]

        investigation_history = []

        for investigation in investigations:

            record = dict(investigation)

            record["question_shared"] = bool(
                record["question_shared"]
            )

            record["has_curiosity_graph"] = (
                record["investigation_id"]
                in investigations_with_graphs
            )

            investigation_history.append(
                record
            )

        status_counts = Counter(
            investigation["status"]
            for investigation in investigations
        )

        return {
            "student_id": student["student_id"],

            "display_name": student["display_name"],

            "summary": {
                "total_investigations": len(
                    investigations
                ),

                "investigations_with_graphs": len(
                    investigations_with_graphs
                ),

                "completed_investigations": (
                    status_counts["completed"]
                ),

                "selected_root_questions": (
                    selected_root_questions
                ),

                "selected_followups": (
                    selected_followups
                ),

                "student_authored_questions": (
                    authored_questions
                ),

                "pending_followups": len(
                    pending_followups
                ),

                "unresolved_research_gaps": len(
                    unresolved_research_gaps
                ),
            },

            "candidate_interest_topics": (
                candidate_topics
            ),

            "selected_questions": (
                selected_questions
            ),

            "pending_followups": (
                pending_followups
            ),

            "unresolved_questions": (
                unresolved_questions
            ),

            "unresolved_research_gaps": (
                unresolved_research_gaps
            ),

            "unselected_suggestions": (
                suggested_questions
            ),

            "investigation_history": (
                investigation_history
            ),

            "interpretation": [
                "Selected questions represent observed "
                "exploration choices, not fixed interests.",

                "Candidate topics come from AI-generated "
                "search topics associated with selected "
                "questions.",

                "Unselected suggestions and research gaps "
                "do not establish student interest.",

                "Selecting an AI-generated question "
                "does not demonstrate independent "
                "question formulation.",

                "Missing curiosity records do not imply "
                "low motivation or engagement.",

                "Historical investigations without graph "
                "nodes are reported separately.",
            ],
        }
