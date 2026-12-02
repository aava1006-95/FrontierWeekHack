
from api.schemas.curiosity import CuriosityOutput


def normalize_question(text):

    return " ".join(
        text.casefold().strip().split()
    ).rstrip("?.!").strip()


def validate_question_choices(
    result: CuriosityOutput,
    *,
    passage_id,
    objective_id,
    exploration_context=None,
):

    result = CuriosityOutput.model_validate(
        result
    )

    if len(result.questions) != 3:

        raise ValueError(
            "Expected exactly three questions"
        )

    context = exploration_context or {}

    curiosity = context.get(
        "curiosity",
        {},
    )

    pending = {
        normalize_question(question)

        for question in curiosity.get(
            "pending_followups",
            [],
        )
    }

    previous_questions = {
        normalize_question(question)

        for question in curiosity.get(
            "recent_selected_questions",
            [],
        )
    }

    # An explicitly selected pending follow-up
    # may legitimately be offered again.
    previous_questions -= pending

    seen_ids = set()

    seen_questions = set()

    for question in result.questions:

        if question.passage_id != passage_id:

            raise ValueError(
                "Invalid passage ID"
            )

        if question.objective_id != objective_id:

            raise ValueError(
                "Invalid objective ID"
            )

        if question.id in seen_ids:

            raise ValueError(
                "Duplicate question ID"
            )

        seen_ids.add(question.id)

        normalized = normalize_question(
            question.question
        )

        if not normalized:

            raise ValueError(
                "Question cannot be empty"
            )

        if normalized in seen_questions:

            raise ValueError(
                "Duplicate question text"
            )

        if normalized in previous_questions:

            raise ValueError(
                "Question repeats a previous "
                "investigation"
            )

        seen_questions.add(normalized)

        predictions = [
            " ".join(
                prediction.casefold().split()
            ).rstrip("?.!").strip()

            for prediction in
            question.prediction_options
        ]

        if any(
            not prediction
            for prediction in predictions
        ):

            raise ValueError(
                "Prediction cannot be empty"
            )

        if len(set(predictions)) != len(
            predictions
        ):

            raise ValueError(
                "Duplicate prediction options"
            )

        if "i'm not sure yet" in predictions:

            raise ValueError(
                "Uncertainty option is added "
                "by the application"
            )

    return result
