"""Versioned teacher guidance, scoped to the owning classroom.

Only a completed explicit review may activate guidance. A single SQLite
transaction records the original draft, optional edited revision and guidance.
"""
import json

from api.storage.database import database_connection
from api.storage.learning_store import serialize


def record_review(db, state):
    """Called inside the terminal completion transaction; no model calls."""
    decision = state.teacher_review_decision
    if decision is None:
        return None
    if not state.is_terminal or state.terminal_status != "completed":
        raise ValueError("Review must be terminal")
    owner = db.execute(
        """SELECT i.student_id, a.classroom_id, c.teacher_id
           FROM investigations i
           JOIN investigation_classrooms a ON a.investigation_id=i.investigation_id
           JOIN classrooms c ON c.classroom_id=a.classroom_id
           JOIN class_enrollments e ON e.classroom_id=a.classroom_id
               AND e.student_id=i.student_id
           WHERE i.investigation_id=?""", (state.investigation_id,)
    ).fetchone()
    if owner is None or tuple(owner) != (state.student_id, state.classroom_id, state.teacher_id):
        raise PermissionError("Review ownership mismatch")

    original = state.mentor_brief.model_dump(mode="json")
    draft_id = state.investigation_id + ":mentor:1"
    original_status = {"approved": "approved", "edited": "superseded",
                       "rejected": "rejected"}[decision]
    db.execute(
        """INSERT INTO mentor_drafts
           (draft_id, investigation_id, teacher_id, revision, recommendation_json, status)
           VALUES (?, ?, ?, 1, ?, ?)""",
        (draft_id, state.investigation_id, state.teacher_id,
         serialize(original), original_status),
    )
    if decision == "rejected":
        return None
    if decision == "edited":
        revised = {**original, "suggested_guidance": state.accepted_guidance}
        revised_id = state.investigation_id + ":mentor:2"
        db.execute(
            """INSERT INTO mentor_drafts
               (draft_id, investigation_id, teacher_id, revision, parent_draft_id,
                teacher_feedback, recommendation_json, status)
               VALUES (?, ?, ?, 2, ?, ?, ?, 'approved')""",
            (revised_id, state.investigation_id, state.teacher_id, draft_id,
             state.accepted_guidance, serialize(revised)),
        )
        draft_id = revised_id
    version = db.execute(
        "SELECT COALESCE(MAX(version), 0)+1 FROM teacher_guidance WHERE student_id=?",
        (state.student_id,),
    ).fetchone()[0]
    db.execute(
        """INSERT INTO teacher_guidance (student_id, version, teacher_id, draft_id, guidance)
           VALUES (?, ?, ?, ?, ?)""",
        (state.student_id, version, state.teacher_id, draft_id, state.accepted_guidance),
    )
    return version


def complete_reviewed_investigation(state, snapshot, db_path=None):
    """Atomically close the investigation and activate approved guidance."""
    with database_connection(db_path) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT status, state_json FROM investigations WHERE investigation_id=?",
            (state.investigation_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Unknown investigation")
        if row["status"] != "started":
            if row["status"] == state.terminal_status and json.loads(row["state_json"]) == snapshot:
                return False
            raise ValueError("Investigation already closed")
        record_review(db, state)
        db.execute(
            """UPDATE investigations SET status=?, state_json=?, question_shared=0,
               completed_at=CURRENT_TIMESTAMP WHERE investigation_id=?""",
            (state.terminal_status, serialize(snapshot), state.investigation_id),
        )
    return True


def get_approved_guidance(*, student_id, classroom_id, teacher_id, db_path=None):
    """Latest approved version for this classroom, not another teacher's class."""
    with database_connection(db_path) as db:
        row = db.execute(
            """SELECT g.version, g.guidance
               FROM teacher_guidance g
               JOIN mentor_drafts d ON d.draft_id=g.draft_id
               JOIN investigation_classrooms a ON a.investigation_id=d.investigation_id
               JOIN classrooms c ON c.classroom_id=a.classroom_id
               JOIN class_enrollments e ON e.classroom_id=a.classroom_id
                   AND e.student_id=g.student_id
               WHERE g.student_id=? AND a.student_id=g.student_id
                   AND a.classroom_id=? AND g.teacher_id=? AND c.teacher_id=?
                   AND d.teacher_id=g.teacher_id AND d.status='approved'
               ORDER BY g.version DESC LIMIT 1""",
            (student_id, classroom_id, teacher_id, teacher_id),
        ).fetchone()
        return dict(row) if row else None
