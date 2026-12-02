
import asyncio
import json

from unittest.mock import Mock

import pytest

from api.orchestration.persistence import (
    InvestigationPersistence,
    build_persistence_snapshot,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    update_state,
)

from api.orchestration.executors.curiosity import (
    execute_curiosity,
)

from api.orchestration.executors.research import (
    execute_research,
)

from api.orchestration.executors.sensemaking import (
    execute_sensemaking,
)

from api.orchestration.student_interactions import (
    select_question,
    select_prediction,
)

from api.orchestration.activity_interactions import (
    submit_activity_response,
    request_activity_hint,
)

from api.orchestration.reflection_interactions import (
    submit_reflection,
)

from api.storage.database import (
    database_connection,
)

from test_investigation_preparation import (
    db_path,
    prepare,
    STUDENT_ID,
    OTHER_STUDENT_ID,
)

from test_curiosity_executor import (
    make_questions,
)

from test_research_executor import (
    make_research_evidence,
)

from test_sensemaking_executor import (
    make_initial_activity,
)

from test_adaptive_graph import (
    make_scaffold_activity,
    make_transfer_activity,
)


def make_persistent_research_state(
    db_path,
):

    prepared = prepare(
        db_path
    )

    questions = asyncio.run(
        execute_curiosity(
            prepared,

            question_generator=Mock(
                return_value=make_questions()
            ),
        )
    )

    selected = select_question(
        questions,

        question_id="question_1",
    )

    return select_prediction(
        selected,

        prediction_id="prediction_1",
    )


def complete_research(
    state,
    evidence=None,
):

    if evidence is None:

        evidence = make_research_evidence()

    return asyncio.run(
        execute_research(
            state,

            researcher=Mock(
                return_value=evidence
            ),
        )
    )


def answer_activity(
    state,
    activity,
    *,
    option_id,
    use_hint=False,
):

    pending = asyncio.run(
        execute_sensemaking(
            state,

            activity_generator=Mock(
                return_value=activity
            ),
        )
    )

    if use_hint:

        pending = request_activity_hint(
            pending,

            activity_id=activity.id,
        )

    return submit_activity_response(
        pending,

        activity_id=activity.id,

        selected_option_id=option_id,
    )


def make_first_answer(
    db_path,
    *,
    option_id="a",
    use_hint=False,
):

    state = complete_research(
        make_persistent_research_state(
            db_path
        )
    )

    return answer_activity(
        state,

        make_initial_activity(state),

        option_id=option_id,

        use_hint=use_hint,
    )


def make_completed_learning(
    db_path,
):

    state = make_first_answer(
        db_path,

        option_id="b",
    )

    state = answer_activity(
        state,

        make_scaffold_activity(state),

        option_id="a",
    )

    return answer_activity(
        state,

        make_transfer_activity(state),

        option_id="b",
    )


def count_rows(
    db_path,
    table,
):

    allowed_tables = {
        "investigations",
        "activities",
        "observations",
        "curiosity_nodes",
        "teacher_guidance",
    }

    if table not in allowed_tables:

        raise ValueError(
            "Unexpected test table"
        )

    with database_connection(
        db_path
    ) as db:

        return db.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]


