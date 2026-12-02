
import pytest

from api.schemas.curiosity import QuestionOption
from api.schemas.research import EvidencePack

from api.storage.classroom_store import ClassroomStore

from api.storage.curiosity_store import (
    CuriosityStore,
)

from api.storage.discovery_graph import (
    build_discovery_nodes,
)

from api.storage.curiosity_profile import (
    CuriosityProfileStore,
)


ALEX = "student_demo_001"
JORDAN = "student_demo_002"

INVESTIGATION_ID = "curiosity_test_001"


@pytest.fixture
def context(tmp_path):

    path = tmp_path / "curiosity.db"

    classroom = ClassroomStore(path)

    classroom.ensure_demo_classroom()

    learning = classroom.learning

    curiosity = CuriosityStore(path)

    profiles = CuriosityProfileStore(path)

    question = QuestionOption(
        id="q1",

        question="Why do marine animals eat plastic?",

        type="cause_effect",

        passage_id="p1",

        objective_id="o1",

        search_topics=[
            "Marine Animals",
            "marine animals",
            "plastic pollution",
        ],

        prediction_options=[
            "It might look like food.",
            "It might smell like food.",
            "Animals might swallow it accidentally.",
        ],
    )

    learning.start_investigation(
        investigation_id=INVESTIGATION_ID,

        student_id=ALEX,

        question=question.question,

        prediction="It might look like food.",

        passage="Marine animals may swallow plastic.",
    )

    return {
        "path": path,
        "learning": learning,
        "curiosity": curiosity,
        "profiles": profiles,
        "question": question,
    }


def register_root(context):

    return context["curiosity"].register_root_question(
        investigation_id=INVESTIGATION_ID,

        student_id=ALEX,

        question=context["question"],
    )


def get_graph(context):

    return context["curiosity"].get_graph(
        investigation_id=INVESTIGATION_ID,

        student_id=ALEX,
    )


def get_profile(context):

    return context["profiles"].get_profile(
        student_id=ALEX,
    )


def make_evidence():

    return EvidencePack(
        question_id="q1",

        status="insufficient",

        cards=[
            {
                "id": "card1",

                "accessible_claim": (
                    "Some marine animals mistake "
                    "plastic for food."
                ),

                "source_id": "fixture_source",

                "passage_id": "fixture_passage",

                "supporting_quote": (
                    "Animals may mistake "
                    "plastic for food."
                ),

                "support_type": "fact",
            }
        ],

        sources=[
            {
                "source_id": "fixture_source",

                "title": "Synthetic Evidence Fixture",

                "publisher": "Test Fixture",

                "url": "https://example.invalid/research",

                "retrieved_at": "2026-01-01T00:00:00Z",
            }
        ],

        missing_context=[
            "Which types of plastic resemble food?"
        ],
    )


def record_research(context):

    evidence = make_evidence()

    context["learning"].save_checkpoint(
        investigation_id=INVESTIGATION_ID,

        state={
            "question": context["question"].model_dump(
                mode="json"
            ),

            "evidence": evidence.model_dump(
                mode="json"
            ),
        },
    )

    return context["curiosity"].record_research_outcome(
        investigation_id=INVESTIGATION_ID,

        student_id=ALEX,

        evidence=evidence,
    )


def suggest_followup(context, root_id):

    return context["curiosity"].suggest_followup(
        investigation_id=INVESTIGATION_ID,

        student_id=ALEX,

        parent_node_id=root_id,

        question="What plastic objects resemble jellyfish?",
    )


def test_root_registration(context):

    root_id = register_root(context)

    graph = get_graph(context)

    assert graph["root_node_id"] == root_id

    assert len(graph["nodes"]) == 1

    assert graph["nodes"][0]["origin"] == "ai_selected"

    assert graph["nodes"][0]["status"] == "selected"


def test_root_registration_is_idempotent(context):

    first = register_root(context)

    second = register_root(context)

    assert first == second

    assert len(get_graph(context)["nodes"]) == 1


def test_wrong_student_cannot_read_graph(context):

    register_root(context)

    with pytest.raises(PermissionError):

        context["curiosity"].get_graph(
            investigation_id=INVESTIGATION_ID,

            student_id=JORDAN,
        )


def test_wrong_student_cannot_register_root(context):

    with pytest.raises(PermissionError):

        context["curiosity"].register_root_question(
            investigation_id=INVESTIGATION_ID,

            student_id=JORDAN,

            question=context["question"],
        )


