
from api.schemas.planning import (
    LearningPlan,
    SkillObservationSummary,
)


SKILL_PRIORITY = (
    "vocabulary",
    "sentence_comprehension",
    "inferential_comprehension",
    "evidence_organization",
)


SKILL_OBJECTIVES = {

    "vocabulary": {

        "activity_goal": (
            "Understand the meaning of an important "
            "word using context from the investigation."
        ),

        "learning_evidence_needed": (
            "Observe whether the student can select "
            "an appropriate meaning or application "
            "of the word in context."
        ),
    },

    "sentence_comprehension": {

        "activity_goal": (
            "Understand how ideas are connected "
            "within a sentence or between sentences "
            "in the investigation."
        ),

        "learning_evidence_needed": (
            "Observe whether the student recognizes "
            "a relationship expressed by the text, "
            "such as cause and effect."
        ),
    },

    "inferential_comprehension": {

        "activity_goal": (
            "Connect available evidence to a conclusion "
            "that is not directly stated in the text."
        ),

        "learning_evidence_needed": (
            "Observe whether the student can select "
            "a conclusion supported by the evidence, "
            "rather than merely repeat a stated fact."
        ),
    },

    "evidence_organization": {

        "activity_goal": (
            "Distinguish claims from evidence and "
            "organize related research discoveries."
        ),

        "learning_evidence_needed": (
            "Observe whether the student can identify "
            "which available evidence supports a claim."
        ),
    },
}


def build_learning_plan(
    *,
    learning_memory,
    curriculum_objective,
    eligible_skills,
    max_activities=2,
):
    """
    Select a literacy learning opportunity using
    deterministic observation coverage.

    This is an instructional planning heuristic,
    not a proficiency model or diagnostic system.
    """

    eligible_skills = list(eligible_skills)

    if not eligible_skills:

        raise ValueError(
            "At least one eligible skill is required"
        )

    if len(set(eligible_skills)) != len(
        eligible_skills
    ):

        raise ValueError(
            "Duplicate eligible skills"
        )

    unsupported = (
        set(eligible_skills)
        - set(SKILL_PRIORITY)
    )

    if unsupported:

        raise ValueError(
            "Unsupported planning skills: "
            + ", ".join(sorted(unsupported))
        )

    dimensions = learning_memory["dimensions"]

    histories = {}

    for skill in eligible_skills:

        if skill not in dimensions:

            raise ValueError(
                f"Missing learning history for {skill}"
            )

        histories[skill] = SkillObservationSummary(
            skill=skill,
            **dimensions[skill],
        )

    priority = {
        skill: index

        for index, skill in enumerate(
            SKILL_PRIORITY
        )
    }

    target_skill = min(
        eligible_skills,

        key=lambda skill: (
            histories[skill].total_observations,
            priority[skill],
        ),
    )

    history = histories[target_skill]

    observation_count = history.total_observations

    if observation_count == 0:

        selection_reason = "unobserved_skill"

        selection_rationale = (
            "This eligible literacy skill has no "
            "recorded responses. Offer a meaningful "
            "learning opportunity to collect initial "
            "observations without assuming difficulty."
        )

    else:

        selection_reason = (
            "limited_observation_coverage"
        )

        selection_rationale = (
            "This eligible literacy skill has the "
            "fewest recorded responses, using a fixed "
            "priority order for ties. Additional "
            "practice can broaden the available "
            "learning evidence."
        )

    objectives = SKILL_OBJECTIVES[target_skill]

    return LearningPlan(
        curriculum_objective=curriculum_objective,

        eligible_skills=eligible_skills,

        target_skill=target_skill,

        selection_reason=selection_reason,

        selection_rationale=selection_rationale,

        activity_goal=objectives["activity_goal"],

        learning_evidence_needed=(
            objectives["learning_evidence_needed"]
        ),

        support_mode="standard",

        target_history=history,

        max_activities=max_activities,

        limitations=[
            "Observation counts do not measure "
            "literacy mastery.",

            "Unobserved skills are not assumed "
            "to be weaknesses.",

            "Answer-key matches are not evidence "
            "of independent comprehension.",

            "Initial selection prioritizes coverage, "
            "not estimated reading ability.",

            "Activities must remain connected "
            "to the curriculum objective and "
            "available research evidence.",
        ],
    )
