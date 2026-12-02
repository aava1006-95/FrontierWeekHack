
import json
from uuid import uuid4

from api.agents.sensemaking import generate_activity

from api.schemas.sensemaking import ActivitySubmission

from api.tools.assessment import evaluate_activity

from api.agents.curiosity import generate_questions
from api.agents.research import research

from api.schemas.curiosity import (
    QuestionOption,
    ResearchRequest,
)
from api.agents.mentor import generate_mentor_brief
from api.schemas.mentor import TeacherGuidance

from api.storage.learning_store import LearningStore

from api.storage.classroom_store import (
    ClassroomStore,
    DEMO_CLASSROOM_ID,
)
from api.storage.curiosity_store import (
    CuriosityStore,
)

from api.storage.curiosity_profile import (
    CuriosityProfileStore,
)
from api.workflows.student_selection import (
    select_demo_student,
)

from api.storage.learning_memory import (
    summarize_learning_profile,
    build_history_context,
)
from api.planning.learning_planner import (
    build_learning_plan,
    SKILL_PRIORITY,
    SKILL_OBJECTIVES,
)

from api.planning.exploration_context import (
    build_exploration_context,
)

from api.schemas.planning import LearningPlan

from api.planning.reflection import (
    build_research_gap_context,
)

from api.workflows.prediction_reflection import (
    run_prediction_reflection,
)

from api.planning.continuation import (
    build_continuation_context,
)

from api.workflows.continuation import (
    run_followup_selection,
)

DEMO_PASSAGE = (
    "Plastic waste can travel through rivers "
    "into oceans. Marine animals sometimes "
    "mistake small pieces of plastic for food."
)

DEMO_OBJECTIVE = (
    "Distinguish claims from evidence "
    "and recognize cause and effect."
)

DEMO_ELIGIBLE_SKILLS = (
    "vocabulary",
    "sentence_comprehension",
    "inferential_comprehension",
    "evidence_organization",
)


def create_research_request(
    question: QuestionOption,
    objective: str,
) -> ResearchRequest:
    """Convert a selected question into a research task."""

    return ResearchRequest(
        question_id=question.id,

        sanitized_query=question.question,

        needed_context=(
            "Investigate these topics: "
            + ", ".join(question.search_topics)
        ),

        purpose=objective,
    )


def select_question(questions):
    """Allow the student to select a question."""

    print("\nWhat makes you curious?\n")

    for index, question in enumerate(
        questions, start=1
    ):
        print(f"{index}. {question.question}")

    while True:

        choice = input(
            "\nChoose a question number: "
        ).strip()

        if choice.isdigit():

            index = int(choice) - 1

            if 0 <= index < len(questions):
                return questions[index]

        print("Please choose a valid question.")



def collect_prediction(question: QuestionOption) -> str:
    """Let the student choose a prediction."""

    print("\nWhat's your best guess?")
    print("It's okay if you're not sure yet!\n")

    predictions = [
        *question.prediction_options,
        "I'm not sure yet",
    ]

    for index, prediction in enumerate(
        predictions, start=1
    ):
        print(f"{index}. {prediction}")

    while True:

        choice = input(
            "\nChoose your best guess: "
        ).strip()

        if choice.isdigit():

            index = int(choice) - 1

            if 0 <= index < len(predictions):
                return predictions[index]

        print("Please choose one of the options.")


def display_evidence(pack):

    sources = {
        source.source_id: source
        for source in pack.sources
    }

    print("\n" + "=" * 50)
    print("LOOK WHAT WE DISCOVERED!")
    print("=" * 50)

    print(f"\nResearch status: {pack.status}")

    for index, card in enumerate(
        pack.cards, start=1
    ):

        source = sources[card.source_id]

        print(f"\nDiscovery {index}")
        print(card.accessible_claim)

        print(f"\nSource: {source.publisher}")
        print(f"Article: {source.title}")
        print(f"URL: {source.url}")

    if pack.missing_context:

        print("\nStill to investigate:")

        for item in pack.missing_context:
            print(f"- {item}")


