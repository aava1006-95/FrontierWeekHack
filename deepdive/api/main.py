"""Single-worker, synthetic-data competition API.

Bearer tokens are server-side demo credentials, not school identity federation.
Never expose this prototype with real student data or embed tokens in public JS.
"""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from secrets import compare_digest
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from api.storage.api_sessions import (
    initialize_api_sessions, register_api_session, get_session_owner, get_snapshot,
)
from api.storage.classroom_store import ClassroomStore, DEMO_CLASSROOM_ID, DEMO_STUDENTS
from api.storage.learning_store import DEMO_TEACHER_ID, LearningStore
from api.storage.database import database_connection
from api.storage.curiosity_store import CuriosityStore
from api.storage.curiosity_profile import CuriosityProfileStore
from api.storage.instructional_profile import InstructionalProfileStore
from api.storage.classroom_insights import get_classroom_insights
from api.storage.teacher_guidance import get_approved_guidance
from api.orchestration.preparation import prepare_investigation
from api.orchestration.session import PersistentInvestigationSession
from api.orchestration.interaction_requests import (
    QuestionSelectionRequest, PredictionSelectionRequest, ActivityInteractionRequest,
    ActivityInteractionResponse, ReflectionInteractionRequest, ContinuationInteractionRequest,
    TeacherReviewRequest, TeacherReviewResponse,
)
from api.workflows.investigation import DEMO_PASSAGE, DEMO_OBJECTIVE

log = logging.getLogger(__name__)


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_id: str = Field(min_length=1, max_length=128)


class StudentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=1, max_length=256)
    action: Literal["select", "request_hint", "submit_response"]
    selection_id: str | None = Field(default=None, max_length=256)
    activity_id: str | None = Field(default=None, max_length=128)


class ReviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=1, max_length=256)
    decision: Literal["approved", "edited", "rejected"]
    edited_guidance: str | None = Field(default=None, max_length=500)


