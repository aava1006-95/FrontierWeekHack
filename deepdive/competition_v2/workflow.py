"""Synthetic V2 sequential Agent Framework workflow."""
import json
from pathlib import Path
from uuid import uuid4
from agent_framework import Executor, WorkflowBuilder, WorkflowContext, handler
from .foundry import invoke
from .contracts import require, validate_assessment, score, validate_evidence, validate_groups
from competition.workflow import ask, confirm, show

STAGES = ("warmup", "baseline", "instruction", "preparation", "curiosity", "exploration", "practice", "collaboration", "exit", "report")


def save(state, next_stage):
    require(state["synthetic"] is True, "Synthetic only")
    path = Path(state["checkpoint_path"])
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"next_stage": next_stage, "state": state}, indent=2))
    tmp.chmod(0o600)
    tmp.replace(path)
    print("Saved checkpoint:", next_stage, flush=True)


async def call(state, role, mode, validate=None, **payload):
    request = {"synthetic": True, "lesson": state["lesson"], "mode": mode, **payload}
    for attempt in range(3):
        print(f"Calling {role}/{mode} (proposal {attempt+1})", flush=True)
        result = await invoke(role, request, state["trace_id"], state["trace_path"])
        try:
            if validate:
                validate(result)
            return result
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            if attempt == 2:
                raise
            print("Rejected proposal:", exc)
            request["validation_feedback"] = str(exc) + "; regenerate the complete object using the contract."


def approved_assessment(proposal):
    show("Teacher-only assessment review", proposal)
    require(confirm("Approve passage, questions and exact answer key?"), "Teacher rejected assessment")
    print("Student reading:", proposal["passage"])


def collect(q, key, attempt=1):
    show("Student question", q)
    while True:
        answer = input("Answer A/B/C/D or skip: ").strip().upper()
        if answer in ("A", "B", "C", "D", "SKIP"):
            return score(q, key, None if answer == "SKIP" else answer,
                         attempt=attempt, support_used="none" if attempt == 1 else "agent_feedback")
        print("Invalid option; try again.")


def assessment_validator(state, student):
    return lambda result: validate_assessment(result, state["lesson"], student["id"])


def lookup(records, sid):
    return next(r for r in records if r["student_id"] == sid)


async def warmup(s):
    records = []
    for student in s["students"]:
        # Isolate the baseline warm-up from the shared curriculum topic.
        warmup_lesson = {
            "grade": s["lesson"]["grade"],
            "objectives": s["lesson"]["objectives"],
        }
        p = await call(
            s,
            "curiosity",
            "interest_warmup",
            assessment_validator(s, student),
            lesson=warmup_lesson,
            student=student,
        )
        require(p.get("fictional") is True, "Warm-up must be labeled fictional")
        approved_assessment(p)
        responses = [collect(q, p["teacher_only_answer_key"][q["question_id"]]) for q in p["questions"]]
        records.append({"student_id": student["id"], "assessment": p, "responses": responses})
    s["warmup_records"] = records


async def baseline(s):
    records = []
    for student in s["students"]:
        record = lookup(s["warmup_records"], student["id"])
        result = await call(s, "discovery", "baseline_assessment", student=student,
                            assessment=record["assessment"], scored_responses=record["responses"])
        # Keep deterministic records authoritative, regardless of interpretation.
        records.append({**record, "interpretation": result})
    s["baseline_records"] = records
    s["baseline_report"] = await call(s, "teacher_partner", "baseline_report",
                                     students=s["students"], baseline_records=records)


async def instruction(s):
    show("Teacher baseline report", s["baseline_report"])
    require(confirm("Review baseline evidence and approve instruction plan?"), "Teacher declined")
    notes = ask("Synthetic teacher notes after 15-minute instruction (JSON list)")
    require(isinstance(notes, list) and all(isinstance(n, str) for n in notes), "Expected notes list")
    require(confirm("Confirm simulated instruction completed?"), "Instruction incomplete")
    s["teacher_instruction"] = {"completed": True, "minutes_planned": 15, "notes": notes, "synthetic": True}


async def preparation(s):
    def validate(p):
        require(sorted(r["student_id"] for r in p["learning_requirements"]) ==
                sorted(st["id"] for st in s["students"]), "Learning requirements coverage")
    p = await call(s, "discovery", "learning_preparation", validate,
                   students=s["students"], baseline_records=s["baseline_records"],
                   teacher_instruction=s["teacher_instruction"])
    s["learning_requirements"] = p["learning_requirements"]


async def curiosity(s):
    for student in s["students"]:
        def validate(p):
            require(p["student_id"] == student["id"] and len(p["choices"]) == 3, "Expected three choices")
        p = await call(s, "curiosity", "curriculum_curiosity", validate, student=student,
                       learning_requirements=lookup(s["learning_requirements"], student["id"]))
        show("Exploration choices for " + student["id"], p["choices"])
        while True:
            index = input("Choose 1, 2 or 3: ").strip()
            if index in ("1", "2", "3"):
                student["selected_topic"] = p["choices"][int(index)-1]
                break


