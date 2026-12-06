# DeepDive V2 — evidence index

**Scope:** recorded synthetic S01 execution and submitted slides, December 5, 2026. These are developer-provided results, not a newly rerun verification. Source baseline: [ebfc57d](https://github.com/aava1006-95/FrontierWeekHack/tree/ebfc57daf639412df29a3ed4497a555805a777a6/deepdive/competition_v2).

| Evidence | Reported result | Interpretation |
|---|---|---|
| Foundry agents screenshot (slide 7) | Four V2 agents, version 2, status Running | Hosted agent presence |
| [Execution trace transcription](execution_trace_transcribed.csv) (slide 7) | 13 rows: 12 ok, 1 invalid_json, followed by successful teacher_review | Recorded orchestration and a specific recovered parse failure |
| Workflow completion (slide 7) | 10/10 stages reached | Single-student workflow; collaboration fallback is possible |
| Unit tests (slide 7) | 9/9 passing reported | Offline deterministic contracts, not semantic or classroom validation |
| Teacher dashboard (slide 6) | S01 recorded synthetic case + 4 illustrative cases | Offline visualization, rule-based chat, not live integration |
| Teacher feedback (slide 8) | 2–3 hours → ~1 hour estimated prep | Preliminary estimate from one teacher, not controlled evidence |

The CSV is manually transcribed from the submitted trace screenshot, not the original JSONL. Summed displayed durations are 136.669 seconds across attempts; this is not end-to-end wall-clock latency and excludes human pauses and any unlogged activity. A successful parsed response does not establish semantic validity.

## Verification

- Inspect [V2 implementation](../competition_v2/) and [agent contracts](../competition_v2/AGENTS.md).
- Run `python -m pytest competition_v2/test_contracts.py -q` from `deepdive/` after installing dependencies.
- Run `python -m competition_v2.demo --student S01` with configured Azure access.
- V2 stores local trace files at `~/.deepdive-v2/<trace_id>.jsonl` and the latest stage checkpoint at `~/.deepdive-v2/checkpoint.json`.

## Evidence attachments to add with submission

The PDF technical submission and original slide screenshots are supplied separately as submission artifacts. Upload the following reviewed copies here if desired: `foundry_agents.jpg`, `execution_trace.jpg`, `teacher_dashboard.jpg`, and `../docs/DeepDive_Architect_Submission.pdf`.

Original JSONL, raw checkpoint and independent pytest output were not available to the documentation author. Do not fabricate them. If you add real raw execution evidence, review it for credentials, project/response identifiers, prompt content, personal data and answer keys. Never publish raw checkpoints or real student information. A sanitized report export may be added later, clearly labeled synthetic.
