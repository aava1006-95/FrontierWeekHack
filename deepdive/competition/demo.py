"""Run: cd deepdive && python -m competition.demo --student S03"""
import argparse
import asyncio
import json
import logging
from pathlib import Path
from .workflow import build_workflow
from .validators import approved_evidence


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--student", action="append", help="Limit run to selected synthetic student IDs")
    parser.add_argument("--output", default="competition-run.json")
    args = parser.parse_args()
    state = json.loads(Path(__file__).with_name("classroom.json").read_text())
    lesson = state["lesson"]
    lesson.update(
        content_objectives=[
            {"id": "C01", "objective": "Explain what animal migration is."},
            {"id": "C02", "objective": "Identify different reasons animals migrate."},
            {"id": "C03", "objective": "Distinguish tracking observations from explanations of migration causes."}],
        language_objectives=[
            {"id": "L01", "objective": "Understand vocabulary in context."},
            {"id": "L02", "objective": "Use because to express cause and effect."},
            {"id": "L03", "objective": "Communicate discoveries using supporting evidence."}],
        class_duration_minutes=45, teacher_introduction_minutes=10)
    if not any(s["id"] == "S05" for s in state["students"]):
        state["students"].append({"id": "S05", "english_support": "developing",
                                  "interests": ["weather", "seasons"], "language_goal": "sentence comprehension"})
    if args.student:
        state["students"] = [s for s in state["students"] if s["id"] in args.student]
        if {s["id"] for s in state["students"]} != set(args.student):
            parser.error("Unknown student ID")
    state["approved_evidence"] = approved_evidence(
        [{"source_id": "teacher_reading", "text": lesson["reading"]}], lesson["approved_domains"])
    print("SYNTHETIC CLASSROOM ONLY — operator plays student and teacher roles.")
    events = await build_workflow().run(state)
    outputs = events.get_outputs()
    if not outputs:
        raise RuntimeError("Workflow did not complete; no final report released")
    Path(args.output).write_text(json.dumps(outputs[-1], ensure_ascii=False, indent=2))
    print(f"Teacher-only synthetic run saved locally: {args.output}. Do not commit private records.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
