
from agent_framework import WorkflowBuilder

from api.orchestration.adaptive_graph import (
    should_continue_learning,
    SegmentOutputExecutor,
)

from api.orchestration.interactive_graph import (
    should_reflect,
    should_stop,
)

from api.orchestration.persistence import (
    InvestigationPersistence,
)

from api.orchestration.executors.curiosity import (
    CuriosityExecutor,
)

from api.orchestration.executors.research import (
    ResearchExecutor,
)

from api.orchestration.executors.sensemaking import (
    SensemakingExecutor,
)

from api.orchestration.executors.student import (
    QuestionInteractionExecutor,
    PredictionInteractionExecutor,
    ActivityInteractionExecutor,
)

from api.orchestration.executors.reflection import (
    ReflectionInteractionExecutor,
    ContinuationInteractionExecutor,
)

from api.orchestration.executors.continuation import (
    ContinuationExecutor,
)

from api.orchestration.executors.mentor import (
    MentorExecutor,
)

from api.orchestration.executors.teacher import (
    TeacherReviewExecutor,
)

from api.orchestration.executors.persistence import (
    PersistenceExecutor,
)


def build_persistent_workflow(
    *,
    db_path=None,
):
    """
    Build the complete persistent four-agent
    investigation workflow.
    """

    persistence = InvestigationPersistence(
        db_path
    )

    def checkpoint(
        id,
        *,
        refresh_memory=False,
    ):

        return PersistenceExecutor(
            id=id,

            persistence=persistence,

            refresh_memory=refresh_memory,
        )

    curiosity = CuriosityExecutor(
        id="curiosity"
    )

    question = QuestionInteractionExecutor(
        id="question_interaction"
    )

    prediction = PredictionInteractionExecutor(
        id="prediction_interaction"
    )

    research = ResearchExecutor(
        id="research"
    )

    sensemaking = SensemakingExecutor(
        id="sensemaking"
    )

    activity = ActivityInteractionExecutor(
        id="activity_interaction",

        persistence=persistence,
    )

    reflection = ReflectionInteractionExecutor(
        id="reflection_interaction"
    )

    continuation = ContinuationExecutor(
        id="continuation"
    )

    continuation_choice = (
        ContinuationInteractionExecutor(
            id="continuation_interaction"
        )
    )

    mentor = MentorExecutor(
        id="mentor"
    )

    teacher = TeacherReviewExecutor(
        id="teacher_review"
    )

    output = SegmentOutputExecutor(
        id="segment_output"
    )

    persist_start = checkpoint(
        "persist_start"
    )

    persist_research = checkpoint(
        "persist_research"
    )

    persist_response = checkpoint(
        "persist_response"
    )

    persist_reflection = checkpoint(
        "persist_reflection"
    )

    persist_suggestions = checkpoint(
        "persist_suggestions"
    )

    refresh_memory = checkpoint(
        "refresh_memory",

        refresh_memory=True,
    )

    persist_mentor = checkpoint(
        "persist_mentor"
    )

    persist_completion = checkpoint(
        "persist_completion"
    )

    return (
        WorkflowBuilder(
            name="deepdive_persistent_v1",

            start_executor=curiosity,
        )

        .add_edge(
            curiosity,
            question,
        )

        .add_edge(
            question,
            prediction,
        )

        .add_edge(
            prediction,
            persist_start,
        )

        .add_edge(
            persist_start,
            research,
        )

        .add_edge(
            research,
            persist_research,
        )

        .add_edge(
            persist_research,
            sensemaking,

            condition=should_continue_learning,
        )

        .add_edge(
            persist_research,
            output,

            condition=should_stop,
        )

        .add_edge(
            sensemaking,
            activity,
        )

        .add_edge(
            activity,
            persist_response,
        )

        .add_edge(
            persist_response,
            sensemaking,

            condition=should_continue_learning,
        )

        .add_edge(
            persist_response,
            reflection,

            condition=should_reflect,
        )

        .add_edge(
            reflection,
            persist_reflection,
        )

        .add_edge(
            persist_reflection,
            continuation,
        )

        .add_edge(
            continuation,
            persist_suggestions,
        )

        .add_edge(
            persist_suggestions,
            continuation_choice,
        )

        .add_edge(
            continuation_choice,
            refresh_memory,
        )

        .add_edge(
            refresh_memory,
            mentor,
        )

        .add_edge(
            mentor,
            persist_mentor,
        )

        .add_edge(
            persist_mentor,
            teacher,
        )

        .add_edge(
            teacher,
            persist_completion,
        )

        .add_edge(
            persist_completion,
            output,
        )

        .build()
    )
