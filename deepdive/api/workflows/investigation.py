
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
from api.storage.instructional_profile import (
    InstructionalProfileStore,
)

from api.storage.instructional_memory import (
    summarize_instructional_profile,
)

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
)

from api.planning.probe_planner import (
    build_initial_probe,
    select_next_probe,
    MAX_PROBE_ACTIVITIES,
)

from api.planning.probe_validation import (
    validate_probe_activity,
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

    if activity.design is not None:

        material = activity.design.material

        if material.origin == "instructional_example":

            print("\nLET'S TRY AN EXAMPLE\n")

        elif material.origin == "original_reading":

            print("\nFROM YOUR READING\n")

        else:

            print("\nFROM OUR DISCOVERIES\n")

        print(material.text)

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

    previous_activities = []

    learning_events = []

    activity_planning = []

    probe = build_initial_probe(
        learning_plan
    )

    max_activities = learning_plan.max_activities

    stop_reason = None

    investigation["observations"] = []

    investigation["learning_events"] = []

    investigation["activity_planning"] = []

    investigation["probe_policy"] = (
        "probe_v1"
    )

    for activity_number in range(max_activities):

        print(
            f"\n[AGENT] Sensemaking activity "
            f"{activity_number + 1} started"
        )

        print(
            "[PROBE] Stage: "
            f"{probe.stage}"
        )

        print(
            "[PROBE] Target skill: "
            f"{probe.target_skill}"
        )

        print(
            "[PROBE] Selection reason: "
            f"{probe.selection_reason}"
        )

        print(
            "[PROBE] Support mode: "
            f"{probe.support_mode}"
        )

        if probe.support_strategy is not None:

            print(
                "[PROBE] Support strategy: "
                f"{probe.support_strategy}"
            )

        support_focus = (
            learning_plan.activity_goal

            + "\n\n"

            + learning_plan.learning_evidence_needed

            + "\n\n"

            + probe.activity_goal

            + "\n\n"

            + probe.observation_boundary

            + "\n\nEarlier learning history:\n"

            + build_history_context(
                learning_memory,

                probe.target_skill,
            )
        )

        if evidence.status == "insufficient":

            # Append research constraints instead of
            # replacing the instructional objective.

            support_focus += (
                "\n\nResearch limitations:\n"

                "Help the student understand what "
                "the research has discovered so far. "

                "Preserve unresolved research gaps. "

                "Do not require information that "
                "the research has not established. "

                "Continue practicing the specified "
                "literacy operation."
            )

        support_focus += (
            "\n\nInstructional constraints:\n"

            "Follow the supplied probe plan. "

            "Do not infer a learning difficulty "
            "from an individual response. "

            "Keep constructed examples separate "
            "from retrieved scientific discoveries."
        )

        activity = generate_activity(
            investigation_id=investigation_id,

            passage=DEMO_PASSAGE,

            passage_id=(
                selected_question.passage_id
            ),

            question=selected_question.question,

            prediction=prediction,

            evidence=evidence,

            target_skill=probe.target_skill,

            previous_observations=observations,

            support_mode=probe.support_mode,

            previous_prompts=[
                item.prompt

                for item in previous_activities
            ],

            support_focus=support_focus,

            probe_plan=probe,

            previous_activities=(
                previous_activities
            ),
        )

        # Revalidate at the workflow boundary before
        # showing the activity or recording responses.

        activity = validate_probe_activity(
            activity=activity,

            probe=probe,

            evidence=evidence,

            original_passage=DEMO_PASSAGE,

            original_passage_id=(
                selected_question.passage_id
            ),

            previous_activities=(
                previous_activities
            ),
        )

        if activity.investigation_id != investigation_id:

            raise ValueError(
                "Activity investigation mismatch"
            )

        result, submission = run_learning_activity(
            activity,

            store,
        )

        observation = result.observation

        if observation.activity_id != activity.id:

            raise ValueError(
                "Observation activity mismatch"
            )

        if submission.activity_id != activity.id:

            raise ValueError(
                "Submission activity mismatch"
            )

        if observation.skill != probe.target_skill:

            raise ValueError(
                "Observation skill mismatch"
            )

        observations.append(
            observation
        )

        previous_activities.append(
            activity
        )

        planning_entry = {
            "activity_id": activity.id,

            "target_skill": probe.target_skill,

            "support_mode": probe.support_mode,

            "selection_reason": (
                probe.selection_reason
            ),

            "support_focus": support_focus,

            "probe_plan": probe.model_dump(
                mode="json"
            ),
        }

        activity_planning.append(
            planning_entry
        )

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

            "probe_plan": probe.model_dump(
                mode="json"
            ),
        })

        investigation["observations"] = [
            item.model_dump(mode="json")

            for item in observations
        ]

        investigation["learning_events"] = (
            learning_events
        )

        investigation["activity_planning"] = (
            activity_planning
        )

        investigation["next_action"] = (
            result.next_action
        )

        store.save_checkpoint(
            investigation_id=investigation_id,

            state=investigation,
        )

        completed_activities = len(
            observations
        )

        next_probe = select_next_probe(
            previous_probe=probe,

            observation=observation,

            completed_activities=(
                completed_activities
            ),

            max_activities=max_activities,
        )

        if next_probe is None:

            if probe.stage == "transfer_check":

                stop_reason = (
                    "transfer_check_completed"
                )

            elif completed_activities >= max_activities:

                stop_reason = (
                    "activity_limit"
                )

            else:

                stop_reason = (
                    "scaffold_sequence_completed"
                )

            break

        if next_probe.stage == "scaffolded_application":

            print(
                "\nLet's explore another helpful clue."
            )

        elif next_probe.stage == "transfer_check":

            print(
                "\nLet's try what we've learned "
                "in a new example."
            )

        probe = next_probe

    if stop_reason is None:

        stop_reason = "activity_limit"

    investigation["next_action"] = (
        "finish"
    )

    investigation["stop_reason"] = (
        stop_reason
    )

    store.save_checkpoint(
        investigation_id=investigation_id,

        state=investigation,
    )

    print("\n" + "=" * 50)

    print("YOUR DISCOVERY JOURNEY")

    print("=" * 50)

    print(
        "\nYou explored a question, made a "
        "prediction, read new information and "
        "practiced applying what you learned."
    )

    print(
        "\n[SESSION] Completed "
        f"{len(observations)} learning activities"
    )

    print(
        f"[PROBE] Sequence ended: {stop_reason}"
    )

    return {
        "observations": [
            item.model_dump(mode="json")

            for item in observations
        ],

        "learning_events": learning_events,

        "activity_planning": activity_planning,

        "probe_policy": "probe_v1",

        "next_action": "finish",

        "stop_reason": stop_reason,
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
    instructional_profiles = InstructionalProfileStore(
        store.db_path
    )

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
    instructional_profile_before = (
        instructional_profiles.get_profile(
            student_id=student_id,
        )
    )

    instructional_memory_before = (
        summarize_instructional_profile(
            instructional_profile_before
        )
    )

    learning_plan = build_learning_plan(
        learning_memory=learning_memory,

        curriculum_objective=DEMO_OBJECTIVE,

        eligible_skills=DEMO_ELIGIBLE_SKILLS,

        max_activities=MAX_PROBE_ACTIVITIES,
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
        "[INSTRUCTION] Loaded "
        f"{instructional_memory_before['summary']['instructional_events']} "
        "previous instructional events"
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
        "instructional_memory_before": (
            instructional_memory_before
        ),
        "instructional_memory_after": None,
        "learning_plan": learning_plan.model_dump(
            mode="json"
        ),
        "exploration_context": exploration_context,
        "activity_planning": [],
        "probe_policy": "probe_v1",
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
        instructional_profile_after = (
            instructional_profiles.get_profile(
                student_id=student_id,
            )
        )

        investigation["instructional_memory_after"] = (
            summarize_instructional_profile(
                instructional_profile_after
            )
        )

        print(
            "\n[INSTRUCTION] Updated profile: "
            f"{instructional_profile_after['summary']['instructional_events']} "
            "recorded instructional events"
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
