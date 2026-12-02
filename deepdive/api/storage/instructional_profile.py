
import json

from api.schemas.probe import ProbePlan

from api.schemas.sensemaking import ActivitySpec

from api.storage.database import (
    database_connection,
    initialize_database,
    get_database_path,
)


PROFILE_VERSION = "instructional_response_v1"


def empty_strategy_summary():

    return {
        "applications": 0,

        "answer_key_matches": 0,

        "unexpected_responses": 0,

        "uncertain_responses": 0,

        "hints_used": 0,

        "linked_transfer_responses": 0,

        "linked_transfer_matches": 0,
    }


def build_instructional_event(
    row,
    activity,
    probe,
):

    if activity.id != row["activity_id"]:

        raise ValueError(
            "Stored activity identity mismatch"
        )

    if (
        activity.investigation_id
        != row["investigation_id"]
    ):

        raise ValueError(
            "Stored investigation identity mismatch"
        )

    if (
        activity.skill != row["skill"]

        or activity.skill != probe.target_skill
    ):

        raise ValueError(
            "Stored instructional skill mismatch"
        )

    if activity.support_mode != probe.support_mode:

        raise ValueError(
            "Stored instructional support mismatch"
        )

    if activity.design is None:

        raise ValueError(
            "Stored probe lacks activity design"
        )

    if (
        activity.design.operation
        != probe.instructional_contract.operation
    ):

        raise ValueError(
            "Stored instructional operation mismatch"
        )

    teaching_provided = bool(
        activity.learning_support

        and activity.learning_support.strip()
    )

    if probe.stage == "scaffolded_application":

        if not teaching_provided:

            raise ValueError(
                "Stored scaffold lacks teaching support"
            )

        if row["practice_context"] != "practice":

            raise ValueError(
                "Stored scaffold is not classified as practice"
            )

    if probe.stage == "transfer_check":

        if (
            activity.type != "independent_exit"

            or activity.design.material.origin
            != "instructional_example"

            or activity.hint is not None

            or teaching_provided

            or row["hint_used"]

            or not row["first_attempt"]

            or row["practice_context"] != "independent"
        ):

            raise ValueError(
                "Stored transfer conditions are inconsistent"
            )

    elif row["practice_context"] != "practice":

        raise ValueError(
            "Non-transfer probe must be practice"
        )

    if row["selected_option_id"] not in {
        option.id

        for option in activity.options
    }:

        raise ValueError(
            "Stored response references an unknown option"
        )

    return {
        "event_id": row["event_id"],

        "investigation_id": row["investigation_id"],

        "activity_id": row["activity_id"],

        "investigation_status": (
            row["investigation_status"]
        ),

        "skill": activity.skill,

        "stage": probe.stage,

        "target_concept": (
            activity.design.target_concept
        ),

        "operation": (
            activity.design.operation
        ),

        "selection_reason": (
            probe.selection_reason
        ),

        "previous_activity_id": (
            probe.previous_activity_id
        ),

        "support_mode": activity.support_mode,

        "support_strategy": probe.support_strategy,

        "teaching_provided": teaching_provided,

        "learning_support": (
            activity.learning_support
        ),

        "material_origin": (
            activity.design.material.origin
        ),

        "material_text": (
            activity.design.material.text
        ),

        "result": row["result"],

        "practice_context": (
            row["practice_context"]
        ),

        "hint_used": bool(
            row["hint_used"]
        ),

        "first_attempt": bool(
            row["first_attempt"]
        ),

        "created_at": row["created_at"],
    }


