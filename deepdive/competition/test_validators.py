import pytest
from competition.validators import (
    approved_evidence, release_allowed, student_view, validate_groups, validate_questions,
)


def test_release_requires_exact_approval_and_instruction():
    review = {"decision": "approved", "instruction_completed": True, "approved_material_ids": ["m1"]}
    assert release_allowed(review, "m1")
    assert not release_allowed(review, "m2")
    assert not release_allowed({**review, "decision": "rejected"}, "m1")
    assert not release_allowed({**review, "instruction_completed": False}, "m1")
    assert not release_allowed({}, "m1")


def test_question_key():
    q = {"question_id": "q", "response_type": "single_select", "options": [
        {"option_id": "a", "text": "A valid answer"}, {"option_id": "b", "text": "I'm not sure yet"}]}
    validate_questions([q], {"q": "a"})
    for key in ("unknown", "b"):
        with pytest.raises(ValueError):
            validate_questions([q], {"q": key})


def test_group_coverage():
    group = {"student_ids": ["s1", "s2"], "group_size": 2,
             "roles": [{"student_id": "s1"}, {"student_id": "s2"}]}
    validate_groups([group], ["s1", "s2"])
    with pytest.raises(ValueError):
        validate_groups([group, group], ["s1", "s2"])


def test_private_fields():
    assert student_view({"prompt": "Question", "teacher_only_answer_key": {"q": "a"}}) == {"prompt": "Question"}


def test_domain_allowlist():
    source = {"source_id": "x", "text": "excerpt", "url": "https://www.usgs.gov/example"}
    assert approved_evidence([source], ["usgs.gov"])
    with pytest.raises(ValueError):
        approved_evidence([{**source, "url": "https://usgs.gov.example.com/a"}], ["usgs.gov"])
