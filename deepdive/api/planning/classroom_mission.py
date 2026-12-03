"""Deterministic classroom planning context; no diagnoses or automatic grouping."""
from api.storage.learning_store import LITERACY_DIMENSIONS

ELIGIBLE = tuple(s for s in LITERACY_DIMENSIONS if s != "question_formulation")


def build_classroom_mission(insights):
    """Select a candidate topic and observation priority, not a deficit."""
    topics = insights["candidate_topics"]
    topic = topics[0] if topics else None
    dimensions = insights["dimensions"]
    skill = min(ELIGIBLE, key=lambda s: (
        dimensions[s]["students_observed"], dimensions[s]["responses"],
        ELIGIBLE.index(s),
    ))
    return {
        "candidate_topic": topic["topic"] if topic else None,
        "topic_student_count": topic["student_count"] if topic else 0,
        "target_skill": skill,
        "selection_reason": "limited_classroom_observation_coverage",
        "observation_coverage": dimensions[skill],
        "requires_teacher_approval": True,
        "limitations": [
            "A topic label is not a verified student preference.",
            "Low observation coverage is not low proficiency.",
            "Participation and roles must remain voluntary and teacher-directed.",
        ],
    }