def run_learning_activity(activity, store):

    print("\n" + "=" * 50)
    print("WHAT DID YOU DISCOVER?")
    print("=" * 50)

    if activity.learning_support:
        print("\nLET'S EXPLORE A CLUE\n")
        print(activity.learning_support)

    print("\n" + activity.prompt)

    hint_used = False

    while True:

        for index, option in enumerate(
            activity.options, start=1
        ):
            print(f"{index}. {option.text}")

        if activity.hint and not hint_used:
            print("H. Show a hint")

        choice = input("\nYour answer: ").strip()

        if (
            choice.lower() == "h"
            and activity.hint
            and not hint_used
        ):
            print("\nHint:", activity.hint)
            hint_used = True
            continue

        if choice.isdigit():

            index = int(choice) - 1

            if 0 <= index < len(activity.options):

                selected = activity.options[index]
                break

        print("Please select a valid option.")

    submission = ActivitySubmission(
        activity_id=activity.id,
        selected_option_id=selected.id,
    )

    result = evaluate_activity(
        activity,
        submission,
        hint_used=hint_used,
        first_attempt=True,
    )

    event_id = (
        f"{activity.investigation_id}:"
        f"{activity.id}:response_1"
    )

    recorded = store.record_activity(
        event_id=event_id,
        activity=activity,
        submission=submission,
        hint_used=hint_used,
        first_attempt=True,
    )

    if recorded:
        print("\n[MEMORY] Learning event saved")
    else:
        print("\n[MEMORY] Learning event already saved")


    print("\nFeedback:")
    print(result.feedback)

    print("\n[OBSERVATION]")
    print(
        result.observation.model_dump_json(indent=2)
    )

    print(
        f"\n[ROUTE] {result.next_action}"
    )

    return result, submission

