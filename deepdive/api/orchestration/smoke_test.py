
import asyncio
import json

from typing import Never

from agent_framework import (
    Executor,
    WorkflowBuilder,
    WorkflowContext,
    handler,
)


class CuriosityExecutor(Executor):

    @handler
    async def process(
        self,
        topic: str,
        ctx: WorkflowContext[dict],
    ) -> None:

        print("[FRAMEWORK] Curiosity executed")

        state = {
            "mode": "synthetic_smoke_test",

            "topic": topic,

            "question": (
                f"What makes {topic} important?"
            ),

            "execution_trace": [
                "curiosity"
            ],
        }

        await ctx.send_message(state)


class ResearchExecutor(Executor):

    @handler
    async def process(
        self,
        state: dict,
        ctx: WorkflowContext[dict],
    ) -> None:

        print("[FRAMEWORK] Research executed")

        updated_state = {
            **state,

            "discovery": (
                "Synthetic discovery for "
                "workflow verification only."
            ),

            "execution_trace": [
                *state["execution_trace"],
                "research",
            ],
        }

        await ctx.send_message(
            updated_state
        )


class SensemakingExecutor(Executor):

    @handler
    async def process(
        self,
        state: dict,
        ctx: WorkflowContext[dict],
    ) -> None:

        print("[FRAMEWORK] Sensemaking executed")

        updated_state = {
            **state,

            "activity": {
                "skill": "vocabulary",

                "prompt": (
                    "Synthetic vocabulary activity."
                ),
            },

            "execution_trace": [
                *state["execution_trace"],
                "sensemaking",
            ],
        }

        await ctx.send_message(
            updated_state
        )


class MentorExecutor(Executor):

    @handler
    async def process(
        self,
        state: dict,
        ctx: WorkflowContext[Never, dict],
    ) -> None:

        print("[FRAMEWORK] Mentor executed")

        final_state = {
            **state,

            "mentor_recommendation": (
                "Synthetic recommendation. "
                "No student assessment performed."
            ),

            "execution_trace": [
                *state["execution_trace"],
                "mentor",
            ],

            "status": "completed",
        }

        await ctx.yield_output(
            final_state
        )


def build_smoke_workflow():

    curiosity = CuriosityExecutor(
        id="curiosity"
    )

    research = ResearchExecutor(
        id="research"
    )

    sensemaking = SensemakingExecutor(
        id="sensemaking"
    )

    mentor = MentorExecutor(
        id="mentor"
    )

    return (
        WorkflowBuilder(start_executor=curiosity)

        .add_edge(
            curiosity,
            research,
        )

        .add_edge(
            research,
            sensemaking,
        )

        .add_edge(
            sensemaking,
            mentor,
        )

        .build()
    )


async def run_smoke_workflow(
    topic: str,
):

    if not topic.strip():

        raise ValueError(
            "Topic cannot be empty."
        )

    workflow = build_smoke_workflow()

    result = await workflow.run(
        topic.strip()
    )

    outputs = result.get_outputs()

    if len(outputs) != 1:

        raise RuntimeError(
            "Expected exactly one workflow output."
        )

    return outputs[0]


async def main():

    print("=" * 60)

    print(
        "DEEPDIVE - AGENT FRAMEWORK SMOKE TEST"
    )

    print("=" * 60)

    output = await run_smoke_workflow(
        "plastic pollution"
    )

    print("\n--- WORKFLOW OUTPUT ---\n")

    print(
        json.dumps(
            output,
            indent=2,
        )
    )

    expected_trace = [
        "curiosity",
        "research",
        "sensemaking",
        "mentor",
    ]

    assert (
        output["execution_trace"]
        == expected_trace
    )

    assert output["status"] == "completed"

    print(
        "\nAgent Framework smoke test passed."
    )


if __name__ == "__main__":

    asyncio.run(main())
