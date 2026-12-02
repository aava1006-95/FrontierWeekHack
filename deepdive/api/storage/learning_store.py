
import json

from typing import get_args

from api.schemas.sensemaking import (
    ActivitySpec,
    ActivitySubmission,
    Skill,
)

from api.tools.assessment import evaluate_activity

from api.storage.database import (
    database_connection,
    initialize_database,
)


LITERACY_DIMENSIONS = get_args(Skill)

DEMO_STUDENT_ID = "student_demo_001"
DEMO_TEACHER_ID = "teacher_demo_001"


def serialize(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
    )


def classify_practice_context(
    activity,
    *,
    hint_used,
    first_attempt,
):
    """
    Conservatively distinguish independent checks
    from ordinary learning practice.
    """

    is_independent = (
        activity.type == "independent_exit"
        and activity.support_mode == "independent"
        and not activity.learning_support
        and activity.hint is None
        and not hint_used
        and first_attempt
    )

    if is_independent:
        return "independent"

    return "practice"


class LearningStore:

    def __init__(self, db_path=None):
        self.db_path = db_path
        initialize_database(self.db_path)

    def ensure_demo_identities(self):

        with database_connection(self.db_path) as db:

            db.execute(
                """
                INSERT INTO students (
                    student_id,
                    display_name
                )
                VALUES (?, ?)
                ON CONFLICT(student_id) DO NOTHING
                """,
                (DEMO_STUDENT_ID, "Alex"),
            )

            db.execute(
                """
                INSERT INTO teachers (
                    teacher_id,
                    display_name
                )
                VALUES (?, ?)
                ON CONFLICT(teacher_id) DO NOTHING
                """,
                (DEMO_TEACHER_ID, "Demo Teacher"),
            )

        return {
            "student_id": DEMO_STUDENT_ID,
            "teacher_id": DEMO_TEACHER_ID,
        }

    
    def start_investigation(
        self,
        *,
        investigation_id,
        student_id,
        question,
        prediction,
        passage,
        classroom_id=None,
    ):

        values = (
            investigation_id,
            student_id,
            question,
            prediction,
            passage,
        )

        with database_connection(self.db_path) as db:

            db.execute("BEGIN IMMEDIATE")

            if classroom_id is not None:

                enrollment = db.execute(
                    """
                    SELECT 1

                    FROM class_enrollments

                    WHERE classroom_id = ?

                        AND student_id = ?
                    """,
                    (
                        classroom_id,
                        student_id,
                    ),
                ).fetchone()

                if enrollment is None:

                    raise PermissionError(
                        "Student is not enrolled "
                        "in this classroom"
                    )

            cursor = db.execute(
                """
                INSERT INTO investigations (
                    investigation_id,
                    student_id,
                    question,
                    prediction,
                    passage
                )

                VALUES (?, ?, ?, ?, ?)

                ON CONFLICT(investigation_id)
                    DO NOTHING
                """,
                values,
            )

            created = cursor.rowcount == 1

            existing = db.execute(
                """
                SELECT
                    investigation_id,
                    student_id,
                    question,
                    prediction,
                    passage

                FROM investigations

                WHERE investigation_id = ?
                """,
                (investigation_id,),
            ).fetchone()

            if tuple(existing) != values:

                raise ValueError(
                    "Investigation ID already exists "
                    "with different content"
                )

            attribution = db.execute(
                """
                SELECT classroom_id

                FROM investigation_classrooms

                WHERE investigation_id = ?
                """,
                (investigation_id,),
            ).fetchone()

            existing_classroom = (
                attribution["classroom_id"]

                if attribution is not None

                else None
            )

            if created:

                if classroom_id is not None:

                    db.execute(
                        """
                        INSERT INTO investigation_classrooms (
                            investigation_id,
                            classroom_id,
                            student_id
                        )

                        VALUES (?, ?, ?)
                        """,
                        (
                            investigation_id,
                            classroom_id,
                            student_id,
                        ),
                    )

            elif existing_classroom != classroom_id:

                raise ValueError(
                    "Investigation already exists "
                    "with different classroom attribution"
                )

        return investigation_id


    def record_activity(
        self,
        *,
        event_id: str,
        activity: ActivitySpec,
        submission: ActivitySubmission,
        hint_used: bool = False,
        first_attempt: bool = True,
    ):
        """
        Store the actual activity, selected response,
        and deterministic observation atomically.

        Returns True for a new event and False for
        an identical replay.
        """

        if not event_id.strip():
            raise ValueError("Event ID cannot be empty")

        result = evaluate_activity(
            activity,
            submission,
            hint_used=hint_used,
            first_attempt=first_attempt,
        )

        observation = result.observation

        practice_context = classify_practice_context(
            activity,
            hint_used=hint_used,
            first_attempt=first_attempt,
        )

        activity_json = serialize(
            activity.model_dump(mode="json")
        )

        observation_json = serialize(
            result.model_dump(mode="json")
        )

        observation_values = (
            event_id,
            activity.investigation_id,
            activity.id,
            observation.skill,
            submission.selected_option_id,
            observation.result,
            practice_context,
            int(hint_used),
            int(first_attempt),
            observation_json,
        )

        with database_connection(self.db_path) as db:

            # Obtain a write transaction before checking
            # existing records.
            db.execute("BEGIN IMMEDIATE")

            investigation = db.execute(
                """
                SELECT student_id, status
                FROM investigations
                WHERE investigation_id = ?
                """,
                (activity.investigation_id,),
            ).fetchone()

            if investigation is None:
                raise ValueError("Unknown investigation")

            existing_activity = db.execute(
                """
                SELECT activity_json
                FROM activities
                WHERE investigation_id = ?
                    AND activity_id = ?
                """,
                (
                    activity.investigation_id,
                    activity.id,
                ),
            ).fetchone()

            if existing_activity is not None:
                if existing_activity["activity_json"] != activity_json:
                    raise ValueError(
                        "Activity ID already exists "
                        "with different content"
                    )

            existing_event = db.execute(
                """
                SELECT
                    event_id,
                    investigation_id,
                    activity_id,
                    skill,
                    selected_option_id,
                    result,
                    practice_context,
                    hint_used,
                    first_attempt,
                    observation_json
                FROM observations
                WHERE event_id = ?
                """,
                (event_id,),
            ).fetchone()

            if existing_event is not None:

                if tuple(existing_event) != observation_values:
                    raise ValueError(
                        "Event ID already exists "
                        "with different content"
                    )

                return False

            if investigation["status"] != "started":
                raise ValueError(
                    "Cannot add events to a closed investigation"
                )

            if activity.guidance_version > 0:

                guidance = db.execute(
                    """
                    SELECT version
                    FROM teacher_guidance
                    WHERE student_id = ?
                        AND version = ?
                    """,
                    (
                        investigation["student_id"],
                        activity.guidance_version,
                    ),
                ).fetchone()

                if guidance is None:
                    raise ValueError(
                        "Unknown teacher guidance version"
                    )

            # Current MVP accepts a single submitted
            # response per generated activity.
            previous_response = db.execute(
                """
                SELECT event_id
                FROM observations
                WHERE investigation_id = ?
                    AND activity_id = ?
                """,
                (
                    activity.investigation_id,
                    activity.id,
                ),
            ).fetchone()

            if previous_response is not None:
                raise ValueError(
                    "Activity already has a recorded response"
                )

            db.execute(
                """
                INSERT INTO activities (
                    investigation_id,
                    activity_id,
                    activity_json,
                    guidance_version
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(
                    investigation_id,
                    activity_id
                ) DO NOTHING
                """,
                (
                    activity.investigation_id,
                    activity.id,
                    activity_json,
                    activity.guidance_version,
                ),
            )

            db.execute(
                """
                INSERT INTO observations (
                    event_id,
                    investigation_id,
                    activity_id,
                    skill,
                    selected_option_id,
                    result,
                    practice_context,
                    hint_used,
                    first_attempt,
                    observation_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                observation_values,
            )

        return True

    def get_learning_profile(self, student_id):

        with database_connection(self.db_path) as db:

            student = db.execute(
                """
                SELECT student_id, display_name
                FROM students
                WHERE student_id = ?
                """,
                (student_id,),
            ).fetchone()

            if student is None:
                raise ValueError("Unknown student")

            rows = db.execute(
                """
                SELECT *
                FROM learning_profiles
                WHERE student_id = ?
                """,
                (student_id,),
            ).fetchall()

            dimensions = {
                row["skill"]: {
                    key: row[key]
                    for key in row.keys()
                    if key not in ("student_id", "skill")
                }
                for row in rows
            }

            guidance = db.execute(
                """
                SELECT version, guidance
                FROM teacher_guidance
                WHERE student_id = ?
                ORDER BY version DESC
                LIMIT 1
                """,
                (student_id,),
            ).fetchone()

        return {
            "student_id": student["student_id"],
            "display_name": student["display_name"],
            "dimensions": {
                skill: dimensions[skill]
                for skill in LITERACY_DIMENSIONS
            },
            "teacher_guidance": (
                dict(guidance)
                if guidance is not None
                else None
            ),
            "interpretation": (
                "Counts describe observed answer-key "
                "matches, not reading proficiency or mastery."
            ),
        }

    
    def save_checkpoint(
        self,
        *,
        investigation_id,
        state,
        question_shared=False,
    ):
        """
        Persist investigation progress without
        closing the investigation.
        """

        state_json = serialize(state)

        with database_connection(self.db_path) as db:

            cursor = db.execute(
                """
                UPDATE investigations
                SET state_json = ?,
                    question_shared = ?
                WHERE investigation_id = ?
                    AND status = 'started'
                """,
                (
                    state_json,
                    int(question_shared),
                    investigation_id,
                ),
            )

            if cursor.rowcount != 1:
                raise ValueError(
                    "Investigation missing or already closed"
                )

    def complete_investigation(
        self,
        *,
        investigation_id,
        state,
        question_shared=False,
        status="completed",
    ):

        if status not in (
            "completed",
            "blocked",
            "incomplete",
        ):
            raise ValueError("Invalid final status")

        state_json = serialize(state)

        with database_connection(self.db_path) as db:

            db.execute("BEGIN IMMEDIATE")

            existing = db.execute(
                """
                SELECT status, state_json, question_shared
                FROM investigations
                WHERE investigation_id = ?
                """,
                (investigation_id,),
            ).fetchone()

            if existing is None:
                raise ValueError("Unknown investigation")

            if existing["status"] != "started":

                if (
                    existing["status"] == status
                    and existing["state_json"] == state_json
                    and existing["question_shared"]
                    == int(question_shared)
                ):
                    return False

                raise ValueError(
                    "Investigation is already closed"
                )

            db.execute(
                """
                UPDATE investigations
                SET status = ?,
                    state_json = ?,
                    question_shared = ?,
                    completed_at = CURRENT_TIMESTAMP
                WHERE investigation_id = ?
                """,
                (
                    status,
                    state_json,
                    int(question_shared),
                    investigation_id,
                ),
            )

        return True
