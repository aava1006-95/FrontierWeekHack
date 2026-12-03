"""Competition activity presentation, independent of assessment semantics."""
from hashlib import sha256

from api.schemas.sensemaking import ActivitySpec


def vary_answer_position(activity: ActivitySpec, previous_activities=()) -> ActivitySpec:
    """Use stable option IDs; never change the key, feedback or material."""
    options = list(activity.options)
    correct = next(option for option in options if option.id == activity.answer_key)
    others = [option for option in options if option.id != activity.answer_key]
    seed = int.from_bytes(sha256(activity.investigation_id.encode()).digest()[:4], "big")
    position = (seed + len(previous_activities)) % len(options)
    others.insert(position, correct)
    payload = activity.model_dump(mode="json")
    payload["options"] = [option.model_dump(mode="json") for option in others]
    return ActivitySpec.model_validate(payload)


def presentation_metadata(activity: ActivitySpec) -> dict:
    """Allowlisted UI hints; deliberately excludes key and justification."""
    design = activity.design
    if design is None:
        return {"kind": "choice", "material_origin": None}
    kind = {
        "interpret_word_meaning": "word_detective",
        "interpret_sentence_relationship": "sentence_connection",
        "draw_supported_inference": "inference_builder",
        "connect_claim_and_evidence": "evidence_match",
    }.get(design.operation, "choice")
    result = {"kind": kind, "material_origin": design.material.origin}
    if kind == "word_detective":
        result["target_word"] = design.target_word
    if kind == "evidence_match":
        result["claim"] = design.claim_to_evaluate
    return result


QUALITY_INSTRUCTIONS = (
    "For sentence relationships, use an explicit relationship between the ideas, "
    "not merely one event making another possible. Prefer a clear connective or "
    "a self-contained constructed example if original evidence is ambiguous. "
    "Make the three options comparable in length and plausibility. "
    "For transfer, change setting and surface details, not just wording. "
    "For evidence matching, put three distinct candidate pieces of information "
    "in the options and ask which best supports the stated claim. "
    "Do not state unsupported research conclusions. "
    "For vocabulary, use a word in context with a meaningful clue in the material. "
    "For inference, require a conclusion supported by the displayed material. "
    "The correct choice must be uniquely defensible from the material."
)
