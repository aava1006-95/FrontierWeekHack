"""Structural safeguards; scientific correctness still needs teacher review."""
from collections import Counter
from urllib.parse import urlparse


def require(condition, message):
    if not condition:
        raise ValueError(message)


def approved_evidence(evidence, domains):
    ids = set()
    for source in evidence:
        sid = source["source_id"]
        require(sid not in ids, "Duplicate source ID")
        ids.add(sid)
        require(bool(source.get("text") or source.get("quote")), "Empty evidence")
        if sid != "teacher_reading":
            url = urlparse(source.get("url", ""))
            require(url.scheme == "https" and any(
                url.hostname == d or (url.hostname or "").endswith("." + d)
                for d in domains), "Unapproved source domain")
    return evidence


def validate_questions(questions, key):
    require(bool(questions), "No questions")
    ids = [q["question_id"] for q in questions]
    require(len(ids) == len(set(ids)) and set(ids) == set(key), "Invalid question IDs/key")
    for q in questions:
        kind = q["response_type"]
        require(kind in {"single_select", "multi_select", "matching"}, "Unsupported content format")
        options = q.get("matching_options" if kind == "matching" else "options", [])
        option_ids = {o["option_id"] for o in options}
        require(len(option_ids) == len(options), "Duplicate option IDs")
        unsure = {o["option_id"] for o in options if "not sure" in o["text"].lower()}
        require(bool(unsure), "Missing uncertainty option")
        k = key[q["question_id"]]
        if kind == "matching":
            matches = k.get("correct_matches", k)
            item_ids = [i["item_id"] for i in q["matching_items"]]
            require(len(item_ids) == len(set(item_ids)) and set(matches) == set(item_ids), "Invalid matching key")
            answers = list(matches.values())
            reuse = q.get("reusable_options", [])
            require(isinstance(reuse, list), "reusable_options must be a list")
            require(set(reuse) <= option_ids, "Unknown reusable option")
            require(all(n == 1 or (q.get("allow_option_reuse") and o in reuse)
                        for o, n in Counter(answers).items()), "Invalid key reuse")
        elif kind == "single_select":
            answers = [k.get("correct_option_id") if isinstance(k, dict) else k]
        else:
            answers = k.get("correct_option_ids") if isinstance(k, dict) else k
            require(isinstance(answers, list) and bool(answers), "Invalid multi-select key")
        require(set(answers) <= option_ids - unsure, "Invalid correct answer")


def validate_groups(groups, student_ids):
    assigned = [sid for group in groups for sid in group["student_ids"]]
    require(Counter(assigned) == Counter(student_ids), "Group coverage mismatch")
    for group in groups:
        members = group["student_ids"]
        require(len(members) >= 2 and group["group_size"] == len(members), "Invalid group size")
        require(Counter(r["student_id"] for r in group["roles"]) == Counter(members), "Invalid roles")


def release_allowed(review, material_id):
    return (review.get("decision") in {"approved", "edited_and_approved"}
            and review.get("instruction_completed") is True
            and material_id in review.get("approved_material_ids", []))


def student_view(value):
    """Only call on explicitly selected public fields, never on the full state."""
    if isinstance(value, dict):
        return {k: student_view(v) for k, v in value.items()
                if not k.startswith("teacher_only") and k not in {
                    "answer_key", "expected_answer", "correct_matches",
                    "correct_option_id", "correct_option_ids", "correct_answers",
                    "explanation", "hint", "prior_knowledge_observations",
                    "english_support", "language_goal", "observation"}}
    if isinstance(value, list):
        return [student_view(v) for v in value]
    return value
