
from uuid import uuid4

from api.storage.teacher_guidance import get_approved_guidance

from api.orchestration.state import (
    InvestigationState,
)

from api.storage.learning_store import (
    LearningStore,
)

from api.storage.classroom_store import (
    ClassroomStore,
)

from api.storage.curiosity_profile import (
    CuriosityProfileStore,
)

from api.storage.instructional_profile import (
    InstructionalProfileStore,
)

from api.storage.learning_memory import (
    summarize_learning_profile,
)

from api.storage.instructional_memory import (
    summarize_instructional_profile,
)

from api.planning.learning_planner import (
    build_learning_plan,
)

from api.planning.exploration_context import (
    build_exploration_context,
)

from api.planning.probe_planner import (
    MAX_PROBE_ACTIVITIES,
)


DEFAULT_ELIGIBLE_SKILLS = (
    "vocabulary",
    "sentence_comprehension",
    "inferential_comprehension",
    "evidence_organization",
)


def prepare_investigation(
    *,
    student_id: str,
    classroom_id: str,
    teacher_id: str,
    passage_id: str,
    passage: str,
    objective_id: str,
    curriculum_objective: str,
    eligible_skills=DEFAULT_ELIGIBLE_SKILLS,
    max_activities=MAX_PROBE_ACTIVITIES,
    db_path=None,
) -> InvestigationState:
    """
    Prepare an investigation using persistent
    student learning and curiosity history.

    No hosted agents are called.

    No investigation or learning observation
    is created during preparation.
    """

    store = LearningStore(
        db_path
    )

    classroom_store = ClassroomStore(
        store.db_path
    )

    # Validate classroom ownership and membership
    # before loading personal learning history.

    students = classroom_store.list_students(
        classroom_id=classroom_id,

        teacher_id=teacher_id,
    )

    enrolled_student_ids = {
        student["student_id"]

        for student in students
    }

    if student_id not in enrolled_student_ids:

        raise PermissionError(
            "Student is not enrolled in this classroom"
        )

    learning_profile = store.get_learning_profile(
        student_id
    )

    learning_memory = (
        summarize_learning_profile(
            learning_profile
        )
    )

    guidance = get_approved_guidance(
        student_id=student_id, classroom_id=classroom_id,
        teacher_id=teacher_id, db_path=store.db_path,
    )
    if guidance is not None:
        learning_memory['approved_guidance'] = guidance

    curiosity_profiles = CuriosityProfileStore(
        store.db_path
    )

    curiosity_profile = (
        curiosity_profiles.get_profile(
            student_id=student_id,
        )
    )

    instructional_profiles = (
        InstructionalProfileStore(
            store.db_path
        )
    )

    instructional_profile = (
        instructional_profiles.get_profile(
            student_id=student_id,
        )
    )

    instructional_memory = (
        summarize_instructional_profile(
            instructional_profile
        )
    )

    learning_plan = build_learning_plan(
        learning_memory=learning_memory,

        curriculum_objective=(
            curriculum_objective
        ),

        eligible_skills=eligible_skills,

        max_activities=max_activities,
    )

    exploration_context = (
        build_exploration_context(
            curiosity_profile=(
                curiosity_profile
            ),

            learning_plan=learning_plan,
        )
    )

    investigation_id = (
        f"investigation_{uuid4().hex[:12]}"
    )

    state = InvestigationState(
        investigation_id=investigation_id,

        student_id=student_id,

        classroom_id=classroom_id,

        teacher_id=teacher_id,

        passage_id=passage_id,

        passage=passage,

        objective_id=objective_id,

        curriculum_objective=(
            curriculum_objective
        ),

        stage="prepared",

        learning_memory_before=(
            learning_memory
        ),

        instructional_memory_before=(
            instructional_memory
        ),

        learning_plan=learning_plan,

        exploration_context=(
            exploration_context
        ),

        execution_trace=[
            "investigation_preparation",
        ],
    )

    return state
