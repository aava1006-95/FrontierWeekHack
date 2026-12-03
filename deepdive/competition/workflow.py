"""Interactive synthetic classroom run. Run from deepdive/."""
import json
import logging
import os
from pathlib import Path
from uuid import uuid4
from agent_framework import Executor, WorkflowBuilder, WorkflowContext, handler
from .foundry import invoke
from .validators import require, validate_questions, validate_groups, release_allowed, student_view


STAGES = ("curiosity", "preparation", "teacher_gate", "exploration", "student_learning", "collaboration", "teacher_partner")


def checkpoint(state, next_stage):
    """Persist only synthetic demo state, atomically, outside the repository."""
    require(state.get("synthetic") is True, "Checkpoint requires synthetic state")
    path = Path(os.environ.get("DEEPDIVE_CHECKPOINT", str(Path.home() / ".deepdive-checkpoint.json")))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as handle:
        json.dump({"version": 1, "next_stage": next_stage, "state": state}, handle, ensure_ascii=False)
    os.replace(temporary, path)
    print(f"Checkpoint saved: {next_stage}", flush=True)


def show(label, value):
    print("\n" + label)
    print(json.dumps(value, ensure_ascii=False, indent=2))


def ask(label):
    while True:
        raw = input(label + "\nJSON> ").strip()
        try:
            return json.loads(raw)
        except ValueError:
            print("Invalid or empty JSON. Try again; use [] for an empty list.")


def confirm(label):
    while True:
        answer = input(label + " [yes/no] ").strip().lower()
        if answer in {"yes", "no", "y", "n"}:
            return answer in {"yes", "y"}
        print("Enter yes or no.")


def collect(questions):
    responses = []
    for q in questions:
        show("Student question", student_view(q))
        kind = q["response_type"]
        field = {"single_select": "selected_option", "multi_select": "selected_options",
                 "matching": "matches", "selectable_fill_in_the_blank": "selected_answers",
                 "fill_in_the_blank": "selected_answers", "sentence_ordering": "selected_order"}[kind]
        while True:
            raw = input("Answer (A, A,B, M1=O1,M2=O2, or JSON; type skip to omit): ").strip()
            if not raw:
                print("Please enter an answer, or type skip.")
                continue
            if raw.lower() in {"skip", "null"}:
                answer = None
                break
            try:
                try:
                    answer = json.loads(raw)
                except ValueError:
                    if kind == "single_select":
                        answer = raw
                    elif kind in {"multi_select", "sentence_ordering"}:
                        answer = [x.strip() for x in raw.split(",")]
                    else:
                        answer = dict(x.strip().split("=", 1) for x in raw.split(","))
                if kind == "single_select" and isinstance(answer, int):
                    answer = str(answer)
                if kind in {"multi_select", "sentence_ordering"} and isinstance(answer, str):
                    answer = [answer]
                if kind in {"single_select", "multi_select"}:
                    options = {o["option_id"] for o in q["options"]}
                    values = [answer] if kind == "single_select" else answer
                    require(isinstance(values, list) and bool(values) and set(values) <= options, "Invalid selection")
                    unsure = {o["option_id"] for o in q["options"] if "not sure" in o["text"].lower()}
                    require(not (set(values) & unsure and len(values) > 1), "Uncertainty must be selected alone")
                elif kind == "matching":
                    options = {o["option_id"] for o in q["matching_options"]}
                    require(isinstance(answer, dict) and set(answer) == {i["item_id"] for i in q["matching_items"]}
                            and set(answer.values()) <= options, "Invalid matches")
                elif kind in {"selectable_fill_in_the_blank", "fill_in_the_blank"}:
                    require(isinstance(answer, dict) and set(answer) == {b["blank_id"] for b in q["blanks"]},
                            "Invalid blank IDs")
                    for blank in q["blanks"]:
                        require(answer[blank["blank_id"]] in {o["option_id"] for o in blank["options"]},
                                "Invalid blank answer")
                break
            except (ValueError, TypeError):
                print("Invalid selection. Check the displayed IDs and try again.")
        if answer is None:
            continue
        id_field = "question_id" if "question_id" in q else "activity_id"
        responses.append({id_field: q[id_field], "response_id": uuid4().hex,
                          field: answer, "attempt": 1, "support_used": "none", "synthetic": True})
    return responses


async def call(role, state, **payload):
    result = await invoke(role, {"synthetic": True, "lesson": state["lesson"], **payload})
    state.setdefault("calls", []).append({"role": role, "mode": payload.get("mode"), "output": result})
    return result


