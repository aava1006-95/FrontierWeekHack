"""V2 deterministic assessment and evidence checks (no model required)."""
from uuid import uuid4
from collections import Counter


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate_assessment(proposal, lesson, student_id):
    require(proposal["student_id"] == student_id, "Student ID mismatch")
    require(bool(proposal["passage"].strip()), "Missing passage")
    questions, keys = proposal["questions"], proposal["teacher_only_answer_key"]
    ids = [q["question_id"] for q in questions]
    require(len(ids) == len(set(ids)) and set(ids) == set(keys), "Question/key mismatch")
    require(Counter(q["objective_reference"] for q in questions) ==
            Counter(o["id"] for o in lesson["objectives"]), "Objective coverage mismatch")
    for q in questions:
        require(q["response_type"] == "single_select", "Expected single_select")
        options = q["options"]
        require(len(options) == 4 and {o["option_id"] for o in options} == set("ABCD"),
                "Expected A/B/C/D options")
        unsure = {o["option_id"] for o in options if "not sure" in o["text"].lower()}
        require(len(unsure) == 1 and keys[q["question_id"]] in set("ABCD") - unsure,
                "Invalid answer or uncertainty option")
    return proposal


def score(q, key, answer, *, attempt=1, support_used="none"):
    options = {o["option_id"]: o["text"] for o in q["options"]}
    require(answer is None or answer in options, "Unknown answer")
    result = ("missing" if answer is None else
              "uncertain" if "not sure" in options[answer].lower() else
              "correct" if answer == key else "incorrect")
    return {"response_id": uuid4().hex, "question_id": q["question_id"],
            "objective_reference": q["objective_reference"], "response_type": q["response_type"],
            "selected_option": answer, "result": result, "attempt": attempt,
            "support_used": support_used, "synthetic": True}


def validate_evidence(material, sources):
    indexed = {s["source_id"]: s["text"] for s in sources}
    require(isinstance(material["evidence"], list) and bool(material["evidence"]), "Missing evidence")
    for item in material["evidence"]:
        require(item["source_id"] in indexed and bool(item["quote"].strip()) and
                item["quote"] in indexed[item["source_id"]], "Unsupported source quotation")
    return material


def validate_groups(groups, students):
    ids = [s["id"] for s in students]
    require(Counter(s for g in groups for s in g["student_ids"]) == Counter(ids),
            "Group coverage mismatch")
    require(sum(len(g["student_ids"]) == 3 for g in groups) <= 1, "Too many trios")
    for g in groups:
        members = g["student_ids"]
        require(len(members) in (2, 3) and g["group_size"] == len(members), "Invalid group size")
        require(Counter(r["student_id"] for r in g["roles"]) == Counter(members), "Role mismatch")
    return groups
