
from api.storage.database import (
    database_connection,
)

from api.storage.learning_store import (
    LearningStore,
    LITERACY_DIMENSIONS,
    DEMO_TEACHER_ID,
)


DEMO_CLASSROOM_ID = "classroom_demo_001"

DEMO_STUDENTS = (
    ("student_demo_001", "Alex"),
    ("student_demo_002", "Jordan"),
    ("student_demo_003", "Sam"),
    ("student_demo_004", "Taylor"),
    ("student_demo_005", "Morgan"),
)


COUNT_FIELDS = (
    "total_observations",
    "practice_attempts",
    "practice_correct",
    "independent_attempts",
    "independent_correct",
    "hints_used",
)


def empty_class_dimension(enrolled_students=0):

    return {
        "enrolled_students": enrolled_students,
        "students_observed": 0,
        "students_unobserved": enrolled_students,
        "students_with_practice": 0,
        "students_with_independent_checks": 0,
        **{
            field: 0
            for field in COUNT_FIELDS
        },
        "last_observed_at": None,
    }


class ClassroomStore:

    def __init__(self, db_path=None):

        self.db_path = db_path

        self.learning = LearningStore(db_path)

    def ensure_demo_classroom(self):
        """
        Create synthetic classroom identities
        without inserting learning observations.

        Safe to execute repeatedly.
        """

        self.learning.ensure_demo_identities()

        with database_connection(self.db_path) as db:

            db.execute("BEGIN IMMEDIATE")

            db.execute(
                """
                INSERT INTO classrooms (
                    classroom_id,
                    teacher_id,
                    display_name,
                    grade_level
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(classroom_id) DO NOTHING
                """,
                (
                    DEMO_CLASSROOM_ID,
                    DEMO_TEACHER_ID,
                    "Grade 7 - Science Literacy",
                    7,
                ),
            )

            self._require_classroom(
                db,
                DEMO_CLASSROOM_ID,
                DEMO_TEACHER_ID,
            )

            for student_id, display_name in DEMO_STUDENTS:

                db.execute(
                    """
                    INSERT INTO students (
                        student_id,
                        display_name
                    )
                    VALUES (?, ?)
                    ON CONFLICT(student_id) DO NOTHING
                    """,
                    (
                        student_id,
                        display_name,
                    ),
                )

                db.execute(
                    """
                    INSERT INTO class_enrollments (
                        classroom_id,
                        student_id
                    )
                    VALUES (?, ?)
                    ON CONFLICT(
                        classroom_id,
                        student_id
                    ) DO NOTHING
                    """,
                    (
                        DEMO_CLASSROOM_ID,
                        student_id,
                    ),
                )

        return {
            "classroom_id": DEMO_CLASSROOM_ID,
            "teacher_id": DEMO_TEACHER_ID,
            "student_ids": [
                student_id
                for student_id, _ in DEMO_STUDENTS
            ],
        }

    def _require_classroom(
        self,
        db,
        classroom_id,
        teacher_id,
    ):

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

        return dict(classroom)

    def list_students(
        self,
        *,
        classroom_id,
        teacher_id,
    ):

        with database_connection(self.db_path) as db:

            db.execute("BEGIN")

            self._require_classroom(
                db,
                classroom_id,
                teacher_id,
            )

            rows = db.execute(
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

        return [dict(row) for row in rows]

    def get_classroom_profile(
        self,
        *,
        classroom_id,
        teacher_id,
    ):
        """
        Return classroom aggregates and individual
        profiles from one consistent read transaction.
        """

        with database_connection(self.db_path) as db:

            db.execute("BEGIN")

            classroom = self._require_classroom(
                db,
                classroom_id,
                teacher_id,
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

            student_profiles = {}

            for member in members:

                student_id = member["student_id"]

                student_profiles[student_id] = {
                    "student_id": student_id,
                    "display_name": member["display_name"],
                    "dimensions": {},
                }

            profile_rows = db.execute(
                """
                SELECT p.*
                FROM learning_profiles p
                JOIN class_enrollments e
                    ON p.student_id = e.student_id
                WHERE e.classroom_id = ?
                ORDER BY p.student_id, p.skill
                """,
                (classroom_id,),
            ).fetchall()

            for row in profile_rows:

                student_profiles[
                    row["student_id"]
                ]["dimensions"][row["skill"]] = {
                    key: row[key]
                    for key in row.keys()
                    if key not in ("student_id", "skill")
                }

            aggregate_rows = db.execute(
                """
                SELECT *
                FROM class_learning_profiles
                WHERE classroom_id = ?
                """,
                (classroom_id,),
            ).fetchall()

            dimensions = {
                skill: empty_class_dimension(
                    len(members)
                )
                for skill in LITERACY_DIMENSIONS
            }

            for row in aggregate_rows:

                dimensions[row["skill"]] = {
                    key: row[key]
                    for key in row.keys()
                    if key not in (
                        "classroom_id",
                        "skill",
                    )
                }

        students = list(student_profiles.values())

        for student in students:

            student["dimensions"] = {
                skill: student["dimensions"][skill]
                for skill in LITERACY_DIMENSIONS
            }

            student["total_observations"] = sum(
                dimension["total_observations"]
                for dimension in
                student["dimensions"].values()
            )

        totals = {
            field: sum(
                dimension[field]
                for dimension in dimensions.values()
            )
            for field in COUNT_FIELDS
        }

        return {
            "classroom": classroom,

            "student_count": len(students),

            "students_with_observations": sum(
                student["total_observations"] > 0
                for student in students
            ),

            "dimensions": dimensions,

            "totals": totals,

            "students": students,

            "interpretation": [
                "Counts describe observed responses, "
                "not literacy proficiency or mastery.",

                "Supported practice is separate "
                "from independent assessment.",

                "Missing observations do not "
                "indicate low ability.",

                "Students may have completed "
                "different numbers and types "
                "of activities.",

                "Aggregates include lifetime learning "
                "observations of current classroom "
                "members, not only classroom-specific "
                "investigations.",
            ],
        }
