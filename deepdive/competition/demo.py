"""Run: cd deepdive && python -m competition.demo --student S03"""
import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
from .workflow import build_workflow, STAGES
from .validators import approved_evidence


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--student", action="append", help="Limit run to selected synthetic student IDs")
    parser.add_argument("--output", default="competition-run.json")
    parser.add_argument("--resume", action="store_true", help="Resume most recent synthetic stage checkpoint")
    args = parser.parse_args()
    start_stage = "curiosity"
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
    state["synthetic"] = True
    if args.resume:
        if args.student:
            parser.error("--resume uses students from checkpoint; omit --student")
        path = Path(os.environ.get("DEEPDIVE_CHECKPOINT", str(Path.home() / ".deepdive-checkpoint.json")))
        saved = json.loads(path.read_text())
        if saved.get("version") != 1 or saved.get("state", {}).get("synthetic") is not True:
            parser.error("Invalid synthetic checkpoint")
        state, start_stage = saved["state"], saved["next_stage"]
        if start_stage == "complete":
            Path(args.output).write_text(json.dumps(state, ensure_ascii=False, indent=2))
            print(f"Completed checkpoint exported to {args.output}")
            return
        if start_stage not in STAGES:
            parser.error("Unknown checkpoint stage")
    print("SYNTHETIC CLASSROOM ONLY — operator plays student and teacher roles.")
    print(f"Starting stage: {start_stage}", flush=True)
    events = await build_workflow(start_stage).run(state)
    outputs = events.get_outputs()
    if not outputs:
        raise RuntimeError("Workflow did not complete; no final report released")
    Path(args.output).write_text(json.dumps(outputs[-1], ensure_ascii=False, indent=2))
    print(f"Teacher-only synthetic run saved locally: {args.output}. Do not commit private records.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for name in ("azure", "httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    asyncio.run(main())
