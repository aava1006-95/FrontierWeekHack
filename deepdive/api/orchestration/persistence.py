
import json

from api.storage.teacher_guidance import complete_reviewed_investigation

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    update_state,
)

from api.storage.learning_store import (
    LearningStore,
)

from api.storage.curiosity_store import (
    CuriosityStore,
)

from api.storage.database import (
    database_connection,
)

from api.storage.classroom_store import (
    ClassroomStore,
)

from api.storage.learning_memory import (
    summarize_learning_profile,
)

from api.storage.instructional_profile import (
    InstructionalProfileStore,
)

from api.storage.instructional_memory import (
    summarize_instructional_profile,
)

from api.tools.assessment import (
    evaluate_activity,
)


def build_persistence_snapshot(
    state: InvestigationState,
) -> dict:
    """
    Preserve structured orchestration state while
    retaining compatibility with existing profiles.
    """

    snapshot = state.model_dump(
        mode="json"
    )

    snapshot["observations"] = [
        event.assessment.observation.model_dump(
            mode="json"
        )

        for event in state.learning_events
    ]

    snapshot["activity_planning"] = [
        {
            "activity_id": event.activity.id,

            "target_skill": (
                event.probe_plan.target_skill
            ),

            "support_mode": (
                event.probe_plan.support_mode
            ),

            "selection_reason": (
                event.probe_plan.selection_reason
            ),

            "probe_plan": (
                event.probe_plan.model_dump(
                    mode="json"
                )
            ),
        }

        for event in state.learning_events
    ]

    snapshot["probe_policy"] = "probe_v1"

    snapshot["question_shared"] = False

    snapshot["teacher_question_visibility"] = (
        "classroom"
    )

    snapshot["next_action"] = (
        "finish"

        if state.stage in {
            "awaiting_reflection",
            "awaiting_continuation",
            "mentoring",
            "awaiting_teacher_review",
            "completed",
        }

        else None
    )

    # Accepted guidance has not been activated
    # as a persistent versioned instruction.

    snapshot["teacher_guidance"] = None

    return snapshot