def run_adaptive_learning(
    investigation_id,
    selected_question,
    prediction,
    evidence,
    store,
    learning_memory,
    investigation,
    learning_plan: LearningPlan,
):

    observations = []
    previous_prompts = []
    learning_events = []

    target_skill = learning_plan.target_skill

    support_mode = learning_plan.support_mode

    support_focus = (
        learning_plan.activity_goal
        + "\n"
        + learning_plan.learning_evidence_needed
    )

    route_reason = learning_plan.selection_reason
    if evidence.status == "insufficient":
        support_focus = (
            "Help the student understand what the "
            "research has discovered so far. "
            "Explain what remains unknown. "
            "Do not ask questions that require "
            "information we have not found."
        )

    max_activities = learning_plan.max_activities

    for activity_number in range(max_activities):

        print(
            f"\n[AGENT] Sensemaking activity "
            f"{activity_number + 1} started"
        )

        print(
            "[PLANNER] Activity target: "
            f"{target_skill}"
        )
        activity = generate_activity(
            investigation_id=investigation_id,
            passage=DEMO_PASSAGE,
            passage_id=selected_question.passage_id,
            question=selected_question.question,
            prediction=prediction,
            evidence=evidence,
            target_skill=target_skill,
            previous_observations=observations,
            support_mode=support_mode,
            previous_prompts=previous_prompts,
            support_focus=(
                support_focus

                + "\n\nResearch constraints:\n"

                + (
                    "Use only the available evidence. "
                    "Preserve any unresolved research gaps. "
                    "Do not require information that "
                    "Research has not established."
                )

                + "\n\nActivity design constraints:\n"

                + (
                    "Teach the target skill through "
                    "the student's investigation. "
                    "Use plausible alternative answers. "
                    "Do not place the exact answer "
                    "in the introductory learning support. "
                    "Do not treat supported selection "
                    "as independent comprehension."
                )

                + "\n\nEarlier learning history:\n"

                + build_history_context(
                    learning_memory,
                    target_skill,
                )
            ),
        )


        
        result, submission = run_learning_activity(
            activity,
            store,
        )

        observations.append(result.observation)
        previous_prompts.append(activity.prompt)
        investigation["activity_planning"].append({
            "activity_id": activity.id,

            "target_skill": target_skill,

            "support_mode": support_mode,

            "selection_reason": route_reason,

            "support_focus": support_focus,
        })

        learning_events.append({
            "activity": activity.model_dump(
                mode="json"
            ),
            "submission": submission.model_dump(
                mode="json"
            ),
            "assessment": result.model_dump(
                mode="json"
            ),
        })

        investigation["observations"] = [
            observation.model_dump(mode="json")
            for observation in observations
        ]

        investigation["learning_events"] = learning_events

        investigation["next_action"] = (
            result.next_action
        )

        store.save_checkpoint(
            investigation_id=investigation_id,
            state=investigation,
        )


        if activity_number == max_activities - 1:
            break


        if result.next_action in (
            "scaffold_vocab",
            "scaffold_sentence",
            "retry_activity",
        ):

            print(
                "\nLet's explore another helpful clue."
            )

            requested_skill = {
                "scaffold_vocab": "vocabulary",

                "scaffold_sentence": (
                    "sentence_comprehension"
                ),

                "retry_activity": activity.skill,
            }[result.next_action]

            if (
                requested_skill
                not in learning_plan.eligible_skills
            ):

                requested_skill = activity.skill

            target_skill = requested_skill

            support_mode = "targeted"

            route_reason = (
                f"response_route:{result.next_action}"
            )

            support_focus = (
                SKILL_OBJECTIVES[target_skill][
                    "activity_goal"
                ]

                + "\n"

                + (
                    "Provide accessible support and "
                    "a new opportunity to apply the idea. "
                    "Do not assume a specific learning "
                    "difficulty from the previous answer."
                )
            )

        elif result.next_action == "verify_claim":

            print(
                "\nReady for another discovery?"
            )

            # Combine historical observation counts
            # with responses recorded in this session.

            updated_memory = {
                "dimensions": {
                    skill: dict(dimension)

                    for skill, dimension in
                    learning_memory[
                        "dimensions"
                    ].items()
                }
            }

            for observation in observations:

                dimension = updated_memory[
                    "dimensions"
                ][observation.skill]

                dimension["practice_responses"] += 1

                if observation.result == "correct":

                    dimension[
                        "practice_answer_key_matches"
                    ] += 1

                if observation.hint_used:

                    dimension["hints_used"] += 1

            next_plan = build_learning_plan(
                learning_memory=updated_memory,

                curriculum_objective=(
                    learning_plan.curriculum_objective
                ),

                eligible_skills=(
                    learning_plan.eligible_skills
                ),

                max_activities=(
                    learning_plan.max_activities
                ),
            )

            target_skill = next_plan.target_skill

            support_mode = next_plan.support_mode

            route_reason = (
                "coverage_replan:"
                + next_plan.selection_reason
            )

            support_focus = (
                next_plan.activity_goal

                + "\n"

                + next_plan.learning_evidence_needed
            )

        else:

            break


    print("\n" + "=" * 50)
    print("YOUR DISCOVERY JOURNEY")
    print("=" * 50)

    print(
        "\nYou explored a question, made a prediction, "
        "read new information and checked your understanding."
    )

    print(
        f"\n[SESSION] Completed "
        f"{len(observations)} learning activities"
    )

    return {
        "observations": [
            observation.model_dump()
            for observation in observations
        ],
        "next_action": result.next_action,
        "stop_reason": (
            "activity_limit"
            if len(observations) == max_activities
            else "route_not_handled"
        ),
    }


