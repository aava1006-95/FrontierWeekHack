
from hashlib import sha256

from api.schemas.research import EvidencePack

from api.storage.learning_store import serialize


def stable_discovery_id(
    investigation_id,
    evidence_id,
):

    digest = sha256(
        serialize([
            investigation_id,
            "discovery",
            evidence_id,
        ]).encode("utf-8")
    ).hexdigest()

    return f"discovery_{digest}"


def build_discovery_nodes(
    *,
    investigation_id,
    root_node_id,
    root_question_id,
    evidence,
):
    """
    Project previously persisted evidence
    into stable discovery nodes.

    This function does not retrieve sources,
    invoke agents, or independently verify claims.
    """

    if evidence is None:

        return {
            "nodes": [],
            "edges": [],
        }

    evidence = EvidencePack.model_validate(
        evidence
    )

    if evidence.question_id != root_question_id:

        raise ValueError(
            "Evidence does not belong to "
            "the root question"
        )

    if evidence.status == "blocked" and evidence.cards:

        raise ValueError(
            "Blocked research cannot contain discoveries"
        )

    if (
        evidence.status == "sufficient"
        and len(evidence.cards) < 2
    ):

        raise ValueError(
            "Sufficient research requires "
            "at least two evidence cards"
        )

    sources = {}

    for source in evidence.sources:

        if source.source_id in sources:

            raise ValueError(
                "Duplicate source identifier"
            )

        sources[source.source_id] = source

    seen_cards = set()

    nodes = []
    edges = []

    for card in evidence.cards:

        if card.id in seen_cards:

            raise ValueError(
                "Duplicate evidence identifier"
            )

        seen_cards.add(card.id)

        source = sources.get(card.source_id)

        if source is None:

            raise ValueError(
                "Discovery has no matching source"
            )

        node_id = stable_discovery_id(
            investigation_id,
            card.id,
        )

        node = {
            "node_id": node_id,

            "investigation_id": investigation_id,

            "parent_node_id": root_node_id,

            "node_type": "discovery",

            "content": card.accessible_claim,

            "origin": "research_evidence",

            "status": "available",

            "metadata": {
                "evidence_id": card.id,
                "question_id": evidence.question_id,
                "source_id": card.source_id,
                "passage_id": card.passage_id,
                "supporting_quote": card.supporting_quote,
                "support_type": card.support_type,
                "research_status": evidence.status,

                "source": source.model_dump(
                    mode="json"
                ),
            },
        }

        edge = {
            "from_node_id": root_node_id,

            "to_node_id": node_id,

            "relationship": "has_discovery",
        }

        nodes.append(node)

        edges.append(edge)

    return {
        "nodes": nodes,
        "edges": edges,
    }