class InvestigationPersistence:

    def __init__(
        self,
        db_path=None,
    ):

        self.learning = LearningStore(
            db_path
        )

        self.db_path = (
            self.learning.db_path
        )

        self.curiosity = CuriosityStore(
            self.db_path
        )

        self.classrooms = ClassroomStore(
            self.db_path
        )

        self.instructional_profiles = (
            InstructionalProfileStore(
                self.db_path
            )
        )

    def require_classroom_membership(
        self,
        state: InvestigationState,
    ):

        if (
            state.classroom_id is None
            or state.teacher_id is None
        ):

            raise ValueError(
                "Persistence requires classroom "
                "and teacher identity"
            )

        students = self.classrooms.list_students(
            classroom_id=state.classroom_id,

            teacher_id=state.teacher_id,
        )

        if state.student_id not in {
            student["student_id"]

            for student in students
        }:

            raise PermissionError(
                "Student is not enrolled in this classroom"
            )

    def get_existing_investigation(
        self,
        state: InvestigationState,
    ):

        with database_connection(
            self.db_path
        ) as db:

            row = db.execute(
                """
                SELECT
                    i.*,
                    c.classroom_id
                FROM investigations i
                LEFT JOIN investigation_classrooms c
                    ON i.investigation_id
                    = c.investigation_id
                WHERE i.investigation_id = ?
                """,

                (state.investigation_id,),
            ).fetchone()

        if row is None:

            return None

        existing = dict(row)

        if (
            existing["student_id"]
            != state.student_id

            or existing["classroom_id"]
            != state.classroom_id
        ):

            raise PermissionError(
                "Investigation ownership mismatch"
            )

        return existing

    def ensure_investigation(
        self,
        state: InvestigationState,
    ):

        self.require_classroom_membership(
            state
        )

        if (
            state.question is None
            or state.prediction is None
        ):

            raise ValueError(
                "Persistence requires question "
                "and prediction"
            )

        existing = (
            self.get_existing_investigation(
                state
            )
        )

        if existing is not None:

            if (
                existing["question"]
                != state.question.question

                or existing["prediction"]
                != state.prediction

                or existing["passage"]
                != state.passage
            ):

                raise ValueError(
                    "Persisted investigation content mismatch"
                )

            graph = self.curiosity.get_graph(
                investigation_id=(
                    state.investigation_id
                ),

                student_id=state.student_id,
            )

            root_id = graph["root_node_id"]

            if root_id is not None:

                return root_id

            if existing["status"] != "started":

                raise ValueError(
                    "Closed investigation has no root question"
                )

        else:

            self.learning.start_investigation(
                investigation_id=(
                    state.investigation_id
                ),

                student_id=state.student_id,

                question=state.question.question,

                prediction=state.prediction,

                passage=state.passage,

                classroom_id=state.classroom_id,
            )

        return self.curiosity.register_root_question(
            investigation_id=(
                state.investigation_id
            ),

            student_id=state.student_id,

            question=state.question,
        )

    def validate_learning_events(
        self,
        state: InvestigationState,
    ):

        for event in state.learning_events:

            observation = (
                event.assessment.observation
            )

            if not observation.first_attempt:

                raise ValueError(
                    "Persistence requires first-attempt "
                    "activity responses"
                )

            expected = evaluate_activity(
                event.activity,

                event.submission,

                hint_used=observation.hint_used,

                first_attempt=True,
            )

            if expected != event.assessment:

                raise ValueError(
                    "Stored assessment does not match "
                    "deterministic evaluation"
                )

    def record_learning_events(
        self,
        state: InvestigationState,
    ):

        new_events = 0

        for event in state.learning_events:

            observation = (
                event.assessment.observation
            )

            created = self.learning.record_activity(
                event_id=(
                    f"{state.investigation_id}:"
                    f"{event.activity.id}:response_1"
                ),

                activity=event.activity,

                submission=event.submission,

                hint_used=observation.hint_used,

                first_attempt=observation.first_attempt,
            )

            if created:

                new_events += 1

        return new_events

    def validate_forward_progress(
        self,
        state: InvestigationState,
        existing,
    ):
        """
        Reject obvious stale snapshots.

        This is a sequential MVP safeguard,
        not a concurrent compare-and-swap lock.
        """

        if existing is None:

            return

        previous = json.loads(
            existing["state_json"] or "{}"
        )

        if not previous:

            return

        if (
            previous.get("state_version")
            != state.state_version
        ):

            raise ValueError(
                "Existing investigation uses "
                "an incompatible state format"
            )

        current_events = [
            event.model_dump(mode="json")

            for event in state.learning_events
        ]

        previous_events = previous.get(
            "learning_events",
            [],
        )

        if (
            current_events[:len(previous_events)]
            != previous_events
        ):

            raise ValueError(
                "Investigation learning history "
                "cannot be rewritten"
            )

        previous_trace = previous.get(
            "execution_trace",
            [],
        )

        if (
            state.execution_trace[
                :len(previous_trace)
            ]
            != previous_trace
        ):

            raise ValueError(
                "Stale investigation execution state"
            )

        previous_evidence = previous.get(
            "evidence"
        )

        if previous_evidence is not None:

            if (
                state.evidence is None

                or state.evidence.model_dump(
                    mode="json"
                ) != previous_evidence
            ):

                raise ValueError(
                    "Persisted research evidence "
                    "cannot be rewritten"
                )

        previous_reflection = previous.get(
            "prediction_reflection"
        )

        if previous_reflection is not None:

            if (
                state.prediction_reflection is None

                or state.prediction_reflection.model_dump(
                    mode="json"
                ) != previous_reflection
            ):

                raise ValueError(
                    "Persisted reflection "
                    "cannot be rewritten"
                )

        previous_continuation = (
            previous.get("continuation")
        )

        if (
            previous_continuation is not None

            and previous_continuation.get(
                "student_decision"
            ) is not None

            and state.continuation
            != previous_continuation
        ):

            raise ValueError(
                "Persisted continuation decision "
                "cannot be rewritten"
            )

        previous_brief = previous.get(
            "mentor_brief"
        )

        if previous_brief is not None:

            if (
                state.mentor_brief is None

                or state.mentor_brief.model_dump(
                    mode="json"
                ) != previous_brief
            ):

                raise ValueError(
                    "Persisted Mentor brief "
                    "cannot be rewritten"
                )


    def synchronize_continuation(
        self,
        state: InvestigationState,
        *,
        root_node_id: str,
    ) -> dict:
        """
        Materialize continuation suggestions and
        student selection into the Discovery Graph.
        """

        if state.continuation is None:

            return {
                "suggestion_node_ids": {},
                "selected_node_id": None,
            }

        continuation = state.continuation

        suggestions = continuation.get(
            "suggestions",
            [],
        )

        selected = continuation.get(
            "selected_followup"
        )

        decision = continuation.get(
            "student_decision"
        )

        if len(suggestions) > 3:

            raise ValueError(
                "Too many continuation suggestions"
            )

        suggestion_ids = [
            suggestion["id"]

            for suggestion in suggestions
        ]

        if len(set(suggestion_ids)) != len(
            suggestion_ids
        ):

            raise ValueError(
                "Duplicate continuation suggestion IDs"
            )

        if "finish" in suggestion_ids:

            raise ValueError(
                "Reserved continuation suggestion ID"
            )

        if decision == "continue_later":

            if (
                selected is None
                or selected not in suggestions
            ):

                raise ValueError(
                    "Selected continuation is unavailable"
                )

        elif decision in {
            None,
            "finish_for_now",
        }:

            if selected is not None:

                raise ValueError(
                    "Unexpected selected continuation"
                )

        else:

            raise ValueError(
                "Invalid continuation decision"
            )

        # Validate all suggestions before writing.

        normalized_questions = set()

        for suggestion in suggestions:

            if suggestion["origin"] != "ai_suggested":

                raise ValueError(
                    "Invalid continuation origin"
                )

            content = " ".join(
                suggestion["question"].split()
            )

            if (
                not content.endswith("?")

                or len(content) > 1000
            ):

                raise ValueError(
                    "Invalid continuation question"
                )

            normalized = content.casefold()

            if normalized in normalized_questions:

                raise ValueError(
                    "Duplicate continuation questions"
                )

            normalized_questions.add(
                normalized
            )

        node_ids = {}

        for suggestion in suggestions:

            node_id = self.curiosity.suggest_followup(
                investigation_id=(
                    state.investigation_id
                ),

                student_id=state.student_id,

                parent_node_id=root_node_id,

                question=suggestion["question"],
            )

            node_ids[suggestion["id"]] = (
                node_id
            )

        selected_node_id = None

        if decision == "continue_later":

            selected_node_id = node_ids[
                selected["id"]
            ]

            self.curiosity.select_followup(
                investigation_id=(
                    state.investigation_id
                ),

                student_id=state.student_id,

                node_id=selected_node_id,
            )

        return {
            "suggestion_node_ids": node_ids,

            "selected_node_id": selected_node_id,
        }

    
    def synchronize(
        self,
        state: InvestigationState,
    ) -> dict:
        """
        Synchronize a validated investigation state
        with existing learning and curiosity storage.

        Operations support sequential replay.
        """

        state = InvestigationState.model_validate(
            state.model_dump(mode="json")
        )

        self.require_classroom_membership(
            state
        )

        self.validate_learning_events(
            state
        )

        existing = (
            self.get_existing_investigation(
                state
            )
        )

        snapshot = build_persistence_snapshot(
            state
        )

        if existing is not None:

            if existing["status"] != "started":

                if (
                    state.is_terminal

                    and existing["status"]
                    == state.terminal_status

                    and json.loads(
                        existing["state_json"]
                    ) == snapshot
                ):

                    return {
                        "investigation_id": (
                            state.investigation_id
                        ),

                        "new_learning_events": 0,

                        "status": existing["status"],

                        "replayed": True,
                    }

                raise ValueError(
                    "Investigation is already closed"
                )

        self.validate_forward_progress(
            state,

            existing,
        )

        root_id = self.ensure_investigation(
            state
        )

        new_events = (
            self.record_learning_events(
                state
            )
        )

        # Save evidence and probe metadata before
        # rebuilding the curiosity graph or profiles.

        self.learning.save_checkpoint(
            investigation_id=(
                state.investigation_id
            ),

            state=snapshot,
        )

        if state.evidence is not None:

            self.curiosity.record_research_outcome(
                investigation_id=(
                    state.investigation_id
                ),

                student_id=state.student_id,

                evidence=state.evidence,
            )
            
        continuation_nodes = (
            self.synchronize_continuation(
                state,

                root_node_id=root_id,
            )
        )


        if state.is_terminal and state.teacher_review_decision is not None:

            complete_reviewed_investigation(state, snapshot, self.db_path)

        elif state.is_terminal:

            self.learning.complete_investigation(
                investigation_id=(
                    state.investigation_id
                ),

                state=snapshot,

                status=state.terminal_status,
            )

        return {
            "investigation_id": (
                state.investigation_id
            ),

            "root_node_id": root_id,

            "continuation_nodes": continuation_nodes,

            "new_learning_events": new_events,

            "status": (
                state.terminal_status
                or "started"
            ),

            "replayed": False,
        }

    def refresh_learning_memory(
        self,
        state: InvestigationState,
    ) -> InvestigationState:
        """
        Load updated memory after learning events
        have been persisted.
        """

        if state.is_terminal:

            raise ValueError(
                "Cannot refresh terminal investigation"
            )

        self.synchronize(
            state
        )

        learning_profile = (
            self.learning.get_learning_profile(
                state.student_id
            )
        )

        instructional_profile = (
            self.instructional_profiles.get_profile(
                student_id=state.student_id,
            )
        )

        updated_state = update_state(
            state,

            learning_memory_after=(
                summarize_learning_profile(
                    learning_profile
                )
            ),

            instructional_memory_after=(
                summarize_instructional_profile(
                    instructional_profile
                )
            ),
        )

        self.synchronize(
            updated_state
        )

        return updated_state