class InstructionalProfileStore:

    def __init__(self, db_path=None):

        self.db_path = (
            db_path

            if db_path is not None

            else get_database_path()
        )

        initialize_database(
            self.db_path
        )

    def get_profile(
        self,
        *,
        student_id,
    ):

        with database_connection(
            self.db_path
        ) as db:

            db.execute("BEGIN")

            student = db.execute(
                """
                SELECT student_id, display_name

                FROM students

                WHERE student_id = ?
                """,

                (student_id,),
            ).fetchone()

            if student is None:

                raise ValueError(
                    "Unknown student"
                )

            investigations = db.execute(
                """
                SELECT
                    investigation_id,
                    state_json

                FROM investigations

                WHERE student_id = ?
                """,

                (student_id,),
            ).fetchall()

            rows = db.execute(
                """
                SELECT
                    o.event_id,
                    o.investigation_id,
                    o.activity_id,
                    o.skill,
                    o.selected_option_id,
                    o.result,
                    o.practice_context,
                    o.hint_used,
                    o.first_attempt,
                    o.created_at,
                    a.activity_json,
                    i.status AS investigation_status

                FROM observations o

                JOIN activities a

                    ON a.investigation_id =
                        o.investigation_id

                    AND a.activity_id =
                        o.activity_id

                JOIN investigations i

                    ON i.investigation_id =
                        o.investigation_id

                WHERE i.student_id = ?

                ORDER BY
                    o.created_at,
                    o.rowid
                """,

                (student_id,),
            ).fetchall()

        probe_metadata = {}

        probe_investigations = set()

        for investigation in investigations:

            if not investigation["state_json"]:

                continue

            state = json.loads(
                investigation["state_json"]
            )

            if state.get("probe_policy") != "probe_v1":

                continue

            investigation_id = (
                investigation["investigation_id"]
            )

            probe_investigations.add(
                investigation_id
            )

            for entry in state.get(
                "activity_planning",
                [],
            ):

                key = (
                    investigation_id,

                    entry["activity_id"],
                )

                if key in probe_metadata:

                    raise ValueError(
                        "Duplicate stored probe metadata"
                    )

                probe_metadata[key] = (
                    ProbePlan.model_validate(
                        entry["probe_plan"]
                    )
                )

        events = []

        legacy_count = 0

        missing_metadata_count = 0

        for row in rows:

            key = (
                row["investigation_id"],

                row["activity_id"],
            )

            probe = probe_metadata.get(key)

            if probe is None:

                if (
                    row["investigation_id"]
                    in probe_investigations
                ):

                    missing_metadata_count += 1

                else:

                    legacy_count += 1

                continue

            activity = (
                ActivitySpec.model_validate_json(
                    row["activity_json"]
                )
            )

            events.append(
                build_instructional_event(
                    row,

                    activity,

                    probe,
                )
            )

        return self._summarize(
            student=student,

            events=events,

            legacy_count=legacy_count,

            missing_metadata_count=(
                missing_metadata_count
            ),
        )

    def _summarize(
        self,
        *,
        student,
        events,
        legacy_count,
        missing_metadata_count,
    ):

        strategies = {}

        events_by_activity = {}

        linked_transfers = []

        for event in events:

            key = (
                event["investigation_id"],

                event["activity_id"],
            )

            events_by_activity[key] = event

            if (
                event["stage"]
                != "scaffolded_application"
            ):

                continue

            strategy = event["support_strategy"]

            summary = strategies.setdefault(
                strategy,

                empty_strategy_summary(),
            )

            summary["applications"] += 1

            if event["result"] == "correct":

                summary["answer_key_matches"] += 1

            elif event["result"] == "incorrect":

                summary["unexpected_responses"] += 1

            else:

                summary["uncertain_responses"] += 1

            if event["hint_used"]:

                summary["hints_used"] += 1

        for event in events:

            if event["stage"] != "transfer_check":

                continue

            previous_key = (
                event["investigation_id"],

                event["previous_activity_id"],
            )

            previous = events_by_activity.get(
                previous_key
            )

            if previous is None:

                continue

            if (
                previous["skill"] != event["skill"]

                or previous["target_concept"].strip().casefold()
                != event["target_concept"].strip().casefold()
            ):

                raise ValueError(
                    "Stored transfer concept mismatch"
                )

            if (
                previous["stage"]
                != "scaffolded_application"
            ):

                continue

            strategy = previous["support_strategy"]

            summary = strategies[strategy]

            summary["linked_transfer_responses"] += 1

            if event["result"] == "correct":

                summary["linked_transfer_matches"] += 1

            linked_transfers.append({
                "investigation_id": (
                    event["investigation_id"]
                ),

                "skill": event["skill"],

                "target_concept": (
                    event["target_concept"]
                ),

                "support_strategy": strategy,

                "scaffold_activity_id": (
                    previous["activity_id"]
                ),

                "scaffold_result": (
                    previous["result"]
                ),

                "transfer_activity_id": (
                    event["activity_id"]
                ),

                "transfer_result": event["result"],
            })

        stage_counts = {
            "initial_probe": 0,

            "scaffolded_application": 0,

            "transfer_check": 0,
        }

        for event in events:

            stage_counts[event["stage"]] += 1

        return {
            "profile_version": PROFILE_VERSION,

            "student_id": student["student_id"],

            "display_name": student["display_name"],

            "summary": {
                "instructional_events": len(events),

                "legacy_observations": legacy_count,

                "observations_missing_probe_metadata": (
                    missing_metadata_count
                ),

                "initial_probes": (
                    stage_counts["initial_probe"]
                ),

                "scaffolded_applications": (
                    stage_counts["scaffolded_application"]
                ),

                "transfer_checks": (
                    stage_counts["transfer_check"]
                ),

                "linked_scaffold_transfer_sequences": (
                    len(linked_transfers)
                ),
            },

            "strategy_history": strategies,

            "instructional_events": events,

            "linked_transfers": linked_transfers,

            "limitations": [
                "Responses describe observed answer "
                "selections under recorded support conditions.",

                "A response following a teaching strategy "
                "does not establish that the strategy "
                "caused the response.",

                "Transfer checks do not establish mastery.",

                "Unexpected responses do not establish "
                "a learning difficulty.",

                "Historical observations without probe "
                "metadata are not assigned invented "
                "instructional strategies.",

                "Incomplete instructional metadata is "
                "reported separately.",
            ],
        }
