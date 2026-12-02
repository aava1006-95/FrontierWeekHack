
import pytest

from api.schemas.instruction import (
    InstructionalContract,
)

from api.planning.learning_planner import (
    SKILL_PRIORITY,
)

from api.planning.instructional_contracts import (
    CONTRACTS,
    get_instructional_contract,
    build_instructional_context,
)


def test_all_planner_skills_have_contracts():

    assert set(CONTRACTS) == set(
        SKILL_PRIORITY
    )


def test_vocabulary_requires_word_interpretation():

    contract = get_instructional_contract(
        "vocabulary"
    )

    assert contract.operation == (
        "interpret_word_meaning"
    )

    assert contract.support_strategy == (
        "contextual_word_example"
    )


def test_sentence_comprehension_requires_relationship():

    contract = get_instructional_contract(
        "sentence_comprehension"
    )

    assert contract.operation == (
        "interpret_sentence_relationship"
    )


def test_inference_requires_reasoning():

    contract = get_instructional_contract(
        "inferential_comprehension"
    )

    assert contract.operation == (
        "draw_supported_inference"
    )


def test_evidence_organization_requires_claim_connection():

    contract = get_instructional_contract(
        "evidence_organization"
    )

    assert contract.operation == (
        "connect_claim_and_evidence"
    )


def test_operations_are_distinct():

    operations = {
        contract.operation

        for contract in CONTRACTS.values()
    }

    assert len(operations) == 4


def test_support_strategies_are_distinct():

    strategies = {
        contract.support_strategy

        for contract in CONTRACTS.values()
    }

    assert len(strategies) == 4


def test_contracts_include_activity_requirements():

    for contract in CONTRACTS.values():

        assert contract.required_activity_features

        assert contract.prohibited_activity_features


def test_contracts_include_observation_boundaries():

    for contract in CONTRACTS.values():

        assert contract.observation_boundary


def test_unsupported_skill_is_rejected():

    with pytest.raises(
        ValueError,

        match="Unsupported instructional skill",
    ):

        get_instructional_contract(
            "question_formulation"
        )


def test_contract_is_immutable():

    contract = get_instructional_contract(
        "vocabulary"
    )

    with pytest.raises(ValueError):

        contract.learning_goal = (
            "An unauthorized modification."
        )


def test_instructional_context_is_serializable():

    context = build_instructional_context(
        "vocabulary"
    )

    restored = InstructionalContract.model_validate(
        context
    )

    assert restored == CONTRACTS["vocabulary"]


def test_context_changes_do_not_modify_contract():

    context = build_instructional_context(
        "vocabulary"
    )

    context["required_activity_features"].append(
        "Unauthorized additional requirement."
    )

    original = build_instructional_context(
        "vocabulary"
    )

    assert (
        "Unauthorized additional requirement."
        not in original["required_activity_features"]
    )


def test_contract_version_is_preserved():

    for skill in SKILL_PRIORITY:

        context = build_instructional_context(
            skill
        )

        assert context["contract_version"] == (
            "instruction_v1"
        )