async def validated_call(role, state, validate, **payload):
    """Regenerate invalid proposals before any teacher or student sees them."""
    request = dict(payload)
    for attempt in range(1, 4):
        result = await call(role, state, **request)
        try:
            validate(result)
            return result
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            logging.getLogger(__name__).warning(
                "Rejected proposal role=%s mode=%s attempt=%s: %s",
                role, payload.get("mode"), attempt, exc)
            if attempt == 3:
                raise RuntimeError(f"{role}: no valid proposal after three attempts: {exc}") from exc
            request = {**payload, "validation_feedback":
                       f"Previous proposal rejected: {exc}. Regenerate the full object. "
                       "For matching, allow_option_reuse must be true when correct matches repeat, "
                       "and reusable_options must list every reusable option ID. "
                       "Prefer single_select or multi_select if matching is ambiguous. "
                       "Keep answer keys accurate and include an uncertainty option."}


def validate_prior_proposal(result, sid):
    require(result.get("student_id") == sid, "Wrong student ID")
    require(result.get("status") == "awaiting_responses", "Expected awaiting_responses")
    validate_questions(result["prior_knowledge_questions"], result["teacher_only_answer_key"])


def validate_individual_proposal(result, sid):
    require(result.get("status") == "ready" and result.get("student_id") == sid, "Individual mode failed")
    validate_questions(result["content_check_questions"], result["teacher_only_content_answer_key"])
    activities = result["activities"]
    keys = result["teacher_only_language_answer_key"]
    require(len(activities) == 2 and len(keys) == 2, "Expected two language activities and keys")
    require({a["activity_id"] for a in activities} == {k["activity_id"] for k in keys}, "Language key mismatch")
    for a in activities:
        kind = a["response_type"]
        require(kind in {"single_select", "multi_select", "matching", "selectable_fill_in_the_blank", "fill_in_the_blank"}, "Use selectable language activities")
        require("objective_reference" in a, "Missing language objective")
        if kind in {"fill_in_the_blank", "selectable_fill_in_the_blank"}:
            require(bool(a.get("blanks")) and all(b.get("blank_id") and b.get("options") for b in a["blanks"]),
                    "Fill-in-the-blank must include explicit selectable blanks and option IDs")
        elif kind == "matching":
            require(bool(a.get("matching_items")) and bool(a.get("matching_options")), "Missing matching fields")
        else:
            require(bool(a.get("options")), "Missing selection options")
    require(bool(result["communication_preparation"]), "Missing communication preparation")


class Curiosity(Executor):
    @handler
    async def run(self, state: dict, ctx: WorkflowContext[dict]) -> None:
        for student in state["students"]:
            result = await call("curiosity", state, student=student)
            questions = result["questions"]
            show("Student " + student["id"] + " — curiosity",
                 [{k: q[k] for k in ("id", "question") if k in q} for q in questions])
            while True:
                try:
                    index = int(input("Choose question number (1-based): ")) - 1
                    require(0 <= index < len(questions), "Invalid question selection")
                    break
                except ValueError:
                    print("Enter a valid question number.")
            student["selected_question"] = questions[index]["question"]
        checkpoint(state, "preparation")
        await ctx.send_message(state)


class Preparation(Executor):
    @handler
    async def run(self, state: dict, ctx: WorkflowContext[dict]) -> None:
        records = []
        for student in state["students"]:
            common = {"mode": "prior_knowledge", "student": student,
                      "selected_question": student["selected_question"]}
            assessment = await validated_call("discovery", state,
                lambda result: validate_prior_proposal(result, student["id"]),
                **common, student_responses=[],
                assessment_constraints={"allowed_response_types": ["single_select", "multi_select"],
                                        "prefer_single_select": True, "include_unsure_option": True})
            qs, key = assessment["prior_knowledge_questions"], assessment["teacher_only_answer_key"]
            validate_questions(qs, key)
            show("Teacher-only assessment review", assessment)
            require(confirm("Are these questions and answer keys accurate?"), "Teacher rejected assessment")
            responses = collect(qs)
            result = await call("discovery", state, **common, prior_knowledge_questions=qs,
                                teacher_only_answer_key=key, student_responses=responses,
                                assessment_context={"teacher_validated_questions": True,
                                                    "teacher_instruction_completed": False})
            result["student_responses"] = responses
            records.append(result)
        state["prior_knowledge_observations"] = records
        prep = await call("discovery", state, mode="preparation", students=state["students"],
                          prior_knowledge_observations=records, approved_evidence=state["approved_evidence"],
                          approved_domains=state["lesson"]["approved_domains"])
        drafts = prep["draft_learning_materials"]
        require(sorted(d["student_id"] for d in drafts) == sorted(s["id"] for s in state["students"]),
                "Draft coverage mismatch")
        state["preparation"] = prep
        show("Teacher-only preparation", prep)
        checkpoint(state, "teacher_gate")
        await ctx.send_message(state)


