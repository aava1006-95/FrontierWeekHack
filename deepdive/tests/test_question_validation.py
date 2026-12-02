
import pytest

from api.schemas.curiosity import CuriosityOutput

from api.planning.question_validation import (
    validate_question_choices,
)


def make_result():

    questions = [
        "Why do turtles eat plastic?",
        "How does plastic travel through rivers?",
        "Can tiny pieces of plastic hurt fish?",
    ]

    return CuriosityOutput.model_validate({
        "questions": [
            {
                "id": f"q{index}",

                "question": question,

                "type": "cause_effect",

                "passage_id": "p1",

                "objective_id": "o1",

                "search_topics": [
                    "plastic pollution"
                ],

                "prediction_options": [
                    "Prediction one.",
                    "Prediction two.",
                    "Prediction three.",
                ],
            }

            for index, question in enumerate(
                questions
            )
        ]
    })


def validate(result, context=None):

    return validate_question_choices(
        result,

        passage_id="p1",

        objective_id="o1",

        exploration_context=context,
    )


def test_valid_questions_are_accepted():

    result = make_result()

    assert validate(result) == result


def test_requires_exactly_three_questions():

    result = make_result()

    result.questions.pop()

    with pytest.raises(
        ValueError,

        match="exactly three",
    ):

        validate(result)


def test_duplicate_question_ids_rejected():

    result = make_result()

    result.questions[1].id = (
        result.questions[0].id
    )

    with pytest.raises(
        ValueError,

        match="Duplicate question ID",
    ):

        validate(result)


def test_duplicate_question_text_rejected():

    result = make_result()

    result.questions[1].question = (
        " WHY DO TURTLES EAT PLASTIC? "
    )

    with pytest.raises(
        ValueError,

        match="Duplicate question text",
    ):

        validate(result)


def test_previous_question_rejected():

    context = {
        "curiosity": {
            "recent_selected_questions": [
                "Why do turtles eat plastic?"
            ]
        }
    }

    with pytest.raises(
        ValueError,

        match="previous investigation",
    ):

        validate(
            make_result(),
            context,
        )


def test_pending_followup_can_be_offered_again():

    context = {
        "curiosity": {
            "recent_selected_questions": [
                "Why do turtles eat plastic?"
            ],

            "pending_followups": [
                "Why do turtles eat plastic?"
            ],
        }
    }

    result = make_result()

    assert validate(
        result,
        context,
    ) == result


def test_duplicate_predictions_rejected():

    result = make_result()

    result.questions[0].prediction_options = [
        "Prediction one.",
        "PREDICTION ONE.",
        "Prediction three.",
    ]

    with pytest.raises(
        ValueError,

        match="Duplicate prediction",
    ):

        validate(result)


def test_uncertainty_option_rejected():

    result = make_result()

    result.questions[0].prediction_options = [
        "Prediction one.",
        "Prediction two.",
        "I'm not sure yet",
    ]

    with pytest.raises(
        ValueError,

        match="Uncertainty option",
    ):

        validate(result)


def test_wrong_passage_rejected():

    result = make_result()

    result.questions[0].passage_id = (
        "wrong_passage"
    )

    with pytest.raises(
        ValueError,

        match="Invalid passage ID",
    ):

        validate(result)


def test_wrong_objective_rejected():

    result = make_result()

    result.questions[0].objective_id = (
        "wrong_objective"
    )

    with pytest.raises(
        ValueError,

        match="Invalid objective ID",
    ):

        validate(result)
