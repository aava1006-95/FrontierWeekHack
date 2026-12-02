
import asyncio

import json

from dataclasses import dataclass

from typing import Never

from agent_framework import (
    Executor,
    WorkflowBuilder,
    WorkflowContext,
    handler,
    response_handler,
)


@dataclass
class QuestionRequest:

    topic: str

    options: list[str]


class QuestionInteractionExecutor(Executor):

    @handler
    async def process(
        self,

        topic: str,

        ctx: WorkflowContext[str],

    ) -> None:

        request = QuestionRequest(
            topic=topic,

            options=[
                f"How does {topic} happen?",

                f"Why is {topic} important?",

                f"What can we do about {topic}?",
            ],
        )

        print(
            "[FRAMEWORK] Requesting student input"
        )

        await ctx.request_info(
            request,

            response_type=str,
        )

    @response_handler
    async def handle_selection(
        self,

        original_request: QuestionRequest,

        response: str,

        ctx: WorkflowContext[str],

    ) -> None:

        if response not in original_request.options:

            raise ValueError(
                "Invalid question selection"
            )

        print(
            "[FRAMEWORK] Student response received"
        )

        await ctx.send_message(
            response
        )


class SelectionOutputExecutor(Executor):

    @handler
    async def process(
        self,

        selected_question: str,

        ctx: WorkflowContext[Never, dict],

    ) -> None:

        print(
            "[FRAMEWORK] Workflow resumed"
        )

        await ctx.yield_output({
            "selected_question": (
                selected_question
            ),

            "status": "completed",

            "mode": "hitl_smoke_test",
        })


def build_hitl_smoke_workflow():

    interaction = QuestionInteractionExecutor(
        id="question_interaction"
    )

    output = SelectionOutputExecutor(
        id="selection_output"
    )

    return (
        WorkflowBuilder(
            start_executor=interaction
        )

        .add_edge(
            interaction,
            output,
        )

        .build()
    )


async def main():

    print("=" * 60)

    print(
        "DEEPDIVE - HUMAN-IN-THE-LOOP SMOKE TEST"
    )

    print("=" * 60)

    workflow = build_hitl_smoke_workflow()

    first_result = await workflow.run(
        "plastic pollution"
    )

    requests = [
        event

        for event in first_result

        if event.type == "request_info"
    ]

    assert len(requests) == 1

    assert not first_result.get_outputs()

    event = requests[0]

    request = event.data

    print(
        "\n[FRAMEWORK] Workflow awaiting input"
    )

    print(
        "Request ID:",
        event.request_id,
    )

    print(
        "\nWhat makes you curious?\n"
    )

    for index, option in enumerate(
        request.options,

        start=1,
    ):

        print(
            f"{index}. {option}"
        )

    while True:

        choice = input(
            "\nChoose a question: "
        ).strip()

        if choice.isdigit():

            index = int(choice) - 1

            if 0 <= index < len(
                request.options
            ):

                break

        print(
            "Please choose a valid option."
        )

    selected_question = (
        request.options[index]
    )

    second_result = await workflow.run(
        responses={
            event.request_id: (
                selected_question
            ),
        },
    )

    outputs = (
        second_result.get_outputs()
    )

    assert len(outputs) == 1

    output = outputs[0]

    assert (
        output["selected_question"]
        == selected_question
    )

    assert (
        output["status"]
        == "completed"
    )

    print(
        "\n--- FINAL WORKFLOW OUTPUT ---\n"
    )

    print(
        json.dumps(
            output,
            indent=2,
        )
    )

    print(
        "\nHuman-in-the-loop smoke test passed."
    )


if __name__ == "__main__":

    asyncio.run(main())