def run_teacher_review(investigation):

    print("\n" + "=" * 50)
    print("TEACHER REVIEW - DEMO MODE")
    print("=" * 50)

    print("\n[AGENT] Mentor started")

    brief = generate_mentor_brief(
        investigation
    )

    print("[AGENT] Mentor completed")

    print("\nInvestigation summary:")
    print(brief.investigation_summary)

    print("\nObserved strengths:")

    for signal in brief.strengths:
        print(f"- {signal.summary}")

    print("\nSupport opportunities:")

    for signal in brief.support_opportunities:
        print(f"- {signal.summary}")

    print("\nRecommended strategy:")
    print(brief.recommendation.strategy)

    print("\nSuggested next activity:")
    print(
        brief.recommendation.suggested_activity
    )

    print("\nReason for recommendation:")
    print(brief.recommendation.rationale)

    print("\nInterpretation limitations:")

    for limitation in brief.limitations:
        print(f"- {limitation}")

    print("\nSuggested teacher guidance:")
    print(brief.suggested_guidance)

    print("\n1. Approve guidance")
    print("2. Edit guidance")
    print("3. Do not approve")

    approved_guidance = None

    while True:

        choice = input(
            "\nTeacher decision: "
        ).strip()

        if choice == "1":

            approved_guidance = TeacherGuidance(
                investigation_id=(
                    investigation["investigation_id"]
                ),
                version=1,
                guidance=brief.suggested_guidance,
                approved=True,
            )

            break

        elif choice == "2":

            edited = input(
                "\nEnter your guidance: "
            ).strip()

            if not 5 <= len(edited) <= 500:
                print(
                    "Please enter 5-500 characters."
                )
                continue

            approved_guidance = TeacherGuidance(
                investigation_id=(
                    investigation["investigation_id"]
                ),
                version=1,
                guidance=edited,
                approved=True,
            )

            break

        elif choice == "3":
            break

        else:
            print("Please choose 1, 2 or 3.")

    if approved_guidance:

        print("\n[TEACHER] Guidance approved")

    else:

        print("\n[TEACHER] No guidance approved")

    return {
        "mentor_brief": brief.model_dump(),
        "teacher_guidance": (
            approved_guidance.model_dump()
            if approved_guidance
            else None
        ),
    }






