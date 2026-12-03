"""Regression tests for the completed teacher-to-student guidance loop."""
import asyncio
from unittest.mock import Mock

import pytest

from api.orchestration.persistent_graph import build_persistent_workflow
from api.orchestration.interaction_requests import TeacherReviewResponse
from api.orchestration.persistence import InvestigationPersistence
from api.orchestration.executors.sensemaking import execute_sensemaking
from api.storage.database import database_connection
from api.storage.teacher_guidance import get_approved_guidance

from test_investigation_preparation import db_path, prepare
from test_persistent_graph import persistent_agent_mocks, reach_teacher, respond
from test_orchestration_persistence import make_persistent_research_state, complete_research
from test_sensemaking_executor import make_initial_activity

EDIT = "Use short clear examples and vary answer positions."


def review(db_path, decision="edited"):
    state = prepare(db_path)
    async def run():
        workflow = build_persistent_workflow(db_path=db_path)
        request = await reach_teacher(workflow, state)
        result = await respond(workflow, request, TeacherReviewResponse(
            decision=decision, edited_guidance=EDIT if decision == "edited" else None,
        ))
        return result.get_outputs()[0]
    with persistent_agent_mocks(state):
        return asyncio.run(run())


def test_edit_preserves_original_and_activates_next_investigation(db_path):
    state = review(db_path)
    with database_connection(db_path) as db:
        drafts = db.execute(
            "SELECT status, parent_draft_id, recommendation_json FROM mentor_drafts ORDER BY revision"
        ).fetchall()
        assert [d["status"] for d in drafts] == ["superseded", "approved"]
        assert drafts[1]["parent_draft_id"] == state.investigation_id + ":mentor:1"
        assert EDIT not in drafts[0]["recommendation_json"]
        assert EDIT in drafts[1]["recommendation_json"]
    next_state = prepare(db_path)
    assert next_state.learning_memory_before["approved_guidance"] == {
        "version": 1, "guidance": EDIT,
    }
    assert InvestigationPersistence(db_path).synchronize(state)["replayed"]
    with database_connection(db_path) as db:
        assert db.execute("SELECT COUNT(*) FROM teacher_guidance").fetchone()[0] == 1


def test_rejection_does_not_activate_guidance(db_path):
    review(db_path, "rejected")
    assert "approved_guidance" not in prepare(db_path).learning_memory_before
    with database_connection(db_path) as db:
        assert db.execute("SELECT status FROM mentor_drafts").fetchone()[0] == "rejected"
        assert db.execute("SELECT COUNT(*) FROM teacher_guidance").fetchone()[0] == 0


def test_guidance_scoped_to_teacher_and_classroom(db_path):
    state = review(db_path)
    assert get_approved_guidance(student_id=state.student_id, classroom_id=state.classroom_id,
                                 teacher_id="other", db_path=db_path) is None
    assert get_approved_guidance(student_id=state.student_id, classroom_id="other",
                                 teacher_id=state.teacher_id, db_path=db_path) is None
    assert "approved_guidance" not in prepare(db_path, student_id="student_demo_002").learning_memory_before


def test_guidance_reaches_generator_and_is_versioned(db_path):
    review(db_path)
    state = complete_research(make_persistent_research_state(db_path))
    activity = make_initial_activity(state).model_copy(update={"guidance_version": 1})
    generator = Mock(return_value=activity)
    # The new plan may select another skill after the previous observations.
    # Use an explicit vocabulary-only preparation for this generator fixture.
    if state.learning_plan.target_skill != "vocabulary":
        from api.orchestration.state_updates import update_state
        from api.planning.learning_planner import build_learning_plan
        state = update_state(state, learning_plan=build_learning_plan(
            learning_memory=state.learning_memory_before,
            curriculum_objective=state.curriculum_objective,
            eligible_skills=["vocabulary"], max_activities=3,
        ))
        generator.return_value = make_initial_activity(state).model_copy(update={"guidance_version": 1})
    pending = asyncio.run(execute_sensemaking(state, activity_generator=generator))
    assert generator.call_args.kwargs["teacher_guidance"] == EDIT
    assert generator.call_args.kwargs["guidance_version"] == 1
    assert pending.pending_activity.guidance_version == 1
    generator.return_value = pending.pending_activity.model_copy(update={"guidance_version": 0})
    with pytest.raises(ValueError, match="guidance version"):
        asyncio.run(execute_sensemaking(state, activity_generator=generator))
