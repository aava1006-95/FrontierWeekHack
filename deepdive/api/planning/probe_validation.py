
import re

from api.schemas.probe import ProbePlan

from api.schemas.research import EvidencePack

from api.schemas.sensemaking import ActivitySpec


def normalize_text(text):

    return " ".join(
        re.findall(
            r"\w+",
            text.casefold(),
        )
    )


def contains_phrase(text, phrase):

    normalized_text = normalize_text(text)

    normalized_phrase = normalize_text(phrase)

    if not normalized_phrase:

        return False

    return (
        f" {normalized_phrase} "
        in f" {normalized_text} "
    )


def validate_probe_activity(
    *,
    activity,
    probe,
    evidence,
    original_passage,
    original_passage_id,
    previous_activities=(),
):

    # Revalidate serialized content rather than
    # trusting an already-created mutable model.

    activity = ActivitySpec.model_validate(
        activity.model_dump(mode="json")
        if isinstance(activity, ActivitySpec)
        else activity
    )

    probe = ProbePlan.model_validate(
        probe
    )

    evidence = EvidencePack.model_validate(
        evidence
    )

    previous_activities = [
        ActivitySpec.model_validate(item)

        for item in previous_activities
    ]

    if evidence.status == "blocked":

        raise ValueError(
            "Cannot generate a research probe "
            "from blocked evidence"
        )

    if not evidence.cards:

        raise ValueError(
            "Probe requires available discoveries"
        )

    if activity.skill != probe.target_skill:

        raise ValueError(
            "Activity skill does not match probe"
        )

    if activity.support_mode != probe.support_mode:

        raise ValueError(
            "Activity support mode does not match probe"
        )

    if activity.design is None:

        raise ValueError(
            "Probe activity requires design metadata"
        )

    design = activity.design

    contract = probe.instructional_contract

    if design.operation != contract.operation:

        raise ValueError(
            "Activity operation does not match "
            "instructional contract"
        )

    expected_type = (
        "independent_exit"

        if probe.stage == "transfer_check"

        else "select"
    )

    if activity.type != expected_type:

        raise ValueError(
            "Activity type does not match probe stage"
        )

    if len(activity.options) != 3:

        raise ValueError(
            "Expected exactly three answer options"
        )

    normalized_options = [
        normalize_text(option.text)

        for option in activity.options
    ]

    if any(
        not option

        for option in normalized_options
    ):

        raise ValueError(
            "Answer option cannot be blank"
        )

    if len(set(normalized_options)) != 3:

        raise ValueError(
            "Duplicate answer option text"
        )

    if (
        not probe.allows_hint

        and activity.hint is not None
    ):

        raise ValueError(
            "Probe does not allow hints"
        )

    if (
        not probe.allows_learning_support

        and activity.learning_support is not None
    ):

        raise ValueError(
            "Probe does not allow learning support"
        )

    if probe.stage == "scaffolded_application":

        if (
            not activity.learning_support

            or not activity.learning_support.strip()
        ):

            raise ValueError(
                "Scaffold requires learning support"
            )

    allowed_evidence_ids = {
        card.id

        for card in evidence.cards
    }

    allowed_passage_ids = {
        original_passage_id,

        *[
            card.passage_id
            for card in evidence.cards
        ],
    }

    if not set(
        activity.evidence_ids
    ).issubset(allowed_evidence_ids):

        raise ValueError(
            "Unknown evidence reference"
        )

    if not set(
        activity.passage_ids
    ).issubset(allowed_passage_ids):

        raise ValueError(
            "Unknown passage reference"
        )

    if design.material.origin == "research_based":

        if not activity.evidence_ids:

            raise ValueError(
                "Research-based material requires "
                "evidence references"
            )

    elif design.material.origin == "original_reading":

        if original_passage_id not in activity.passage_ids:

            raise ValueError(
                "Original reading material requires "
                "the original passage reference"
            )

        if not contains_phrase(
            original_passage,

            design.material.text,
        ):

            raise ValueError(
                "Original reading material must "
                "appear in the supplied reading"
            )

    elif design.material.origin == "instructional_example":

        if activity.evidence_ids:

            raise ValueError(
                "Constructed examples must not "
                "be attributed to research evidence"
            )

        if activity.passage_ids:

            raise ValueError(
                "Constructed examples must not "
                "be attributed to retrieved passages"
            )

    if (
        probe.stage == "transfer_check"

        and design.material.origin
        != "instructional_example"
    ):

        raise ValueError(
            "Transfer requires unfamiliar "
            "instructional material"
        )

    if design.operation == "interpret_word_meaning":

        if not contains_phrase(
            design.material.text,

            design.target_word,
        ):

            raise ValueError(
                "Target word must appear "
                "in the reading material"
            )

        if not contains_phrase(
            activity.prompt,

            design.target_word,
        ):

            raise ValueError(
                "Vocabulary prompt must reference "
                "the target word"
            )

    if (
        design.operation
        == "connect_claim_and_evidence"
    ):

        if not contains_phrase(
            activity.prompt,

            design.claim_to_evaluate,
        ):

            raise ValueError(
                "Evidence prompt must reference "
                "the claim to evaluate"
            )

    correct_option = next(
        option

        for option in activity.options

        if option.id == activity.answer_key
    )

    # Detect obvious copying of complete answer
    # text into additional teaching or hints.

    if activity.learning_support:

        if contains_phrase(
            activity.learning_support,

            correct_option.text,
        ):

            raise ValueError(
                "Learning support reveals "
                "the complete expected answer"
            )

    if activity.hint:

        if contains_phrase(
            activity.hint,

            correct_option.text,
        ):

            raise ValueError(
                "Hint reveals the complete "
                "expected answer"
            )

    previous_by_id = {
        item.id: item

        for item in previous_activities
    }

    if activity.id in previous_by_id:

        raise ValueError(
            "Activity ID has already been used"
        )

    for previous in previous_activities:

        if (
            previous.investigation_id
            != activity.investigation_id
        ):

            raise ValueError(
                "Previous activity belongs to "
                "another investigation"
            )

    if probe.previous_activity_id is not None:

        previous = previous_by_id.get(
            probe.previous_activity_id
        )

        if previous is None:

            raise ValueError(
                "Previous probe activity not found"
            )

        if previous.design is None:

            raise ValueError(
                "Previous probe requires "
                "instructional design metadata"
            )

        if previous.skill != activity.skill:

            raise ValueError(
                "Follow-up must preserve "
                "the literacy skill"
            )

        if (
            normalize_text(
                previous.design.target_concept
            )
            != normalize_text(
                design.target_concept
            )
        ):

            raise ValueError(
                "Follow-up must preserve "
                "the target concept"
            )

        if design.operation == "interpret_word_meaning":

            if (
                normalize_text(
                    previous.design.target_word
                )
                != normalize_text(
                    design.target_word
                )
            ):

                raise ValueError(
                    "Vocabulary follow-up must "
                    "preserve the target word"
                )

    current_material = normalize_text(
        design.material.text
    )

    if probe.requires_new_material:

        known_material = [
            original_passage,

            *[
                card.accessible_claim

                for card in evidence.cards
            ],

            *[
                card.supporting_quote

                for card in evidence.cards
            ],
        ]

        for previous in previous_activities:

            if previous.design is not None:

                known_material.append(
                    previous.design.material.text
                )

            if previous.learning_support:

                known_material.append(
                    previous.learning_support
                )

            if previous.hint:

                known_material.append(
                    previous.hint
                )

        for material in known_material:

            if contains_phrase(
                material,

                current_material,
            ):

                raise ValueError(
                    "Follow-up reuses previously "
                    "available material"
                )

    # Repeating a generic question stem is acceptable
    # when the reading material is genuinely different.
    # The combination of prompt and material must differ.

    for previous in previous_activities:

        if previous.design is None:

            continue

        if (
            normalize_text(previous.prompt)
            == normalize_text(activity.prompt)

            and normalize_text(
                previous.design.material.text
            )
            == current_material
        ):

            raise ValueError(
                "Activity repeats a previous task"
            )

    return activity
