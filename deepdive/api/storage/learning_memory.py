
def summarize_learning_profile(profile):
    """
    Create a compact learning-history summary.

    Counts describe observed answer selections,
    not demonstrated literacy mastery.
    """

    dimensions = {}

    for skill, data in profile["dimensions"].items():

        dimensions[skill] = {
            "practice_responses": (
                data["practice_attempts"]
            ),
            "practice_answer_key_matches": (
                data["practice_correct"]
            ),
            "independent_responses": (
                data["independent_attempts"]
            ),
            "independent_answer_key_matches": (
                data["independent_correct"]
            ),
            "hints_used": data["hints_used"],
        }

    return {
        "dimensions": dimensions,
        "limitations": [
            "Counts describe observed answer selections.",
            "Practice is not independent assessment.",
            "Correct selections do not establish mastery.",
            "Incorrect selections do not establish a "
            "specific learning difficulty.",
            "Unobserved skills must not be rated.",
        ],
    }


def build_history_context(memory, target_skill):
    """
    Provide bounded historical context relevant
    to the current activity.
    """

    dimension = memory["dimensions"][target_skill]

    practice = dimension["practice_responses"]

    independent = dimension["independent_responses"]

    if practice == 0 and independent == 0:

        return (
            "No previous observations are available "
            "for this target skill. Do not assume "
            "a strength or difficulty."
        )

    return (
        f"Earlier investigations recorded "
        f"{practice} practice responses, "
        f"including "
        f"{dimension['practice_answer_key_matches']} "
        f"answer-key matches, and "
        f"{independent} independent responses, "
        f"including "
        f"{dimension['independent_answer_key_matches']} "
        f"answer-key matches. "
        f"Hints were requested "
        f"{dimension['hints_used']} times. "
        "Use this only as tentative instructional "
        "context. Do not infer mastery, reading "
        "level or a learning difficulty. "
        "Offer clear, accessible support when useful."
    )
