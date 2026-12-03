"""Durable API ownership registry, including pre-question investigations."""
from api.storage.database import database_connection, initialize_database


def initialize_api_sessions(db_path=None):
    initialize_database(db_path)
    with database_connection(db_path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS api_sessions (
            investigation_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            classroom_id TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (classroom_id, student_id)
                REFERENCES class_enrollments(classroom_id, student_id)
        )""")


def register_api_session(state, db_path=None):
    with database_connection(db_path) as db:
        db.execute("""INSERT INTO api_sessions
            (investigation_id, student_id, classroom_id) VALUES (?, ?, ?)""",
            (state.investigation_id, state.student_id, state.classroom_id))


def get_session_owner(investigation_id, db_path=None):
    """Support both API-created sessions and already persisted CLI journeys."""
    with database_connection(db_path) as db:
        row = db.execute("""SELECT a.student_id, a.classroom_id, c.teacher_id
            FROM api_sessions a JOIN classrooms c ON c.classroom_id=a.classroom_id
            JOIN class_enrollments e ON e.classroom_id=a.classroom_id
                AND e.student_id=a.student_id
            WHERE a.investigation_id=?
            UNION
            SELECT a.student_id, a.classroom_id, c.teacher_id
            FROM investigation_classrooms a
            JOIN classrooms c ON c.classroom_id=a.classroom_id
            JOIN class_enrollments e ON e.classroom_id=a.classroom_id
                AND e.student_id=a.student_id
            WHERE a.investigation_id=?""", (investigation_id, investigation_id)).fetchall()
        if len(row) != 1:
            return None
        return dict(row[0])


def get_snapshot(investigation_id, db_path=None):
    import json
    with database_connection(db_path) as db:
        row = db.execute("SELECT status, state_json FROM investigations WHERE investigation_id=?",
                         (investigation_id,)).fetchone()
        return (row["status"], json.loads(row["state_json"] or "{}")) if row else ("started", {})
