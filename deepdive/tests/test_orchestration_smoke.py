
import asyncio

import pytest

from api.orchestration.smoke_test import (
    run_smoke_workflow,
)


def test_workflow_executes_all_four_stages():

    output = asyncio.run(
        run_smoke_workflow(
            "plastic pollution"
        )
    )

    assert output["execution_trace"] == [
        "curiosity",
        "research",
        "sensemaking",
        "mentor",
    ]


def test_workflow_preserves_input_topic():

    output = asyncio.run(
        run_smoke_workflow(
            "ocean ecosystems"
        )
    )

    assert output["topic"] == "ocean ecosystems"

    assert "ocean ecosystems" in output["question"]


def test_workflow_preserves_intermediate_outputs():

    output = asyncio.run(
        run_smoke_workflow(
            "plastic pollution"
        )
    )

    assert output["question"]

    assert output["discovery"]

    assert output["activity"]["skill"] == "vocabulary"

    assert output["mentor_recommendation"]


def test_workflow_completes_successfully():

    output = asyncio.run(
        run_smoke_workflow(
            "plastic pollution"
        )
    )

    assert output["status"] == "completed"

    assert output["mode"] == "synthetic_smoke_test"


def test_empty_topic_is_rejected():

    with pytest.raises(
        ValueError,
        match="Topic cannot be empty",
    ):

        asyncio.run(
            run_smoke_workflow("   ")
        )


def test_workflow_runs_are_isolated():

    async def execute():

        first = await run_smoke_workflow(
            "plastic pollution"
        )

        second = await run_smoke_workflow(
            "marine biodiversity"
        )

        return first, second

    first, second = asyncio.run(execute())

    assert first["topic"] == "plastic pollution"

    assert second["topic"] == "marine biodiversity"

    assert len(first["execution_trace"]) == 4

    assert len(second["execution_trace"]) == 4

    assert (
        first["execution_trace"]
        is not second["execution_trace"]
    )
