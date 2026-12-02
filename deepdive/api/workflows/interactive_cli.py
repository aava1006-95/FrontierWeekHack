
import argparse
import asyncio
import json

from api.orchestration.preparation import (
    prepare_investigation,
)

from api.orchestration.session import (
    PersistentInvestigationSession,
)

from api.orchestration.interaction_requests import (
    QuestionSelectionRequest,
    PredictionSelectionRequest,
    ActivityInteractionRequest,
    ActivityInteractionResponse,
    ReflectionInteractionRequest,
    ContinuationInteractionRequest,
    TeacherReviewRequest,
    TeacherReviewResponse,
)

from api.storage.classroom_store import (
    ClassroomStore,
    DEMO_CLASSROOM_ID,
)

from api.storage.learning_store import (
    DEMO_TEACHER_ID,
)

from api.storage.database import (
    database_connection,
)

from api.schemas.research import EvidencePack

from api.workflows.student_selection import (
    select_demo_student,
)

from api.workflows.investigation import (
    DEMO_PASSAGE,
    DEMO_OBJECTIVE,
    display_evidence,
)


def heading(text):

    print("\n" + "=" * 60)
    print(text)
    print("=" * 60)


def choose_option(
    options,
    *,
    allow_hint=False,
):

    for index, option in enumerate(
        options,
        start=1,
    ):

        print(
            f"\n{index}. {option['text']}"
        )

    if allow_hint:

        print("\nH. Show me a clue")

    print("\nQ. Save and exit")

    while True:

        choice = input(
            "\nYour choice: "
        ).strip().lower()

        if choice == "q":

            return None

        if choice == "h" and allow_hint:

            return "request_hint"

        if choice.isascii() and choice.isdigit():

            try:

                index = int(choice) - 1

            except ValueError:

                print("Please choose an available option.")
                continue

            if 0 <= index < len(options):

                return options[index]["id"]

        print("Please choose an available option.")


def load_snapshot(session):

    with database_connection(
        session.persistence.db_path
    ) as db:

        row = db.execute(
            """
            SELECT state_json
            FROM investigations
            WHERE investigation_id = ?
            """,

            (session.investigation_id,),
        ).fetchone()

    if row is None:

        return {}

    return json.loads(
        row["state_json"] or "{}"
    )


class InvestigationDisplay:

    def __init__(self):

        self.evidence_displayed = False

        self.displayed_feedback = set()

    def show_discoveries(
        self,
        session,
    ):

        if self.evidence_displayed:

            return

        snapshot = load_snapshot(
            session
        )

        evidence = snapshot.get(
            "evidence"
        )

        if evidence is None:

            return

        pack = EvidencePack.model_validate(
            evidence
        )

        display_evidence(pack)

        self.evidence_displayed = True

    def show_feedback(
        self,
        session,
    ):

        snapshot = load_snapshot(
            session
        )

        for event in snapshot.get(
            "learning_events",
            [],
        ):

            activity_id = event[
                "activity"
            ]["id"]

            if activity_id in self.displayed_feedback:

                continue

            feedback = event[
                "assessment"
            ].get("feedback")

            if feedback:

                print(
                    f"\n{feedback}"
                )

            self.displayed_feedback.add(
                activity_id
            )


def collect_teacher_review(request):

    heading(
        "DEEPDIVE - TEACHER REVIEW"
    )

    review = request.review

    print(
        "\nInvestigation summary:"
    )

    print(
        review["investigation_summary"]
    )

    for title, key in [
        (
            "Observed strengths",
            "strengths",
        ),

        (
            "Support opportunities",
            "support_opportunities",
        ),
    ]:

        print(f"\n{title}:")

        signals = review[key]

        if not signals:

            print("No signals reported.")

        for signal in signals:

            print(
                f"- {signal['summary']}"
            )

            print(
                f"  Confidence: "
                f"{signal['confidence']}"
            )

    recommendation = review[
        "recommendation"
    ]

    print("\nRecommended strategy:")

    print(
        recommendation["strategy"]
    )

    print("\nSuggested activity:")

    print(
        recommendation["suggested_activity"]
    )

    print("\nRationale:")

    print(
        recommendation["rationale"]
    )

    print("\nInterpretation limitations:")

    for limitation in review[
        "limitations"
    ]:

        print(f"- {limitation}")

    print("\nSuggested guidance:")

    print(
        review["suggested_guidance"]
    )

    print(
        "\nApproval is recorded but does not "
        "yet activate future teacher guidance."
    )

    decision = choose_option([
        {
            "id": "approved",

            "text": "Approve suggested guidance",
        },

        {
            "id": "edited",

            "text": "Edit and approve guidance",
        },

        {
            "id": "rejected",

            "text": "Do not approve",
        },
    ])

    if decision is None:

        return None

    if decision == "edited":

        guidance = input(
            "\nEnter your revised guidance: "
        ).strip()

        return TeacherReviewResponse(
            decision="edited",

            edited_guidance=guidance,
        )

    return TeacherReviewResponse(
        decision=decision,
    )