class TeacherGate(Executor):
    @handler
    async def run(self, state: dict, ctx: WorkflowContext[dict]) -> None:
        require(confirm("Approve preparation?"), "Preparation rejected; no release")
        notes = ask("Enter actual instructional notes as a JSON list of strings")
        require(isinstance(notes, list) and all(isinstance(n, str) for n in notes), "Invalid notes")
        require(confirm("Has introductory instruction actually been completed?"), "Instruction incomplete")
        state["teacher_instruction"] = {
            "review_id": uuid4().hex, "decision": "approved", "instruction_completed": True,
            "instructional_notes": notes, "modifications": [],
            "confirmed_content_objectives": [o["id"] for o in state["lesson"]["content_objectives"]],
            "confirmed_language_objectives": [o["id"] for o in state["lesson"]["language_objectives"]],
            "synthetic": True}
        checkpoint(state, "exploration")
        await ctx.send_message(state)


class Exploration(Executor):
    @handler
    async def run(self, state: dict, ctx: WorkflowContext[dict]) -> None:
        materials = []
        review = state["teacher_instruction"]
        for student in state["students"]:
            sid = student["id"]
            draft = next(d for d in state["preparation"]["draft_learning_materials"] if d["student_id"] == sid)
            changes = ask(f"Teacher modifications for {sid} (JSON list of strings, [] for none)")
            require(isinstance(changes, list) and all(isinstance(c, str) for c in changes), "Invalid modifications")
            per_review = {**review, "decision": "edited_and_approved" if changes else "approved",
                          "modifications": changes}
            result = await call("discovery", state, mode="exploration", student=student,
                                selected_question=student["selected_question"], draft_learning_material=draft,
                                teacher_review=per_review, approved_evidence=state["approved_evidence"],
                                approved_domains=state["lesson"]["approved_domains"])
            require(result.get("student_id") == sid and result.get("student_material_released") is True,
                    "Agent did not produce eligible material")
            # Model release flags are proposals, not authorization.
            result["student_material_released"] = False
            mid = uuid4().hex
            result["material_id"] = mid
            show("Teacher-only final candidate", result)
            require(confirm("Approve this exact final reading and all student-facing fields?"), "Final material rejected")
            final_review = {**per_review, "approved_material_ids": [mid]}
            require(release_allowed(final_review, mid), "Release gate failed")
            result.update(student_material_released=True, teacher_approved=True,
                          approved_review_id=review["review_id"], teacher_review=final_review)
            materials.append(result)
            show("Student reading", student_view({k: result[k] for k in
                 ("title", "mini_reading", "vocabulary", "knowledge_to_share") if k in result}))
        state["approved_discovery_records"] = materials
        checkpoint(state, "student_learning")
        await ctx.send_message(state)


class StudentLearning(Executor):
    @handler
    async def run(self, state: dict, ctx: WorkflowContext[dict]) -> None:
        content, language, individual = [], [], []
        for student in state["students"]:
            sid = student["id"]
            material = next(m for m in state["approved_discovery_records"] if m["student_id"] == sid)
            prior = next(r for r in state["prior_knowledge_observations"] if r["student_id"] == sid)
            generated = await validated_call("student_partner", state,
                                   lambda result: validate_individual_proposal(result, sid),
                                   mode="individual", student=student,
                                   teacher_instruction=state["teacher_instruction"], discovery_record=material,
                                   prior_knowledge_observations=prior["content_observations"],
                                   selected_question=student["selected_question"],
                                   assessment_constraints={"content_check_questions": 3,
                                     "foundational_language_activities": 2, "allow_content_text_input": False,
                                     "allow_short_productive_language_responses": False,
                                     "maximum_activity_minutes": 8})
            require(generated.get("status") == "ready" and generated.get("student_id") == sid, "Individual mode failed")
            qs, key = generated["content_check_questions"], generated["teacher_only_content_answer_key"]
            validate_questions(qs, key)
            show("Teacher-only activity review", generated)
            require(confirm("Approve all activities and answer keys?"), "Activities rejected")
            language_keys = {k["activity_id"]: k for k in generated["teacher_only_language_answer_key"]}
            student_records = []
            for kind, activities, keys, field in [
                ("content", qs, key, "question_id"),
                ("language", generated["activities"], language_keys, "activity_id")]:
                for activity in activities:
                    # Collect one activity at a time, with one optional supported retry.
                    answers = collect([activity])
                    if not answers:
                        continue
                    response = answers[0]
                    args = {"mode": "feedback", "student": student, "assessment_type": kind,
                            "objective_reference": activity["objective_reference"],
                            "approved_material_reference": material["material_id"],
                            "question" if kind == "content" else "activity": activity,
                            "teacher_only_answer_key": keys[activity[field]],
                            "approved_evidence": state["approved_evidence"]}
                    for attempt in (1, 2):
                        feedback = await call("student_partner", state, **args, student_response=response)
                        feedback.update(student_id=sid, response_id=response["response_id"],
                                        attempt=response["attempt"], support_used=response["support_used"],
                                        synthetic=True, raw_response=response)
                        (content if kind == "content" else language).append(feedback)
                        student_records.append(feedback)
                        public_feedback = feedback.get("feedback", "")
                        if isinstance(public_feedback, dict):
                            public_feedback = public_feedback.get("student_facing", "")
                        show("Student feedback", {"feedback": public_feedback})
                        if attempt == 2 or not feedback.get("retry_recommended"):
                            break
                        retry = collect([activity])
                        if not retry:
                            break
                        args["previous_attempt"] = response
                        args["support_provided"] = {"type": "agent_feedback", "description": feedback.get("hint", feedback.get("feedback"))}
                        response = {**retry[0], "attempt": 2, "support_used": "agent_feedback"}
            show("Communication preparation", student_view(generated["communication_preparation"]))
            individual.append({"student_id": sid, "observations": student_records,
                               "communication_preparation": generated["communication_preparation"],
                               "knowledge_to_share": material["knowledge_to_share"]})
        state.update(post_learning_content_observations=content, language_learning_observations=language,
                     individual_learning_records=individual)
        checkpoint(state, "collaboration")
        await ctx.send_message(state)


