"""Teacher-only classroom intelligence from classroom-attributed records."""
import json
from collections import defaultdict
from itertools import combinations

from api.storage.classroom_store import ClassroomStore
from api.storage.curiosity_profile import normalize_topic, is_selected_question
from api.storage.database import database_connection
from api.storage.discovery_graph import build_discovery_nodes
from api.storage.learning_store import LITERACY_DIMENSIONS


def get_classroom_insights(*, classroom_id, teacher_id, db_path=None):
    """Read a consistent classroom snapshot; never expose predictions or keys."""
    store = ClassroomStore(db_path)
    with database_connection(db_path) as db:
        db.execute("BEGIN")
        classroom = store._require_classroom(db, classroom_id, teacher_id)
        members = [dict(row) for row in db.execute(
            """SELECT s.student_id, s.display_name FROM class_enrollments e
               JOIN students s ON s.student_id=e.student_id
               WHERE e.classroom_id=? ORDER BY s.student_id""", (classroom_id,)
        )]
        investigations = db.execute(
            """SELECT i.investigation_id, i.student_id, i.question, i.status,
                      i.state_json
               FROM investigation_classrooms a
               JOIN investigations i ON i.investigation_id=a.investigation_id
                   AND i.student_id=a.student_id
               JOIN class_enrollments e ON e.classroom_id=a.classroom_id
                   AND e.student_id=a.student_id
               WHERE a.classroom_id=? ORDER BY i.created_at, i.investigation_id""",
            (classroom_id,)
        ).fetchall()
        nodes = db.execute(
            """SELECT n.* FROM curiosity_nodes n
               JOIN investigation_classrooms a ON a.investigation_id=n.investigation_id
               WHERE a.classroom_id=? ORDER BY n.created_at, n.node_id""",
            (classroom_id,)
        ).fetchall()
        counts = db.execute(
            """SELECT a.student_id, o.skill, COUNT(*) AS responses,
                      SUM(o.practice_context='practice') AS practice_responses,
                      SUM(o.practice_context='independent') AS independent_responses,
                      SUM(o.hint_used) AS hints_used
               FROM observations o
               JOIN investigation_classrooms a ON a.investigation_id=o.investigation_id
               WHERE a.classroom_id=? GROUP BY a.student_id, o.skill""",
            (classroom_id,)
        ).fetchall()

    students = {m["student_id"]: {
        **m, "questions": [], "discoveries": [], "research_gaps": [],
        "dimensions": {skill: {"responses": 0, "practice_responses": 0,
                              "independent_responses": 0, "hints_used": 0}
                       for skill in LITERACY_DIMENSIONS}
    } for m in members}
    grouped = defaultdict(list)
    for node in nodes:
        grouped[node["investigation_id"]].append(dict(node))
    topics = defaultdict(lambda: {"student_ids": set(), "investigation_ids": set()})
    for inv in investigations:
        student = students[inv["student_id"]]
        inv_id = inv["investigation_id"]
        root = next((n for n in grouped[inv_id] if n["parent_node_id"] is None), None)
        if root is None:
            student["questions"].append({
                "investigation_id": inv_id, "node_id": None,
                "question": inv["question"], "status": inv["status"],
                "origin": "unknown",
            })
        for node in grouped[inv_id]:
            if is_selected_question(node) and node["status"] != "dismissed":
                student["questions"].append({
                    "investigation_id": inv_id, "node_id": node["node_id"],
                    "question": node["content"], "status": node["status"],
                    "origin": node["origin"],
                })
                metadata = json.loads(node["metadata_json"])
                for label in metadata.get("search_topics", []):
                    topic = normalize_topic(label)
                    if topic:
                        topics[topic]["student_ids"].add(inv["student_id"])
                        topics[topic]["investigation_ids"].add(inv_id)
            elif node["node_type"] == "research_gap" and node["status"] == "unresolved":
                student["research_gaps"].append({
                    "investigation_id": inv_id, "node_id": node["node_id"],
                    "content": node["content"],
                })
        if root is not None:
            evidence = json.loads(inv["state_json"] or "{}").get("evidence")
            if evidence is not None:
                metadata = json.loads(root["metadata_json"])
                projected = build_discovery_nodes(
                    investigation_id=inv_id, root_node_id=root["node_id"],
                    root_question_id=metadata["question_id"], evidence=evidence,
                )
                student["discoveries"].extend(projected["nodes"])
    for row in counts:
        students[row["student_id"]]["dimensions"][row["skill"]] = {
            key: row[key] for key in ("responses", "practice_responses",
                                      "independent_responses", "hints_used")
        }
    topic_records = [{
        "topic": topic, "student_ids": sorted(value["student_ids"]),
        "investigation_ids": sorted(value["investigation_ids"]),
        "student_count": len(value["student_ids"]),
        "origin": "ai_search_topic",
    } for topic, value in topics.items()]
    topic_records.sort(key=lambda t: (-t["student_count"], t["topic"]))
    pairs = defaultdict(list)
    for topic in topic_records:
        for left, right in combinations(topic["student_ids"], 2):
            pairs[(left, right)].append(topic["topic"])
    dimensions = {
        skill: {
            "students_observed": sum(s["dimensions"][skill]["responses"] > 0
                                     for s in students.values()),
            "responses": sum(s["dimensions"][skill]["responses"] for s in students.values()),
            "independent_responses": sum(s["dimensions"][skill]["independent_responses"]
                                         for s in students.values()),
        } for skill in LITERACY_DIMENSIONS
    }
    return {
        "classroom": classroom, "visibility": "assigned_teacher",
        "student_count": len(students), "students": list(students.values()),
        "candidate_topics": topic_records,
        "shared_topics": [t for t in topic_records if t["student_count"] >= 2],
        "connections": [{"student_ids": list(pair), "topics": labels,
                         "relationship": "shared_ai_search_labels"}
                        for pair, labels in sorted(pairs.items())],
        "dimensions": dimensions,
        "limitations": [
            "Includes only classroom-attributed investigations.",
            "Search labels are candidate interests, not established preferences.",
            "Exact label overlap does not establish semantic equivalence or peer consent.",
            "Counts describe observed responses, not proficiency or diagnosed needs.",
            "Discoveries retain original source provenance; claims are not reverified.",
            "Teacher-only view; no peer sharing is authorized by this report.",
        ],
    }