def run_investigation():

    store = LearningStore()

    classroom_store = ClassroomStore(
        store.db_path
    )

    classroom_store.ensure_demo_classroom()
    curiosity_store = CuriosityStore(
        store.db_path
    )

    curiosity_profiles = CuriosityProfileStore(
        store.db_path
    )

    student_id = select_demo_student(
        classroom_store
    )

    profile_before = store.get_learning_profile(
        student_id
    )
    curiosity_before = curiosity_profiles.get_profile(
        student_id=student_id,
    )


    learning_memory = summarize_learning_profile(
        profile_before
    )

    learning_plan = build_learning_plan(
        learning_memory=learning_memory,

        curriculum_objective=DEMO_OBJECTIVE,

        eligible_skills=DEMO_ELIGIBLE_SKILLS,

        max_activities=2,
    )

    exploration_context = build_exploration_context(
        curiosity_profile=curiosity_before,

        learning_plan=learning_plan,
    )


    print("\n" + "=" * 50)
    print("DeepDive - Discover Something New")
    print("=" * 50)

    print(
        "\nYour teacher can see the questions "
        "you investigate in this classroom "
        "to help support your learning."
    )
    print(
        f"\nWelcome, "
        f"{profile_before['display_name']}!"
    )

    previous_count = sum(
        dimension["total_observations"]
        for dimension in
        profile_before["dimensions"].values()
    )

    print(
        f"\n[MEMORY] Loaded "
        f"{previous_count} previous learning events"
    )
    print(
        "\n[CURIOSITY] Loaded "
        f"{curiosity_before['summary']['selected_root_questions']} "
        "previous exploration choices"
    )

    if curiosity_before["pending_followups"]:

        print(
            "[CURIOSITY] "
            f"{len(curiosity_before['pending_followups'])} "
            "follow-up questions awaiting exploration"
        )

    print("\nYour reading:")
    print(DEMO_PASSAGE)

    print("\n[AGENT] Curiosity started")

    
    print(
        "\n[PLANNER] Selected literacy target: "
        f"{learning_plan.target_skill}"
    )

    print(
        "[PLANNER] Selection reason: "
        f"{learning_plan.selection_reason}"
    )

    print(
        "[PLANNER] Activity budget: "
        f"{learning_plan.max_activities}"
    )

    curiosity_result = generate_questions(
        passage=DEMO_PASSAGE,

        objective=DEMO_OBJECTIVE,

        passage_id="passage_001",

        objective_id="objective_001",

        exploration_context=exploration_context,
    )


    print("[AGENT] Curiosity completed")

    selected_question = select_question(
        curiosity_result.questions
    )

    print("\nYour selected question:")
    print(selected_question.question)

    prediction = collect_prediction(
        selected_question
    )

    investigation_id = (
        f"investigation_{uuid4().hex[:12]}"
    )

    store.start_investigation(
        investigation_id=investigation_id,
        student_id=student_id,
        question=selected_question.question,
        prediction=prediction,
        passage=DEMO_PASSAGE,
        classroom_id=DEMO_CLASSROOM_ID,
    )

    investigation = {
        "investigation_id": investigation_id,
        "classroom_id": DEMO_CLASSROOM_ID,
        "teacher_question_visibility": "classroom",
        "question": selected_question.model_dump(
            mode="json"
        ),
        "prediction": prediction,
        "evidence": None,
        "observations": [],
        "learning_events": [],
        "question_shared": False,
        "learning_memory_before": learning_memory,
        "learning_plan": learning_plan.model_dump(
            mode="json"
        ),
        "exploration_context": exploration_context,
        "activity_planning": [],
        "research_gap_context": None,
        "prediction_reflection": None,
        "continuation_context": None,
        "continuation": None,
        "next_action": None,
        "stop_reason": None,
    }

    store.save_checkpoint(
        investigation_id=investigation_id,
        state=investigation,
    )

    print("\n[MEMORY] Investigation created")

    try:

        root_node_id = (
            curiosity_store.register_root_question(
                investigation_id=investigation_id,

                student_id=student_id,

                question=selected_question,
            )
        )

        print(
            "\n[CURIOSITY] Selected question "
            "saved to curiosity graph"
        )
        
        research_request = create_research_request(
            selected_question,
            DEMO_OBJECTIVE,
        )

        print("\n[HANDOFF] Curiosity -> Research")
        print("\n[AGENT] Research started")

        evidence = research(research_request)

        print("[AGENT] Research completed")

        
        investigation["evidence"] = (
            evidence.model_dump(mode="json")
        )
        investigation["research_gap_context"] = (
            build_research_gap_context(
                evidence
            )
        )

        store.save_checkpoint(
            investigation_id=investigation_id,

            state=investigation,
        )

        research_outcome = (
            curiosity_store.record_research_outcome(
                investigation_id=investigation_id,

                student_id=student_id,

                evidence=evidence,
            )
        )

        print(
            "\n[CURIOSITY] Research status: "
            f"{research_outcome['root_status']}"
        )

        print(
            "[CURIOSITY] Research gaps saved: "
            f"{len(research_outcome['research_gap_ids'])}"
        )

        graph = curiosity_store.get_graph(
            investigation_id=investigation_id,

            student_id=student_id,
        )

        print(
            "[CURIOSITY] Discoveries available: "
            f"{graph['discovery_count']}"
        )

        display_evidence(evidence)


        if evidence.status == "blocked":

            investigation["stop_reason"] = (
                "research_blocked"
            )

            store.complete_investigation(
                investigation_id=investigation_id,
                state=investigation,
                status="blocked",
            )

            print(
                "\nWe couldn't access the "
                "information needed for this "
                "investigation."
            )

            return investigation

        if not evidence.cards:

            investigation["stop_reason"] = (
                "no_reliable_evidence"
            )

            store.complete_investigation(
                investigation_id=investigation_id,
                state=investigation,
                status="incomplete",
            )

            print(
                "\nWe haven't found reliable "
                "information for this question yet."
            )

            return investigation

        if evidence.status == "insufficient":

            print(
                "\nWe've made some discoveries, "
                "but haven't answered everything yet."
            )

            print(
                "[ROUTE] Continue with partial evidence"
            )

        print(
            "\n[HANDOFF] Research -> Sensemaking"
        )

        learning_state = run_adaptive_learning(
            investigation_id=investigation_id,

            selected_question=selected_question,

            prediction=prediction,

            evidence=evidence,

            store=store,

            learning_memory=learning_memory,

            investigation=investigation,

            learning_plan=learning_plan,
        )

        investigation.update(learning_state)

        reflection = run_prediction_reflection(
            investigation_id=investigation_id,

            original_prediction=prediction,

            evidence=evidence,
        )

        investigation["prediction_reflection"] = (
            reflection.model_dump(
                mode="json"
            )
        )

        store.save_checkpoint(
            investigation_id=investigation_id,

            state=investigation,
        )

        continuation_context = (
            build_continuation_context(
                exploration_context=(
                    exploration_context
                ),

                current_question=(
                    selected_question.question
                ),

                evidence=evidence,

                reflection=reflection,
            )
        )

        investigation["continuation_context"] = (
            continuation_context
        )

        print(
            "\n[AGENT] Curiosity continuation started"
        )

        try:

            continuation_result = generate_questions(
                passage=DEMO_PASSAGE,

                objective=DEMO_OBJECTIVE,

                passage_id=(
                    selected_question.passage_id
                ),

                objective_id=(
                    selected_question.objective_id
                ),

                exploration_context=(
                    continuation_context
                ),
            )

        except RuntimeError as error:

            print(
                "\n[CURIOSITY] Follow-up generation "
                "unavailable."
            )

            print(
                "Your completed learning activities "
                "and discoveries are still saved."
            )

            print(
                f"[WARNING] {type(error).__name__}"
            )

            investigation["continuation"] = {
                "suggestions": [],

                "selected_followup": None,

                "student_decision": None,

                "status": "generation_unavailable",
            }

        else:

            print(
                "[AGENT] Curiosity continuation "
                "completed"
            )

            investigation["continuation"] = (
                run_followup_selection(
                    curiosity_store=curiosity_store,

                    investigation_id=(
                        investigation_id
                    ),

                    student_id=student_id,

                    root_node_id=root_node_id,

                    current_question=(
                        selected_question.question
                    ),

                    questions=(
                        continuation_result.questions
                    ),
                )
            )

            investigation["continuation"][
                "status"
            ] = "completed"

        store.save_checkpoint(
            investigation_id=investigation_id,

            state=investigation,
        )

        print(
            "\n[CURIOSITY] Continuation state saved"
        )

        
        print(
            "\n[REFLECTION] Student reflection saved"
        )


        profile_after = store.get_learning_profile(
            student_id
        )

        investigation["learning_memory_after"] = (
            summarize_learning_profile(profile_after)
        )

        
        store.save_checkpoint(
            investigation_id=investigation_id,
            state=investigation,
        )

        print(
            "\n[CLASSROOM] Investigation question "
            "available to assigned teacher"
        )
        # Synthetic teacher demonstration only.
        # Production authorization is not implemented.

        print(
            "\nEntering simulated teacher review."
        )

        teacher_state = run_teacher_review(
            investigation
        )

        investigation["mentor_brief"] = (
            teacher_state["mentor_brief"]
        )

        # Legacy review output is retained for history,
        # but it is not active instructional guidance.

        investigation["demo_teacher_review"] = (
            teacher_state["teacher_guidance"]
        )

        investigation["teacher_guidance"] = None

        store.complete_investigation(
            investigation_id=investigation_id,
            state=investigation,
            
        )

        print("\n[MEMORY] Investigation saved")

        print("\n--- Student Learning Profile ---\n")

        
        print(json.dumps(
            profile_after,
            indent=2,
        ))

        curiosity_after = curiosity_profiles.get_profile(
            student_id=student_id,
        )

        print(
            "\n--- Student Curiosity Profile ---\n"
        )

        print(json.dumps(
            {
                "summary": curiosity_after["summary"],

                "candidate_interest_topics": (
                    curiosity_after[
                        "candidate_interest_topics"
                    ]
                ),

                "selected_questions": (
                    curiosity_after[
                        "selected_questions"
                    ]
                ),

                "unresolved_research_gaps": (
                    curiosity_after[
                        "unresolved_research_gaps"
                    ]
                ),
            },

            indent=2,
        ))

        return investigation


    except (KeyboardInterrupt, EOFError):

        investigation["stop_reason"] = (
            "session_interrupted"
        )

        store.complete_investigation(
            investigation_id=investigation_id,
            state=investigation,
            question_shared=investigation[
                "question_shared"
            ],
            status="incomplete",
        )

        print(
            "\n[MEMORY] Partial investigation saved"
        )

        raise

    except Exception:

        investigation["stop_reason"] = (
            "workflow_error"
        )

        store.complete_investigation(
            investigation_id=investigation_id,
            state=investigation,
            question_shared=investigation[
                "question_shared"
            ],
            status="incomplete",
        )

        print(
            "\n[MEMORY] Partial investigation saved"
        )

        raise


    


if __name__ == "__main__":
    run_investigation()
