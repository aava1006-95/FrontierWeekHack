"""Offline smoke tests. No Azure calls."""
import pytest
from .contracts import score, validate_assessment, validate_evidence, validate_groups

Q = {"question_id": "Q1", "objective_reference": "L01", "response_type": "single_select",
     "prompt": "Where?", "options": [{"option_id": a, "text": t}
     for a,t in zip("ABCD", ["Gym", "Park", "Home", "I'm not sure yet"])]}
LESSON = {"objectives": [{"id": "L01"}]}

@pytest.mark.parametrize("answer,result", [("A","correct"),("B","incorrect"),("D","uncertain"),(None,"missing")])
def test_score(answer,result):
    assert score(Q,"A",answer)["result"] == result

def test_retry_is_supported():
    assert score(Q,"A","A",attempt=2,support_used="agent_feedback")["support_used"] == "agent_feedback"

def test_valid_assessment():
    validate_assessment({"student_id":"S01","passage":"At the gym.","questions":[Q],
                         "teacher_only_answer_key":{"Q1":"A"}},LESSON,"S01")

def test_uncertain_not_key():
    with pytest.raises(ValueError):
        validate_assessment({"student_id":"S01","passage":"At the gym.","questions":[Q],
                             "teacher_only_answer_key":{"Q1":"D"}},LESSON,"S01")

def test_grounding():
    sources=[{"source_id":"s","text":"Waste can enter waterways."}]
    validate_evidence({"evidence":[{"source_id":"s","quote":"Waste can enter waterways."}]},sources)
    with pytest.raises(ValueError):
        validate_evidence({"evidence":[{"source_id":"s","quote":"Invented statistic"}]},sources)

def test_groups():
    students=[{"id":"A"},{"id":"B"}]
    valid=[{"student_ids":["A","B"],"group_size":2,"roles":[{"student_id":"A"},{"student_id":"B"}]}]
    validate_groups(valid,students)
    with pytest.raises(ValueError):
        validate_groups(valid,[{"id":"A"},{"id":"C"}])