def collect_response(
    request,
    *,
    teacher_review=False,
):

    if request.error:

        print(
            f"\n{request.error}"
        )

    if isinstance(
        request,
        QuestionSelectionRequest,
    ):

        heading(
            "WHAT MAKES YOU CURIOUS?"
        )

        return choose_option(
            request.options
        )

    if isinstance(
        request,
        PredictionSelectionRequest,
    ):

        heading(
            "WHAT'S YOUR BEST GUESS?"
        )

        print(
            f"\n{request.question}"
        )

        print(
            "\nIt's okay if you're not sure yet."
        )

        return choose_option(
            request.options
        )

    if isinstance(
        request,
        ActivityInteractionRequest,
    ):

        heading(
            "LET'S EXPLORE THE READING"
        )

        activity = request.activity

        if activity["learning_support"]:

            print(
                "\n"
                + activity["learning_support"]
            )

        if activity["material"]:

            print(
                "\n"
                + activity["material"]
            )

        print(
            "\n"
            + activity["prompt"]
        )

        if activity["hint_used"]:

            print(
                "\nClue: "
                + str(activity["hint"])
            )

        selected = choose_option(
            activity["options"],

            allow_hint=(
                activity["hint_available"]
                and not activity["hint_used"]
            ),
        )

        if selected is None:

            return None

        if selected == "request_hint":

            return ActivityInteractionResponse(
                activity_id=(
                    activity["activity_id"]
                ),

                action="request_hint",
            )

        return ActivityInteractionResponse(
            activity_id=(
                activity["activity_id"]
            ),

            action="submit_response",

            selected_option_id=selected,
        )

    if isinstance(
        request,
        ReflectionInteractionRequest,
    ):

        heading(
            "THINK ABOUT YOUR FIRST IDEA"
        )

        reflection = request.reflection

        print(
            "\nYour first idea:"
        )

        print(
            reflection["original_prediction"]
        )

        print(
            "\n" + reflection["prompt"]
        )

        if reflection["more_to_discover"]:

            print(
                "\nThere's still more to discover!"
            )

        return choose_option(
            reflection["options"]
        )

    if isinstance(
        request,
        ContinuationInteractionRequest,
    ):

        heading(
            "WHAT WOULD YOU LIKE TO DISCOVER NEXT?"
        )

        print(
            "\nIt's okay to change your mind "
            "or have more questions."
        )

        return choose_option(
            request.continuation["options"]
        )

    if isinstance(
        request,
        TeacherReviewRequest,
    ):

        if not teacher_review:

            return None

        return collect_teacher_review(
            request
        )

    raise TypeError(
        f"Unsupported interaction: "
        f"{type(request).__name__}"
    )


def show_resume_command(
    session,
    *,
    teacher_review=False,
):

    command = (
        "python -m api.workflows.interactive_cli "
        f"--resume {session.investigation_id}"
    )

    if teacher_review:

        command += " --teacher-review"

    print(
        "\nInvestigation ID:",
        session.investigation_id,
    )

    print(
        "\nResume command:\n"
    )

    print(command)


def display_completion(session):

    state = session.final_state

    heading(
        "INVESTIGATION SUMMARY"
    )

    print(
        "\nInvestigation ID:",
        state.investigation_id,
    )

    print(
        "Status:",
        state.terminal_status,
    )

    print(
        "Learning responses recorded:",
        state.completed_activities,
    )

    if state.terminal_status == "blocked":

        print(
            "\nWe couldn't access the "
            "information needed for this investigation."
        )

    elif state.terminal_status == "incomplete":

        print(
            "\nWe haven't found enough reliable "
            "information for this question yet."
        )

    else:

        print(
            "\nYour discovery journey is saved."
        )

    if state.teacher_review_decision:

        print(
            "\nTeacher review:",
            state.teacher_review_decision,
        )

    if state.accepted_guidance:

        print(
            "\nAccepted guidance:"
        )

        print(
            state.accepted_guidance
        )

        print(
            "\nGuidance has not yet been activated "
            "for future investigations."
        )


