
import json

from collections import defaultdict

from api.storage.database import (
    database_connection,
    initialize_database,
    get_database_path,
)

from api.storage.curiosity_profile import (
    normalize_topic,
)


class ClassroomCuriosityStore:

    def __init__(self, db_path=None):

        self.db_path = (
            db_path
            if db_path is not None
            else get_database_path()
        )

        initialize_database(self.db_path)

    def get_summary(
        self,
        *,
        classroom_id,
        teacher_id,
    ):

        with database_connection(self.db_path) as db:

            db.execute("BEGIN")

            classroom = db.execute(
                """
                SELECT
                    classroom_id,
                    teacher_id,
                    display_name,
                    grade_level

                FROM classrooms

                WHERE classroom_id = ?

                    AND teacher_id = ?
                """,
                (
                    classroom_id,
                    teacher_id,
                ),
            ).fetchone()

            if classroom is None:

                raise PermissionError(
                    "Classroom unavailable to this teacher"
                )

            members = db.execute(
                """
                SELECT
                    s.student_id,
                    s.display_name

                FROM class_enrollments e

                JOIN students s
                    ON e.student_id = s.student_id

                WHERE e.classroom_id = ?

                ORDER BY s.student_id
                """,
                (classroom_id,),
            ).fetchall()

            rows = db.execute(
                """
                SELECT
                    i.investigation_id,
                    i.student_id,
                    i.question,
                    i.created_at,
                    i.status,

                    n.node_id,
                    n.origin,
                    n.metadata_json

                FROM investigation_classrooms a

                JOIN investigations i

                    ON a.investigation_id =
                       i.investigation_id

                    AND a.student_id =
                        i.student_id

                JOIN class_enrollments e

                    ON a.classroom_id =
                       e.classroom_id

                    AND a.student_id =
                        e.student_id

                LEFT JOIN curiosity_nodes n

                    ON n.investigation_id =
                       i.investigation_id

                    AND n.parent_node_id IS NULL

                    AND n.node_type = 'question'

                WHERE a.classroom_id = ?

                ORDER BY
                    i.created_at,
                    i.investigation_id
                """,
                (classroom_id,),
            ).fetchall()

        students = {
            member["student_id"]: {
                "student_id": member["student_id"],

                "display_name": member["display_name"],

                "questions": [],
            }

            for member in members
        }

        topic_records = defaultdict(
            lambda: {
                "student_ids": set(),
                "investigation_ids": set(),
            }
        )

        questions = []

        for row in rows:

            metadata = json.loads(
                row["metadata_json"] or "{}"
            )

            topics = sorted({
                normalize_topic(topic)

                for topic in
                metadata.get("search_topics", [])

                if normalize_topic(topic)
            })

            question = {
                "investigation_id": (
                    row["investigation_id"]
                ),

                "student_id": row["student_id"],

                "node_id": row["node_id"],

                "question": row["question"],

                "origin": (
                    row["origin"] or "unknown"
                ),

                "investigation_status": row["status"],

                "candidate_topics": topics,

                "created_at": row["created_at"],

                "visibility": "assigned_teacher",
            }

            questions.append(question)

            students[
                row["student_id"]
            ]["questions"].append(
                question
            )

            for topic in topics:

                topic_records[
                    topic
                ]["student_ids"].add(
                    row["student_id"]
                )

                topic_records[
                    topic
                ]["investigation_ids"].add(
                    row["investigation_id"]
                )

        candidate_topics = [
            {
                "topic": topic,

                "student_count": len(
                    data["student_ids"]
                ),

                "question_count": len(
                    data["investigation_ids"]
                ),

                "student_ids": sorted(
                    data["student_ids"]
                ),

                "origin": "ai_search_topic",
            }

            for topic, data in topic_records.items()
        ]

        candidate_topics.sort(
            key=lambda item: (
                -item["student_count"],
                -item["question_count"],
                item["topic"],
            )
        )

        student_list = list(
            students.values()
        )

        for student in student_list:

            student["question_count"] = len(
                student["questions"]
            )

        observed_students = sum(
            student["question_count"] > 0

            for student in student_list
        )

        return {
            "classroom": dict(classroom),

            "visibility": "assigned_teacher",

            "summary": {
                "enrolled_students": len(
                    student_list
                ),

                "students_with_questions": (
                    observed_students
                ),

                "students_without_questions": (
                    len(student_list)
                    - observed_students
                ),

                "total_questions": len(
                    questions
                ),

                "candidate_topic_count": len(
                    candidate_topics
                ),
            },

            "candidate_topics": candidate_topics,

            "questions": questions,

            "students": student_list,

            "interpretation": [
                "Questions from classroom-attributed "
                "investigations are automatically "
                "visible to the assigned teacher.",

                "Classroom visibility does not grant "
                "permission to share with classmates.",

                "Candidate topics are AI-generated "
                "search labels associated with "
                "selected questions.",

                "No recorded questions does not "
                "establish low motivation.",

                "Historical investigations without "
                "classroom attribution are excluded.",

                "Predictions, discoveries and "
                "follow-ups are not exposed by "
                "this summary.",
            ],
        }
