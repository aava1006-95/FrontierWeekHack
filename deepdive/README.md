# DeepDive V2 — From curiosity to connection

**Microsoft Agent-a-thon | Architect track | Synthetic classroom prototype**

Today's students can access information in seconds. DeepDive connects individual curiosity to common learning goals, so middle school students learn with one another rather than in isolated AI learning paths.

**Personalize twice:** (1) familiar interests introduce a foundational literacy skill; (2) after explicit teacher instruction, reconnect interests to a shared curriculum and complementary collaboration tasks.

## Start here for judging

- [Technical design and implementation notes](docs/technical_design.md)
- [Evidence and verification index](evidence/README.md)
- [Recorded execution trace — screenshot transcription](evidence/execution_trace_transcribed.csv)
- [Four agent contracts](competition_v2/AGENTS.md)
- [Ten-stage workflow](competition_v2/workflow.py)
- [Deterministic contracts](competition_v2/contracts.py) and [offline tests](competition_v2/test_contracts.py)
- [Pinned implementation baseline](https://github.com/aava1006-95/FrontierWeekHack/tree/ebfc57daf639412df29a3ed4497a555805a777a6/deepdive/competition_v2)

**Recorded evidence (developer-reported, not a fresh independent rerun):** four Foundry agents running; ten stages reached; twelve successful logical calls; thirteen generation attempts including one invalid JSON response and successful retry; nine passing offline tests. The teacher dashboard is an offline, rule-based prototype, not a connected frontend. One recorded synthetic student case and four illustrative cases are shown in the submission. No real student outcomes are claimed.

## Solution architecture

```mermaid
flowchart TD
    H["Teacher / synthetic student operator"] --> W["Microsoft Agent Framework<br/>10 sequential executors"]
    W --> C["Curiosity"]
    W --> D["Discovery"]
    W --> S["Student Partner"]
    W --> T["Teacher Partner"]
    W <--> P["Python scoring, validation<br/>and shared state"]
    W --> K["Local checkpoint JSON"]
    C --> F["Foundry adapter / JSONL traces"]
    D --> F
    S --> F
    T --> F
    U["Offline teacher dashboard<br/>Recorded and illustrative data"] -. "Not live-connected" .- W
```

The four separately hosted prompt agents are invoked through the Foundry adapter using structured JSON proposals. They exchange information through orchestration and shared state, not autonomous peer-to-peer messaging. Teacher approval and deterministic checks retain authority over assessments and materials.

| Agent | Responsibility | Handoff |
|---|---|---|
| Curiosity | Interest warmups and topic choices | Assessment or selected topic |
| Discovery | Interpret scores and prepare grounded materials | Learning requirements, approved reading candidates |
| Student Partner | Practice, feedback, grouping and exit assessment | Scored records and proposed groups |
| Teacher Partner | Teaching priorities and next lesson | Evidence-based teacher report and proposals |

## Workflow

| Round | Stages |
|---|---|
| Foundational skills | 1 Warmup → 2 Baseline → 3 Teacher instruction |
| Shared curriculum | 4 Preparation → 5 Curiosity → 6 Exploration → 7 Practice → 8 Collaboration → 9 Exit → 10 Report |

Teacher/operator approvals are required at assessment/material and instruction gates. Python distinguishes correct, incorrect, uncertain and missing responses, preserving supported-retry metadata. Collaboration requires at least two willing students; the recorded S01 run can reach the stage via the no-group fallback. A stage checkpoint supports resuming incomplete work.

## Reproduce the prototype

From the repository root on this branch:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r deepdive/requirements.txt
cd deepdive
python -m pytest competition_v2/test_contracts.py -q
```

Offline tests require no Azure calls. For a live run, configure a private `deepdive/.env` with `PROJECT_CONNECTION_STRING` set to the Foundry project endpoint. Authenticate to Azure with access to that project (DefaultAzureCredential). Create the four agents from [AGENTS.md](competition_v2/AGENTS.md) using the specified GPT-5-mini deployment and exact agent names. From `deepdive/`:

```bash
python -m competition_v2.demo --student S01
# Resume the latest incomplete run:
python -m competition_v2.demo --resume
ls -lt ~/.deepdive-v2/
```

The operator simulates both teacher and student; use synthetic data only. The latest checkpoint is replaced by a new run; preserve necessary private artifacts before starting another. A completed checkpoint exits without rerunning.

## Observability, evaluation and responsible AI

The adapter appends trace/span IDs, role, mode, attempt, response ID, duration, token usage and status to local JSONL. Invalid JSON is retried up to three attempts; selected contract failures are separately retried up to three proposals. The reused rate-limit helper also has bounded retries. Trace status `ok` is not proof of educational correctness.

Offline tests cover scoring outcomes, retry metadata, assessment keys, quotation validation and group coverage. Teacher-only answer keys, exact source quotation checks and approval gates are implemented; semantic grounding, age-appropriate quality, genuinely independent transfer, privacy/security, classroom-scale cost/latency and cloud observability remain future work. Do not publish raw checkpoints, credentials or real student data.

## Repository map

| Path | Purpose |
|---|---|
| `competition_v2/` | Current competition implementation |
| `docs/technical_design.md` | Technical solution and design decisions |
| `evidence/` | Recorded evidence index and trace transcription |
| `docs/legacy-v1-readme.md` | Preserved V1 documentation; not the current V2 results |
| `api/`, `competition/`, `tests/` | Earlier implementation and reusable dependencies; separate from V2 evaluation |

## Impact and next steps

Preliminary feedback from one teacher estimates preparation could decrease from 2–3 hours to about 1 hour (50–67% estimated reduction); this is not a controlled study. Next: teacher-reviewed semantic/regression evaluation, safe student data handling, load and cost measurement, and a sanitized report integration into the dashboard.

**AI personalizes. Teachers guide. Students connect.**