async def run_session(
    session,
    *,
    teacher_review=False,
):

    display = InvestigationDisplay()

    while not session.is_complete:

        event = session.pending_request

        if event is None:

            raise RuntimeError(
                "Workflow has no pending interaction"
            )

        request = event.data

        if isinstance(
            request,
            (
                ActivityInteractionRequest,
                ReflectionInteractionRequest,
                ContinuationInteractionRequest,
            ),
        ):

            display.show_discoveries(
                session
            )

            display.show_feedback(
                session
            )

        if isinstance(
            request,
            TeacherReviewRequest,
        ):

            if not teacher_review:

                heading(
                    "YOUR DISCOVERY JOURNEY IS SAVED"
                )

                print(
                    "\nYou've finished your exploration."
                )

                print(
                    "Your teacher can review your "
                    "learning journey later."
                )

                show_resume_command(
                    session,

                    teacher_review=True,
                )

                return

        elif teacher_review:

            print(
                "\nTeacher review is not available "
                "at the current investigation stage."
            )

            show_resume_command(
                session
            )

            return

        response = collect_response(
            request,

            teacher_review=teacher_review,
        )

        if response is None:

            heading(
                "EXPLORATION SAVED"
            )

            show_resume_command(
                session,

                teacher_review=teacher_review,
            )

            return

        await session.respond(
            request_id=event.request_id,

            response=response,
        )

    display_completion(
        session
    )


async def main():

    parser = argparse.ArgumentParser(
        description=(
            "DeepDive checkpoint-enabled "
            "interactive demonstration"
        )
    )

    parser.add_argument(
        "--resume",

        metavar="INVESTIGATION_ID",
    )

    parser.add_argument(
        "--teacher-review",

        action="store_true",
    )

    args = parser.parse_args()

    if args.teacher_review and not args.resume:

        parser.error(
            "--teacher-review requires --resume"
        )

    session = None

    try:

        if args.resume:

            session = (
                PersistentInvestigationSession(
                    investigation_id=args.resume,
                )
            )

            print(
                "\n[FRAMEWORK] Restoring investigation"
            )

            await session.restore()

        else:

            classroom_store = ClassroomStore()

            classroom_store.ensure_demo_classroom()

            student_id = select_demo_student(
                classroom_store
            )

            state = prepare_investigation(
                student_id=student_id,

                classroom_id=DEMO_CLASSROOM_ID,

                teacher_id=DEMO_TEACHER_ID,

                passage_id="passage_001",

                passage=DEMO_PASSAGE,

                objective_id="objective_001",

                curriculum_objective=DEMO_OBJECTIVE,

                db_path=classroom_store.learning.db_path,
            )

            heading(
                "DEEPDIVE - DISCOVER SOMETHING NEW"
            )

            print(
                "\nYour teacher can see the questions "
                "you investigate in this classroom "
                "to help support your learning."
            )

            print(
                "\nYour reading:"
            )

            print(state.passage)

            print(
                "\nInvestigation ID:",
                state.investigation_id,
            )

            print(
                "\n[PLANNER] Selected literacy target:",
                state.learning_plan.target_skill,
            )

            print(
                "[PLANNER] Selection reason:",
                state.learning_plan.selection_reason,
            )

            session = (
                PersistentInvestigationSession(
                    investigation_id=(
                        state.investigation_id
                    ),

                    db_path=(
                        classroom_store.learning.db_path
                    ),
                )
            )

            await session.start(state)

        await run_session(
            session,

            teacher_review=args.teacher_review,
        )

    except (
        KeyboardInterrupt,
        EOFError,
        asyncio.CancelledError,
    ):

        print(
            "\nSession interrupted."
        )

        if (
            session is not None

            and session.checkpoint_id is not None

            and not session.is_complete
        ):

            print(
                "The last saved checkpoint "
                "may be available."
            )

            show_resume_command(
                session,

                teacher_review=args.teacher_review,
            )


if __name__ == "__main__":

    asyncio.run(main())
