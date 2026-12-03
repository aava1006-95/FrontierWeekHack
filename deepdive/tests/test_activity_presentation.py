from api.planning.activity_presentation import (
    presentation_metadata, vary_answer_position,
)
from api.schemas.sensemaking import ActivitySpec


def example():
    return ActivitySpec(
        id="activity_example", investigation_id="investigation_example",
        skill="vocabulary", type="select",
        prompt="What does retain mean?",
        design={
            "operation": "interpret_word_meaning",
            "target_concept": "word meaning",
            "target_word": "retain",
            "material": {
                "text": "A sponge can retain water even after it is lifted.",
                "origin": "instructional_example",
            },
            "answer_justification": "Retain means to keep something.",
        },
        passage_ids=[], evidence_ids=[],
        options=[{"id": "a", "text": "Keep"},
                 {"id": "b", "text": "Lose"},
                 {"id": "c", "text": "Measure"}],
        answer_key="a", feedback_by_option={"a": "Yes", "b": "Try again", "c": "Try again"},
        hint=None, guidance_version=0, support_mode="standard",
    )


def test_rotation_preserves_assessment_and_covers_every_position():
    original = example()
    variants = [vary_answer_position(original, [original] * n) for n in range(3)]
    assert {next(i for i, o in enumerate(a.options) if o.id == a.answer_key)
            for a in variants} == {0, 1, 2}
    for activity in variants:
        assert activity.answer_key == original.answer_key
        assert activity.feedback_by_option == original.feedback_by_option
        assert activity.model_dump(exclude={"options"}) == original.model_dump(exclude={"options"})
        assert {o.id: o.text for o in activity.options} == {o.id: o.text for o in original.options}
    assert original.options[0].id == "a"


def test_rotation_is_stable():
    assert vary_answer_position(example()) == vary_answer_position(example())


def test_metadata_does_not_disclose_internal_answers():
    assert presentation_metadata(example()) == {
        "kind": "word_detective", "material_origin": "instructional_example",
        "target_word": "retain",
    }
