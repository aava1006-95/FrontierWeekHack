
from api.schemas.instruction import (
    InstructionalContract,
)


CONTRACTS = {

    "vocabulary": InstructionalContract(

        skill="vocabulary",

        operation="interpret_word_meaning",

        support_strategy=(
            "contextual_word_example"
        ),

        learning_goal=(
            "Understand the meaning or appropriate "
            "use of a specific word in context."
        ),

        required_activity_features=(

            "Identify one meaningful target word.",

            "Present the target word in a short "
            "understandable context.",

            "Require the student to interpret "
            "the word's meaning or application.",

            "Provide plausible alternatives with "
            "different meanings or applications.",
        ),

        prohibited_activity_features=(

            "Ask only for a scientific fact.",

            "Ask about the investigation topic "
            "without testing the target word.",

            "Repeat the complete correct option "
            "inside introductory support.",

            "Require an unsupported scientific claim.",
        ),

        observation_boundary=(
            "A response shows an answer selection "
            "about a specific word in the provided "
            "context. It does not establish broad "
            "vocabulary knowledge."
        ),
    ),

    "sentence_comprehension": InstructionalContract(

        skill="sentence_comprehension",

        operation=(
            "interpret_sentence_relationship"
        ),

        support_strategy=(
            "sentence_relationship_breakdown"
        ),

        learning_goal=(
            "Understand a relationship between "
            "ideas expressed in supplied text."
        ),

        required_activity_features=(

            "Present a specific sentence or "
            "short pair of related sentences.",

            "Identify a meaningful relationship "
            "such as cause, contrast, condition "
            "or sequence.",

            "Require interpretation of the "
            "relationship expressed in the text.",

            "Use alternatives that represent "
            "different possible interpretations.",
        ),

        prohibited_activity_features=(

            "Ask only for an unrelated definition.",

            "Ask for an isolated scientific fact "
            "without interpreting a relationship.",

            "Provide the complete interpretation "
            "as the answer immediately before "
            "the question.",

            "Introduce an unsupported relationship.",
        ),

        observation_boundary=(
            "A response describes selection of an "
            "interpretation of the supplied sentence "
            "relationship under the recorded "
            "support conditions."
        ),
    ),

    "inferential_comprehension": InstructionalContract(

        skill="inferential_comprehension",

        operation="draw_supported_inference",

        support_strategy="guided_reasoning",

        learning_goal=(
            "Connect available information to a "
            "reasonable conclusion that is not "
            "directly stated in the supplied text."
        ),

        required_activity_features=(

            "Present enough information to "
            "support a reasonable inference.",

            "Require a reasoning step beyond "
            "direct factual recall.",

            "Preserve uncertainty when the "
            "evidence supports only a possibility.",

            "Include alternatives that distinguish "
            "supported and unsupported conclusions.",
        ),

        prohibited_activity_features=(

            "Ask the student to repeat a "
            "directly stated fact.",

            "Present a speculative conclusion "
            "as an established fact.",

            "Require information absent from "
            "the supplied material.",

            "Treat a reported research gap as "
            "a verified scientific finding.",
        ),

        observation_boundary=(
            "A response describes selection of a "
            "supported conclusion in a specific "
            "context. It does not establish "
            "independent reasoning mastery."
        ),
    ),

    "evidence_organization": InstructionalContract(

        skill="evidence_organization",

        operation="connect_claim_and_evidence",

        support_strategy="claim_evidence_mapping",

        learning_goal=(
            "Identify relevant information that "
            "supports, limits or challenges a "
            "specific claim."
        ),

        required_activity_features=(

            "Present a clear claim or explanation.",

            "Present identifiable pieces of "
            "available information.",

            "Require a decision about which "
            "information supports or limits "
            "the claim.",

            "Preserve source and evidence "
            "relationships in activity metadata.",
        ),

        prohibited_activity_features=(

            "Ask only for an isolated fact.",

            "Require evidence that Research "
            "has not retrieved.",

            "Treat all available discoveries "
            "as equally relevant to every claim.",

            "Claim that selecting an option "
            "demonstrates independent synthesis.",
        ),

        observation_boundary=(
            "A response describes an evidence "
            "selection for a particular claim. "
            "It does not establish independent "
            "organization or synthesis of sources."
        ),
    ),
}


def get_instructional_contract(skill):

    if skill not in CONTRACTS:

        raise ValueError(
            f"Unsupported instructional skill: {skill}"
        )

    return CONTRACTS[skill]


def build_instructional_context(skill):

    contract = get_instructional_contract(
        skill
    )

    return contract.model_dump(
        mode="json"
    )
