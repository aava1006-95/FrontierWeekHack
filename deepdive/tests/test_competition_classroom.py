import json
import pytest

from api.storage.classroom_store import ClassroomStore, DEMO_CLASSROOM_ID
from api.storage.learning_store import DEMO_TEACHER_ID
from api.storage.database import database_connection
from api.storage.classroom_insights import get_classroom_insights
from api.planning.classroom_mission import build_classroom_mission
from api.agents.classroom_mentor import build_classroom_payload, generate_classroom_brief


@pytest.fixture
def store(tmp_path):
    store = ClassroomStore(tmp_path / "class.db")
    store.ensure_demo_classroom()
    return store


def insights(store):
    return get_classroom_insights(classroom_id=DEMO_CLASSROOM_ID,
                                  teacher_id=DEMO_TEACHER_ID, db_path=store.db_path)


def add_question(store, n, student, classroom=DEMO_CLASSROOM_ID):
    inv = f"investigation_{n}"
    store.learning.start_investigation(
        investigation_id=inv, student_id=student,
        question="Why does plastic travel in rivers?",
        prediction="Private test prediction", passage="Test reading passage.",
        classroom_id=classroom,
    )
    with database_connection(store.db_path) as db:
        db.execute("""INSERT INTO curiosity_nodes
            (node_id, investigation_id, node_type, content, origin, status, metadata_json)
            VALUES (?, ?, 'question', ?, 'ai_selected', 'selected', ?)""",
            (f"root_{n}", inv, "Why does plastic travel in rivers?",
             json.dumps({"question_id": f"q_{n}", "search_topics": [" Plastic ", "plastic"]})))
    return inv


def test_empty_classroom(store):
    data = insights(store)
    assert data["student_count"] == 5
    assert not data["connections"]
    assert build_classroom_mission(data)["candidate_topic"] is None


def test_teacher_boundary(store):
    with pytest.raises(PermissionError):
        get_classroom_insights(classroom_id=DEMO_CLASSROOM_ID,
                               teacher_id="other", db_path=store.db_path)


def test_overlap_and_attribution(store):
    add_question(store, 1, "student_demo_001")
    add_question(store, 2, "student_demo_002")
    add_question(store, 3, "student_demo_003", classroom=None)
    data = insights(store)
    assert len(data["shared_topics"]) == 1
    assert data["shared_topics"][0]["student_count"] == 2
    assert len(data["connections"]) == 1
    assert data["students"][2]["questions"] == []
    assert "Private test prediction" not in str(data)


def test_selected_followup_only(store):
    inv = add_question(store, 1, "student_demo_001")
    with database_connection(store.db_path) as db:
        for status in ("selected", "suggested"):
            db.execute("""INSERT INTO curiosity_nodes
               (node_id, investigation_id, parent_node_id, node_type, content, origin, status)
               VALUES (?, ?, 'root_1', 'question', ?, 'ai_suggested', ?)""",
               (status, inv, f"Follow-up {status}?", status))
    questions = insights(store)["students"][0]["questions"]
    assert len(questions) == 2
    assert {q["status"] for q in questions} == {"selected"}


def test_model_payload_excludes_student_names_and_predictions(store):
    add_question(store, 1, "student_demo_001")
    payload = build_classroom_payload(insights(store))
    assert "student_demo_001" not in str(payload)
    assert "Alex" not in str(payload)
    assert "Private test prediction" not in str(payload)


def test_mentor_repairs_mismatched_topic(store):
    data = insights(store)
    plan = build_classroom_mission(data)
    calls = []
    def respond(payload):
        calls.append(dict(payload))
        return json.dumps({
            "target_skill": plan["target_skill"],
            "candidate_topic": "invented" if len(calls) == 1 else None,
            "mission_question": "What can we discover from this reading?",
            "teaching_strategy": "Model one reading operation using a short example.",
            "accessible_activity": "Read a short passage and discuss its meaning.",
            "optional_extension": "Choose a new passage and compare ideas.",
            "observation_plan": "Record supported and independent responses separately.",
            "limitations": ["Limited observation coverage."],
            "requires_teacher_approval": True,
        })
    assert generate_classroom_brief(data, responder=respond).candidate_topic is None
    assert len(calls) == 2
    assert "repair_instruction" in calls[1]