def test_persistence_registers_investigation(
    db_path,
):

    state = make_persistent_research_state(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    result = persistence.synchronize(
        state
    )

    assert result["status"] == "started"

    assert result["new_learning_events"] == 0

    assert count_rows(
        db_path,
        "investigations",
    ) == 1


def test_persistence_registers_root_question(
    db_path,
):

    state = make_persistent_research_state(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    result = persistence.synchronize(
        state
    )

    graph = persistence.curiosity.get_graph(
        investigation_id=state.investigation_id,

        student_id=state.student_id,
    )

    assert graph["root_node_id"] == (
        result["root_node_id"]
    )

    roots = [
        node

        for node in graph["nodes"]

        if node["node_id"]
        == graph["root_node_id"]
    ]

    assert len(roots) == 1

    assert roots[0]["content"] == (
        state.question.question
    )


def test_persistence_preserves_classroom(
    db_path,
):

    state = make_persistent_research_state(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    existing = (
        persistence.get_existing_investigation(
            state
        )
    )

    assert existing["classroom_id"] == (
        state.classroom_id
    )

    assert existing["student_id"] == STUDENT_ID


def test_research_evidence_is_persisted(
    db_path,
):

    state = complete_research(
        make_persistent_research_state(
            db_path
        )
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    existing = (
        persistence.get_existing_investigation(
            state
        )
    )

    snapshot = json.loads(
        existing["state_json"]
    )

    assert snapshot["evidence"] == (
        state.evidence.model_dump(
            mode="json"
        )
    )


def test_research_discoveries_appear_in_graph(
    db_path,
):

    state = complete_research(
        make_persistent_research_state(
            db_path
        )
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    graph = persistence.curiosity.get_graph(
        investigation_id=state.investigation_id,

        student_id=state.student_id,
    )

    assert graph["discovery_count"] == (
        len(state.evidence.cards)
    )


def test_partial_research_gaps_are_persisted(
    db_path,
):

    state = complete_research(
        make_persistent_research_state(
            db_path
        ),

        evidence=make_research_evidence(
            status="insufficient",

            gaps=[
                "More information is needed."
            ],
        ),
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    graph = persistence.curiosity.get_graph(
        investigation_id=state.investigation_id,

        student_id=state.student_id,
    )

    gaps = [
        node

        for node in graph["nodes"]

        if node["node_type"] == "research_gap"
    ]

    assert len(gaps) == 1

    assert gaps[0]["status"] == "unresolved"


def test_activity_response_is_persisted(
    db_path,
):

    state = make_first_answer(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    result = persistence.synchronize(
        state
    )

    assert result["new_learning_events"] == 1

    assert count_rows(
        db_path,
        "activities",
    ) == 1

    assert count_rows(
        db_path,
        "observations",
    ) == 1


def test_repeated_sync_does_not_duplicate_events(
    db_path,
):

    state = make_first_answer(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    first = persistence.synchronize(
        state
    )

    second = persistence.synchronize(
        state
    )

    assert first["new_learning_events"] == 1

    assert second["new_learning_events"] == 0

    assert count_rows(
        db_path,
        "observations",
    ) == 1


def test_repeated_sync_preserves_root(
    db_path,
):

    state = complete_research(
        make_persistent_research_state(
            db_path
        )
    )

    persistence = InvestigationPersistence(
        db_path
    )

    first = persistence.synchronize(
        state
    )

    second = persistence.synchronize(
        state
    )

    assert first["root_node_id"] == (
        second["root_node_id"]
    )

    assert count_rows(
        db_path,
        "curiosity_nodes",
    ) == 1


def test_incremental_activity_persistence(
    db_path,
):

    persistence = InvestigationPersistence(
        db_path
    )

    state = make_first_answer(
        db_path,

        option_id="b",
    )

    first = persistence.synchronize(
        state
    )

    assert first["new_learning_events"] == 1

    state = answer_activity(
        state,

        make_scaffold_activity(state),

        option_id="a",
    )

    second = persistence.synchronize(
        state
    )

    assert second["new_learning_events"] == 1

    state = answer_activity(
        state,

        make_transfer_activity(state),

        option_id="b",
    )

    third = persistence.synchronize(
        state
    )

    assert third["new_learning_events"] == 1

    assert count_rows(
        db_path,
        "observations",
    ) == 3


def test_hint_usage_is_persisted(
    db_path,
):

    state = make_first_answer(
        db_path,

        use_hint=True,
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    with database_connection(
        db_path
    ) as db:

        observation = db.execute(
            """
            SELECT
                hint_used,
                practice_context,
                first_attempt
            FROM observations
            """
        ).fetchone()

    assert observation["hint_used"] == 1

    assert observation["practice_context"] == (
        "practice"
    )

    assert observation["first_attempt"] == 1


def test_independent_transfer_is_persisted(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    with database_connection(
        db_path
    ) as db:

        independent = db.execute(
            """
            SELECT *
            FROM observations
            WHERE practice_context = 'independent'
            """
        ).fetchall()

    assert len(independent) == 1

    assert independent[0]["activity_id"] == (
        "activity_transfer"
    )

    assert independent[0]["hint_used"] == 0

    assert independent[0]["result"] == "correct"


def test_snapshot_preserves_probe_metadata(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    snapshot = build_persistence_snapshot(
        state
    )

    assert snapshot["probe_policy"] == "probe_v1"

    assert len(snapshot["observations"]) == 3

    assert len(snapshot["activity_planning"]) == 3

    assert [
        entry["probe_plan"]["stage"]

        for entry in snapshot[
            "activity_planning"
        ]
    ] == [
        "initial_probe",
        "scaffolded_application",
        "transfer_check",
    ]


def test_updated_learning_memory(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    updated = (
        persistence.refresh_learning_memory(
            state
        )
    )

    vocabulary = (
        updated.learning_memory_after
        ["dimensions"]["vocabulary"]
    )

    assert vocabulary["practice_responses"] == 2

    assert vocabulary["practice_answer_key_matches"] == 1

    assert vocabulary["independent_responses"] == 1

    assert vocabulary["independent_answer_key_matches"] == 1


def test_updated_instructional_memory(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    updated = (
        persistence.refresh_learning_memory(
            state
        )
    )

    memory = updated.instructional_memory_after

    assert memory["has_instructional_history"]

    summary = memory["summary"]

    assert summary["instructional_events"] == 3

    assert summary["initial_probes"] == 1

    assert summary["scaffolded_applications"] == 1

    assert summary["transfer_checks"] == 1

    assert (
        summary["linked_scaffold_transfer_sequences"]
        == 1
    )

    assert (
        summary["observations_missing_probe_metadata"]
        == 0
    )


def test_memory_refresh_preserves_prior_history(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    updated = (
        persistence.refresh_learning_memory(
            state
        )
    )

    assert updated.learning_memory_before == (
        state.learning_memory_before
    )

    assert updated.instructional_memory_before == (
        state.instructional_memory_before
    )


def test_persisted_events_influence_next_plan(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    next_state = prepare(
        db_path
    )

    assert next_state.learning_plan.target_skill == (
        "sentence_comprehension"
    )


def test_persisted_history_remains_student_specific(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    other_student = prepare(
        db_path,

        student_id=OTHER_STUDENT_ID,
    )

    assert (
        other_student.learning_memory_before
        ["dimensions"]["vocabulary"]
        ["practice_responses"]
        == 0
    )

    assert not (
        other_student.instructional_memory_before[
            "has_instructional_history"
        ]
    )


def test_reflection_is_persisted_without_observation(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    reflected = submit_reflection(
        state,

        reflection_choice="thinking_changed",
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(
        reflected
    )

    existing = (
        persistence.get_existing_investigation(
            reflected
        )
    )

    snapshot = json.loads(
        existing["state_json"]
    )

    reflection = snapshot["prediction_reflection"]

    assert reflection["reflection_choice"] == (
        "thinking_changed"
    )

    assert not reflection["scored"]

    assert count_rows(
        db_path,
        "observations",
    ) == 3


def test_blocked_research_closes_investigation(
    db_path,
):

    state = complete_research(
        make_persistent_research_state(
            db_path
        ),

        evidence=make_research_evidence(
            status="blocked",

            include_cards=False,
        ),
    )

    persistence = InvestigationPersistence(
        db_path
    )

    result = persistence.synchronize(
        state
    )

    assert result["status"] == "blocked"

    assert count_rows(
        db_path,
        "observations",
    ) == 0


def test_empty_research_closes_as_incomplete(
    db_path,
):

    state = complete_research(
        make_persistent_research_state(
            db_path
        ),

        evidence=make_research_evidence(
            status="insufficient",

            include_cards=False,
        ),
    )

    persistence = InvestigationPersistence(
        db_path
    )

    result = persistence.synchronize(
        state
    )

    assert result["status"] == "incomplete"

    assert count_rows(
        db_path,
        "observations",
    ) == 0


def test_terminal_snapshot_can_be_replayed(
    db_path,
):

    state = complete_research(
        make_persistent_research_state(
            db_path
        ),

        evidence=make_research_evidence(
            status="blocked",

            include_cards=False,
        ),
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    repeated = persistence.synchronize(
        state
    )

    assert repeated["replayed"]

    assert repeated["new_learning_events"] == 0


def test_stale_learning_state_is_rejected(
    db_path,
):

    persistence = InvestigationPersistence(
        db_path
    )

    first = make_first_answer(
        db_path,

        option_id="b",
    )

    persistence.synchronize(first)

    second = answer_activity(
        first,

        make_scaffold_activity(first),

        option_id="a",
    )

    persistence.synchronize(second)

    with pytest.raises(
        ValueError,

        match="learning history cannot be rewritten",
    ):

        persistence.synchronize(first)

    assert count_rows(
        db_path,
        "observations",
    ) == 2


def test_wrong_student_cannot_overwrite_investigation(
    db_path,
):

    state = make_first_answer(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.synchronize(state)

    payload = state.model_dump(
        mode="json"
    )

    payload["student_id"] = OTHER_STUDENT_ID

    wrong_student = (
        InvestigationState.model_validate(
            payload
        )
    )

    with pytest.raises(
        PermissionError,

        match="Investigation ownership mismatch",
    ):

        persistence.synchronize(
            wrong_student
        )


def test_inconsistent_assessment_is_rejected(
    db_path,
):

    state = make_first_answer(
        db_path
    )

    payload = state.model_dump(
        mode="json"
    )

    payload["learning_events"][0][
        "assessment"
    ]["observation"]["result"] = (
        "incorrect"
    )

    altered = InvestigationState.model_validate(
        payload
    )

    persistence = InvestigationPersistence(
        db_path
    )

    with pytest.raises(
        ValueError,

        match="deterministic evaluation",
    ):

        persistence.synchronize(
            altered
        )

    assert count_rows(
        db_path,
        "observations",
    ) == 0


def test_persistence_does_not_activate_guidance(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.refresh_learning_memory(
        state
    )

    assert count_rows(
        db_path,
        "teacher_guidance",
    ) == 0


def test_database_integrity_after_synchronization(
    db_path,
):

    state = make_completed_learning(
        db_path
    )

    persistence = InvestigationPersistence(
        db_path
    )

    persistence.refresh_learning_memory(
        state
    )

    with database_connection(
        db_path
    ) as db:

        integrity = db.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        violations = db.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    assert integrity == "ok"

    assert violations == []