class Collaboration(Executor):
    @handler
    async def run(self, state: dict, ctx: WorkflowContext[dict]) -> None:
        willing = [s for s in state["students"] if confirm(f"Is {s['id']} available and willing to collaborate?")]
        groups = []
        if len(willing) >= 2:
            ids = {s["id"] for s in willing}
            proposal = await call("student_partner", state, mode="pair", students=willing,
                                  individual_learning_records=[r for r in state["individual_learning_records"] if r["student_id"] in ids],
                                  approved_discovery_records=[r for r in state["approved_discovery_records"] if r["student_id"] in ids],
                                  teacher_constraints={"available_minutes": 15})
            groups = proposal["groups"]
            validate_groups(groups, list(ids))
            show("Teacher-only group proposal", proposal)
        approved = bool(groups) and confirm("Approve proposed groups?")
        if approved:
            show("Collaborative tasks", student_view([{k: g[k] for k in
                 ("group_id", "student_ids", "shared_question", "roles", "collaborative_task",
                  "supported_participation_options") if k in g} for g in groups]))
        else:
            print("No approved peer groups. Offer teacher-assisted participation or defer.")
        observations = ask("Enter actual teacher observations as JSON list, [] if none")
        require(isinstance(observations, list), "Expected observation list")
        state["collaboration_records"] = {"proposed_groups": groups,
            "teacher_approved_groups": groups if approved else [],
            "actual_teacher_observations": observations,
            "status": "observations_recorded" if observations else "not_assessed"}
        checkpoint(state, "teacher_partner")
        await ctx.send_message(state)


class TeacherPartner(Executor):
    @handler
    async def run(self, state: dict, ctx: WorkflowContext[dict, dict]) -> None:
        if "teacher_feedback" not in state:
            state["teacher_feedback"] = ask("Teacher feedback (JSON object)")
        checkpoint(state, "teacher_partner")
        report = await call("teacher_partner", state, mode="teacher_review",
                            **{k: state[k] for k in ("students", "prior_knowledge_observations",
                                "teacher_instruction", "approved_discovery_records",
                                "post_learning_content_observations", "language_learning_observations",
                                "collaboration_records", "approved_evidence")},
                            teacher_feedback=state["teacher_feedback"],
                            independent_exit_responses=[],
                            next_lesson_constraints={"duration_minutes": 45,
                                "minimum_collaboration_minutes": 15,
                                "maximum_individual_digital_activity_minutes": 10,
                                "include_independent_exit_activity": True})
        show("Teacher-only next lesson proposal", report)
        state["teacher_report"] = report
        state["next_cycle_approved"] = confirm("Approve proposed next cycle?")
        checkpoint(state, "complete")
        await ctx.yield_output(state)


def build_workflow(start_stage="curiosity"):
    nodes = [Curiosity(id="curiosity"), Preparation(id="preparation"), TeacherGate(id="teacher_gate"),
             Exploration(id="exploration"), StudentLearning(id="student_learning"),
             Collaboration(id="collaboration"), TeacherPartner(id="teacher_partner")]
    nodes = nodes[STAGES.index(start_stage):]
    builder = WorkflowBuilder(start_executor=nodes[0])
    for left, right in zip(nodes, nodes[1:]):
        builder.add_edge(left, right)
    return builder.build()