def create_app(*, db_path=None, checkpoint_root=None, demo_tokens=None):
    """Inject isolated storage and tokens for tests; fail closed by default."""
    @asynccontextmanager
    async def lifespan(app):
        tokens = demo_tokens if demo_tokens is not None else {
            "teacher": os.getenv("DEEPDIVE_TEACHER_TOKEN", ""),
            **{sid: os.getenv("DEEPDIVE_STUDENT_TOKEN_" + sid.rsplit("_", 1)[-1], "")
               for sid, _ in DEMO_STUDENTS},
        }
        configured = {k: v for k, v in tokens.items() if v}
        if (not configured.get("teacher") or not any(k != "teacher" for k in configured)
                or any(len(v) < 16 for v in configured.values())
                or len(set(configured.values())) != len(configured)
                or not set(configured).issubset({"teacher", *(s for s, _ in DEMO_STUDENTS)})):
            raise RuntimeError("Configure distinct demo bearer tokens (at least 16 characters)")
        app.state.tokens = configured
        app.state.lock = asyncio.Lock()
        initialize_api_sessions(db_path)
        ClassroomStore(db_path).ensure_demo_classroom()
        yield

    app = FastAPI(title="DeepDive Competition API", version="0.1.0", lifespan=lifespan)

    def principal(authorization: str = Header(default="")):
        if not authorization.startswith("Bearer "):
            raise HTTPException(401, "Bearer token required")
        value = authorization[7:].encode("utf-8")
        for identity, token in app.state.tokens.items():
            if compare_digest(value, token.encode("utf-8")):
                return identity
        raise HTTPException(401, "Invalid demo credential")

    def teacher(identity=Depends(principal)):
        if identity != "teacher":
            raise HTTPException(403, "Teacher access required")
        return identity

    def owner(investigation_id, identity):
        record = get_session_owner(investigation_id, db_path)
        if not record or record["classroom_id"] != DEMO_CLASSROOM_ID or (
            identity != record["student_id"] and
            not (identity == "teacher" and record["teacher_id"] == DEMO_TEACHER_ID)
        ):
            raise HTTPException(404, "Investigation not found")
        return record

    def session(investigation_id):
        return PersistentInvestigationSession(investigation_id=investigation_id,
            db_path=db_path, checkpoint_root=checkpoint_root)

    def public_state(investigation_id, identity, current=None):
        status, snapshot = get_snapshot(investigation_id, db_path)
        evidence = snapshot.get("evidence")
        feedback = [
            {"activity_id": e["activity"]["id"],
             "feedback": e["assessment"]["feedback"],
             "result": e["assessment"]["observation"]["result"]}
            for e in snapshot.get("learning_events", [])
        ]
        result = {
            "investigation_id": investigation_id, "status": status,
            "stage": snapshot.get("stage", "prepared"),
            "passage": snapshot.get("passage", DEMO_PASSAGE),
            "question": (snapshot.get("question") or {}).get("question"),
            "evidence": evidence, "feedback": feedback,
            "interaction": None,
        }
        if status != "started":
            if identity == "teacher":
                result["teacher_review_decision"] = snapshot.get("teacher_review_decision")
                result["accepted_guidance"] = snapshot.get("accepted_guidance")
            return result
        event = current.pending_request if current else None
        if event is None:
            return result
        data = event.data
        if isinstance(data, TeacherReviewRequest):
            result["stage"] = "awaiting_teacher_review"
            if identity != "teacher":
                return result
            kind = "teacher_review"
        else:
            kinds = {
                QuestionSelectionRequest: ("question", "awaiting_question"),
                PredictionSelectionRequest: ("prediction", "awaiting_prediction"),
                ActivityInteractionRequest: ("activity", "awaiting_activity_response"),
                ReflectionInteractionRequest: ("reflection", "awaiting_reflection"),
                ContinuationInteractionRequest: ("continuation", "awaiting_continuation"),
            }
            kind, result["stage"] = kinds[type(data)]
            if identity == "teacher":
                return result
        # These request dataclasses are built from explicit student/teacher views,
        # not from raw workflow state. The activity view excludes answer keys.
        result["interaction"] = {"kind": kind, "request_id": event.request_id,
                                 "data": asdict(data)}
        return result

    async def restore(investigation_id):
        current = session(investigation_id)
        try:
            await current.restore()
        except ValueError as error:
            raise HTTPException(409, "No resumable checkpoint or incompatible state") from error
        except Exception as error:
            log.exception("Checkpoint restore failed")
            raise HTTPException(502, "Investigation recovery failed") from error
        return current

    async def advance(current, request_id, response):
        if current.pending_request is None or current.pending_request.request_id != request_id:
            raise HTTPException(409, "Stale request; reload investigation")
        try:
            await current.respond(request_id=request_id, response=response)
        except ValueError as error:
            raise HTTPException(409, "Interaction could not be applied; reload investigation") from error
        except Exception as error:
            log.exception("Workflow interaction failed")
            raise HTTPException(502, "Agent workflow failed; reload to inspect saved progress") from error

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "synthetic_demo"}

    @app.get("/me")
    def me(identity=Depends(principal)):
        return {"role": "teacher" if identity == "teacher" else "student",
                "id": DEMO_TEACHER_ID if identity == "teacher" else identity}

    @app.get("/classrooms")
    def classrooms(identity=Depends(teacher)):
        with database_connection(db_path) as db:
            return [dict(r) for r in db.execute(
                "SELECT classroom_id, display_name, grade_level FROM classrooms WHERE teacher_id=? AND classroom_id=?",
                (DEMO_TEACHER_ID, DEMO_CLASSROOM_ID))]

    @app.get("/classrooms/{classroom_id}/students")
    def students(classroom_id: str, identity=Depends(teacher)):
        if classroom_id != DEMO_CLASSROOM_ID:
            raise HTTPException(404, "Classroom not found")
        return ClassroomStore(db_path).list_students(classroom_id=classroom_id, teacher_id=DEMO_TEACHER_ID)

    @app.get("/students/{student_id}/profile")
    def profile(student_id: str, identity=Depends(principal)):
        members = ClassroomStore(db_path).list_students(classroom_id=DEMO_CLASSROOM_ID,
                                                        teacher_id=DEMO_TEACHER_ID)
        if student_id not in {s["student_id"] for s in members} or identity not in {student_id, "teacher"}:
            raise HTTPException(404, "Student not found")
        learning = LearningStore(db_path).get_learning_profile(student_id)
        learning["teacher_guidance"] = get_approved_guidance(
            student_id=student_id, classroom_id=DEMO_CLASSROOM_ID,
            teacher_id=DEMO_TEACHER_ID, db_path=db_path)
        if identity != "teacher":
            learning.pop("teacher_guidance", None)
        result = {"learning": learning,
                  "curiosity": CuriosityProfileStore(db_path).get_profile(student_id=student_id)}
        if identity == "teacher":
            result["instructional"] = InstructionalProfileStore(db_path).get_profile(student_id=student_id)
        return result

    @app.post("/investigations", status_code=201)
    async def start(body: StartRequest, identity=Depends(principal)):
        if identity != body.student_id:
            raise HTTPException(403, "Start your own student investigation")
        async with app.state.lock:
            state = await asyncio.to_thread(prepare_investigation,
                student_id=identity, classroom_id=DEMO_CLASSROOM_ID, teacher_id=DEMO_TEACHER_ID,
                passage_id="passage_001", passage=DEMO_PASSAGE, objective_id="objective_001",
                curriculum_objective=DEMO_OBJECTIVE, db_path=db_path)
            register_api_session(state, db_path)
            current = session(state.investigation_id)
            try:
                await current.start(state)
            except Exception as error:
                log.exception("Investigation start failed")
                raise HTTPException(502, {"message": "Investigation start failed",
                                          "investigation_id": state.investigation_id}) from error
            return public_state(state.investigation_id, identity, current)

    @app.get("/investigations")
    def list_investigations(identity=Depends(principal)):
        with database_connection(db_path) as db:
            rows = db.execute("""SELECT a.investigation_id, a.student_id, a.created_at,
                    COALESCE(i.status, 'started') AS status, i.question
                FROM (SELECT investigation_id, student_id, classroom_id, created_at FROM api_sessions
                      UNION ALL
                      SELECT investigation_id, student_id, classroom_id, created_at
                      FROM investigation_classrooms WHERE investigation_id NOT IN
                          (SELECT investigation_id FROM api_sessions)) a
                JOIN class_enrollments e ON e.classroom_id=a.classroom_id AND e.student_id=a.student_id
                JOIN classrooms c ON c.classroom_id=a.classroom_id
                LEFT JOIN investigations i ON i.investigation_id=a.investigation_id
                WHERE a.classroom_id=? AND c.teacher_id=?
                  AND (?='teacher' OR a.student_id=?)
                ORDER BY a.created_at DESC, a.investigation_id""",
                (DEMO_CLASSROOM_ID, DEMO_TEACHER_ID, identity, identity))
            return [dict(r) for r in rows]

    @app.get("/investigations/{investigation_id}")
    async def read_investigation(investigation_id: str, identity=Depends(principal)):
        async with app.state.lock:
            owner(investigation_id, identity)
            status, _ = get_snapshot(investigation_id, db_path)
            current = await restore(investigation_id) if status == "started" else None
            return public_state(investigation_id, identity, current)

    @app.post("/investigations/{investigation_id}/respond")
    async def respond(investigation_id: str, body: StudentResponse, identity=Depends(principal)):
        if identity == "teacher":
            raise HTTPException(403, "Student interaction required")
        async with app.state.lock:
            owner(investigation_id, identity)
            if get_snapshot(investigation_id, db_path)[0] != "started":
                raise HTTPException(409, "Investigation completed")
            current = await restore(investigation_id)
            event = current.pending_request
            if not event or event.request_id != body.request_id:
                raise HTTPException(409, "Stale request; reload investigation")
            data = event.data
            if isinstance(data, TeacherReviewRequest):
                raise HTTPException(403, "Teacher review required")
            if isinstance(data, ActivityInteractionRequest):
                if (body.activity_id != data.activity["activity_id"] or
                    body.action not in {"request_hint", "submit_response"} or
                    (body.action == "request_hint" and (body.selection_id is not None or
                        not data.activity["hint_available"])) or
                    (body.action == "submit_response" and body.selection_id not in
                        {o["id"] for o in data.activity["options"]})):
                    raise HTTPException(422, "Invalid activity interaction")
                response = ActivityInteractionResponse(activity_id=body.activity_id,
                    action=body.action, selected_option_id=body.selection_id)
            else:
                options = (data.options if isinstance(data, (QuestionSelectionRequest, PredictionSelectionRequest))
                           else data.reflection["options"] if isinstance(data, ReflectionInteractionRequest)
                           else data.continuation["options"])
                if body.action != "select" or body.activity_id is not None or body.selection_id not in {o["id"] for o in options}:
                    raise HTTPException(422, "Invalid selection")
                response = body.selection_id
            await advance(current, body.request_id, response)
            return public_state(investigation_id, identity, current)

    @app.get("/investigations/{investigation_id}/graph")
    def graph(investigation_id: str, identity=Depends(principal)):
        record = owner(investigation_id, identity)
        if not get_snapshot(investigation_id, db_path)[1]:
            raise HTTPException(409, "Select a question and prediction first")
        return CuriosityStore(db_path).get_graph(investigation_id=investigation_id,
                                                student_id=record["student_id"])

    @app.get("/classrooms/{classroom_id}/insights")
    def insights(classroom_id: str, identity=Depends(teacher)):
        if classroom_id != DEMO_CLASSROOM_ID:
            raise HTTPException(404, "Classroom not found")
        return get_classroom_insights(classroom_id=classroom_id, teacher_id=DEMO_TEACHER_ID, db_path=db_path)

    @app.post("/classrooms/{classroom_id}/mission")
    async def mission(classroom_id: str, identity=Depends(teacher)):
        from api.agents.classroom_mentor import generate_classroom_brief
        async with app.state.lock:
            data = await asyncio.to_thread(insights, classroom_id, identity)
            try:
                return await asyncio.to_thread(generate_classroom_brief, data)
            except Exception as error:
                log.exception("Classroom Mentor failed")
                raise HTTPException(502, "Classroom recommendation generation failed") from error

    @app.get("/teacher/reviews")
    def reviews(identity=Depends(teacher)):
        result = []
        for row in list_investigations(identity):
            _, snapshot = get_snapshot(row["investigation_id"], db_path)
            if row["status"] == "started" and snapshot.get("stage") == "awaiting_teacher_review":
                result.append(row)
        return result

    @app.post("/teacher/reviews/{investigation_id}/decision")
    async def decide(investigation_id: str, body: ReviewResponse, identity=Depends(teacher)):
        async with app.state.lock:
            owner(investigation_id, identity)
            if get_snapshot(investigation_id, db_path)[0] != "started":
                raise HTTPException(409, "Review already completed")
            current = await restore(investigation_id)
            event = current.pending_request
            if not event or not isinstance(event.data, TeacherReviewRequest):
                raise HTTPException(409, "No pending teacher review")
            if body.decision == "edited":
                if body.edited_guidance is None or not 5 <= len(body.edited_guidance.strip()) <= 500:
                    raise HTTPException(422, "Edited guidance required")
            elif body.edited_guidance is not None:
                raise HTTPException(422, "Unexpected edited guidance")
            await advance(current, body.request_id, TeacherReviewResponse(
                decision=body.decision, edited_guidance=body.edited_guidance))
            return public_state(investigation_id, identity, current)

    return app


app = create_app()
