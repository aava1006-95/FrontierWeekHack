"""Run V2 synthetic classroom from deepdive/."""
import argparse
import asyncio
import json
import logging
from pathlib import Path
from uuid import uuid4
from .workflow import build_workflow, STAGES

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--student", action="append")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    root = Path.home() / ".deepdive-v2"
    root.mkdir(mode=0o700, exist_ok=True)
    checkpoint = root / "checkpoint.json"
    if args.resume:
        if args.student:
            parser.error("--resume cannot be combined with --student")
        saved = json.loads(checkpoint.read_text())
        state, start = saved["state"], saved["next_stage"]
        if state.get("synthetic") is not True:
            parser.error("Only synthetic classroom checkpoints are supported")
        if start == "complete":
            print("Workflow already complete. Report:", checkpoint)
            return
        if start not in STAGES:
            parser.error("Unknown checkpoint stage")
    else:
        state = json.loads(Path(__file__).with_name("classroom.json").read_text())
        if args.student:
            state["students"] = [s for s in state["students"] if s["id"] in args.student]
            if {s["id"] for s in state["students"]} != set(args.student):
                parser.error("Unknown student ID")
        state["trace_id"] = uuid4().hex
        state["trace_path"] = str(root / (state["trace_id"] + ".jsonl"))
        state["checkpoint_path"] = str(checkpoint)
        state["approved_evidence"] = [{"source_id": "teacher_reading", "text": state["lesson"]["reading"]}]
        start = STAGES[0]
    print("SYNTHETIC V2 CLASSROOM — operator simulates teacher and student roles.")
    print("Starting:", start, "Trace:", state["trace_id"])
    await build_workflow(start).run(state)
    print("Checkpoint:", checkpoint, "Trace:", state["trace_path"])

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for name in ("azure", "httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    asyncio.run(main())