async def exploration(s):
    materials = []
    require(s["teacher_instruction"]["completed"], "Teacher instruction required")
    for student in s["students"]:
        def validate(p):
            require(p["student_id"] == student["id"] and bool(p["passage"]), "Invalid material")
            validate_evidence(p, s["approved_evidence"])
        p = await call(s, "discovery", "exploration", validate, student=student,
                       selected_topic=student["selected_topic"],
                       learning_requirements=lookup(s["learning_requirements"], student["id"]),
                       teacher_instruction=s["teacher_instruction"], approved_evidence=s["approved_evidence"])
        p["material_id"] = uuid4().hex
        p["teacher_approved"] = False
        show("Teacher-only candidate", p)
        require(confirm("Approve exact reading and evidence?"), "Material withheld")
        p["teacher_approved"] = True
        materials.append(p)
    s["approved_materials"] = materials


async def practice(s):
    records = []
    for student in s["students"]:
        material = lookup(s["approved_materials"], student["id"])
        require(material["teacher_approved"], "Reading not approved")
        def validate(p):
            validate_assessment(p, s["lesson"], student["id"])
            require(p["passage"] == material["passage"], "Passage must match approved version")
        p = await call(s, "student_partner", "individual", validate, student=student,
                       approved_material=material, approved_evidence=s["approved_evidence"])
        approved_assessment(p)
        responses = []
        for q in p["questions"]:
            key = p["teacher_only_answer_key"][q["question_id"]]
            for attempt in (1, 2):
                response = collect(q, key, attempt)
                responses.append(response)
                if response["result"] == "missing":
                    break
                f = await call(s, "student_partner", "feedback", student=student, question=q,
                               scored_response=response)
                print("Feedback:", f.get("student_feedback", ""))
                if attempt == 2 or response["result"] == "correct" or not f.get("retry_recommended"):
                    break
        records.append({"student_id": student["id"], "assessment": p, "responses": responses,
                        "material_id": material["material_id"]})
    s["individual_records"] = records


async def collaboration(s):
    willing = [st for st in s["students"] if confirm(st["id"] + " willing to collaborate?")]
    groups = []
    if len(willing) >= 2:
        ids = {st["id"] for st in willing}
        p = await call(s, "student_partner", "pair", lambda p: validate_groups(p["groups"], willing),
                       students=willing, individual_records=[r for r in s["individual_records"] if r["student_id"] in ids],
                       approved_materials=[r for r in s["approved_materials"] if r["student_id"] in ids])
        show("Teacher-only group proposal", p)
        if confirm("Approve groups?"):
            groups = p["groups"]
            show("Group activities", groups)
    if not groups:
        print("No approved groups; teacher-assisted participation or defer.")
    observations = ask("Synthetic teacher-recorded group observations (JSON list, [] if none)")
    require(isinstance(observations, list), "Expected list")
    s["collaboration_records"] = {"approved_groups": groups, "observations": observations,
                                  "status": "recorded" if observations else "not_assessed"}


async def exit_check(s):
    records = []
    for student in s["students"]:
        p = await call(s, "student_partner", "exit_assessment", assessment_validator(s, student),
                       student=student, learning_requirements=lookup(s["learning_requirements"], student["id"]),
                       approved_evidence=s["approved_evidence"])
        require(p.get("fictional") is True, "Exit narrative must be labeled fictional")
        approved_assessment(p)
        responses = [collect(q, p["teacher_only_answer_key"][q["question_id"]]) for q in p["questions"]]
        records.append({"student_id": student["id"], "assessment": p, "responses": responses})
    s["exit_records"] = records


async def report(s):
    s["teacher_report"] = await call(s, "teacher_partner", "teacher_review",
        **{k: s[k] for k in ("students", "baseline_records", "individual_records", "exit_records",
                             "collaboration_records", "teacher_instruction")})
    show("Final teacher report", s["teacher_report"])
    s["next_cycle_approved"] = confirm("Approve proposed next lesson?")


FUNCTIONS = (warmup, baseline, instruction, preparation, curiosity, exploration, practice, collaboration, exit_check, report)


class Stage(Executor):
    def __init__(self, index):
        super().__init__(id=STAGES[index])
        self.index = index

    @handler
    async def run(self, state: dict, ctx: WorkflowContext[dict, dict]) -> None:
        await FUNCTIONS[self.index](state)
        next_index = self.index + 1
        save(state, STAGES[next_index] if next_index < len(STAGES) else "complete")
        if next_index == len(STAGES):
            await ctx.yield_output(state)
        else:
            await ctx.send_message(state)


def build_workflow(start="warmup"):
    nodes = [Stage(i) for i in range(STAGES.index(start), len(STAGES))]
    builder = WorkflowBuilder(start_executor=nodes[0])
    for left, right in zip(nodes, nodes[1:]):
        builder.add_edge(left, right)
    return builder.build()