def test_research_must_be_persisted_first(context):

    register_root(context)

    with pytest.raises(
        ValueError,

        match="persisted",
    ):

        context["curiosity"].record_research_outcome(
            investigation_id=INVESTIGATION_ID,

            student_id=ALEX,

            evidence=make_evidence(),
        )


def test_partial_research_preserves_gap(context):

    register_root(context)

    result = record_research(context)

    assert result["root_status"] == "unresolved"

    assert len(result["research_gap_ids"]) == 1

    graph = get_graph(context)

    gaps = [
        node
        for node in graph["nodes"]
        if node["node_type"] == "research_gap"
    ]

    assert len(gaps) == 1

    assert gaps[0]["status"] == "unresolved"


def test_research_replay_does_not_duplicate_nodes(context):

    register_root(context)

    first = record_research(context)

    second = record_research(context)

    assert first == second

    graph = get_graph(context)

    assert len(graph["nodes"]) == 3

    assert len(graph["edges"]) == 2


def test_discovery_provenance_is_preserved(context):

    root_id = register_root(context)

    record_research(context)

    graph = get_graph(context)

    discoveries = [
        node
        for node in graph["nodes"]
        if node["node_type"] == "discovery"
    ]

    assert len(discoveries) == 1

    discovery = discoveries[0]

    assert discovery["parent_node_id"] == root_id

    assert discovery["status"] == "available"

    assert discovery["metadata"]["evidence_id"] == "card1"

    assert discovery["metadata"]["supporting_quote"]

    assert discovery["metadata"]["source"]["publisher"] == (
        "Test Fixture"
    )

    assert any(
        edge["relationship"] == "has_discovery"

        for edge in graph["edges"]
    )


def test_unrelated_evidence_is_rejected(context):

    data = make_evidence().model_dump()

    data["question_id"] = "different_question"

    with pytest.raises(ValueError):

        build_discovery_nodes(
            investigation_id=INVESTIGATION_ID,

            root_node_id="root",

            root_question_id="q1",

            evidence=data,
        )


def test_missing_source_is_rejected(context):

    data = make_evidence().model_dump()

    data["sources"] = []

    with pytest.raises(
        ValueError,

        match="matching source",
    ):

        build_discovery_nodes(
            investigation_id=INVESTIGATION_ID,

            root_node_id="root",

            root_question_id="q1",

            evidence=data,
        )


def test_unselected_followup_is_not_interest(context):

    root_id = register_root(context)

    record_research(context)

    suggest_followup(context, root_id)

    profile = get_profile(context)

    assert profile["summary"]["selected_followups"] == 0

    assert len(profile["unselected_suggestions"]) == 1

    assert len(profile["selected_questions"]) == 1


def test_followup_selection_preserves_ai_authorship(context):

    root_id = register_root(context)

    record_research(context)

    followup_id = suggest_followup(
        context,
        root_id,
    )

    arguments = {
        "investigation_id": INVESTIGATION_ID,
        "student_id": ALEX,
        "node_id": followup_id,
    }

    assert context["curiosity"].select_followup(
        **arguments
    ) is True

    assert context["curiosity"].select_followup(
        **arguments
    ) is False

    profile = get_profile(context)

    assert profile["summary"]["selected_followups"] == 1

    assert profile["summary"]["student_authored_questions"] == 0

    followup = profile["pending_followups"][0]

    assert followup["origin"] == "ai_suggested"

    assert followup["status"] == "selected"


def test_topic_normalization_does_not_inflate_counts(context):

    register_root(context)

    topics = get_profile(
        context
    )["candidate_interest_topics"]

    counts = {
        topic["topic"]: topic["selected_question_count"]

        for topic in topics
    }

    assert counts == {
        "marine animals": 1,

        "plastic pollution": 1,
    }


def test_profile_preserves_historical_investigation(context):

    profile = get_profile(context)

    assert profile["summary"]["total_investigations"] == 1

    assert profile["summary"]["investigations_with_graphs"] == 0

    assert profile["summary"]["selected_root_questions"] == 0


def test_graph_survives_database_reopening(context):

    register_root(context)

    record_research(context)

    original = get_graph(context)

    reopened = CuriosityStore(context["path"])

    persisted = reopened.get_graph(
        investigation_id=INVESTIGATION_ID,

        student_id=ALEX,
    )

    assert original == persisted
