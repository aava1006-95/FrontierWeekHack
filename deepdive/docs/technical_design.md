# DeepDive V2 — technical solution design

Microsoft Agent-a-thon, Architect track | Synthetic classroom prototype | Source baseline [ebfc57d](https://github.com/aava1006-95/FrontierWeekHack/tree/ebfc57daf639412df29a3ed4497a555805a777a6/deepdive/competition_v2).

## 1. Solution and design rationale

Information access alone does not create learning motivation. DeepDive turns middle school students' curiosity into shared learning. The first personalization round uses individual interests to practice foundational literacy objectives; teacher instruction then bridges to a common curriculum. The second round reconnects interests to the shared topic, supports individual practice, and proposes complementary peer activities.

The V2 fixture is grade 7, ocean waste, setting (L01) and cause-and-effect (L02), with five synthetic profiles. One S01 case was recorded; the other dashboard cases are illustrative.

## 2. Architecture

Four Microsoft Foundry prompt agents are invoked through Microsoft Agent Framework's sequential WorkflowBuilder and Executor stages, with explicit shared dictionary state. The Azure AI Projects client uses DefaultAzureCredential and a configured project endpoint. The agent instructions specify GPT-5-mini. Separate roles and modes support independent evaluation and targeted recovery; additional calls increase cost and latency. No autonomous agent-to-agent chat or parallel scheduling is claimed.

- **Curiosity**: interest_warmup and curriculum_curiosity. Inputs are objectives and individual interests, then learning requirements; outputs are fictional warmup questions and three curriculum-connected choices.
- **Discovery**: baseline_assessment, learning_preparation and exploration. Inputs are deterministic scored records, teacher notes, chosen topic and approved evidence; outputs are interpretations, requirements and reading proposals.
- **Student Partner**: individual, feedback, pair, exit_assessment. Inputs are approved materials, scores, willing students and requirements; outputs are assessments, hints, groups and independent exit proposals.
- **Teacher Partner**: baseline_report and teacher_review. Inputs are recorded baseline/practice/exit/group evidence and teacher notes; outputs are teaching priorities, limitations and next-lesson proposals.

See [AGENTS.md](../competition_v2/AGENTS.md), [workflow.py](../competition_v2/workflow.py) and [foundry.py](../competition_v2/foundry.py).

## 3. Workflow and controls

| Stage | Execution and handoff |
|---|---|
| Warmup | Curiosity generates a fictional interest-only assessment; teacher approves; Python scores responses. |
| Baseline | Discovery interprets scores; Teacher Partner drafts instruction priorities. |
| Instruction | Teacher reviews baseline report, confirms simulated 15-minute instruction and records notes. |
| Preparation | Discovery generates per-student learning requirements with coverage validation. |
| Curiosity | Curiosity proposes three topic choices; student chooses. |
| Exploration | Discovery generates reading from supplied teacher evidence; quotation checks and teacher approval. |
| Practice | Student Partner uses exact approved passage, assessment and feedback; scores preserve attempt and support status. |
| Collaboration | Willing students are grouped in pairs or at most one trio if possible; teacher approves; observations are recorded or marked not_assessed. |
| Exit | Student Partner proposes new fictional assessment; teacher approves; independent responses scored without hints. |
| Report | Teacher Partner synthesizes evidence and proposes next lesson; teacher records decision. |

Stage state is checkpointed by atomic file replacement. Manual resume starts the next stage, but unfinished work may be repeated. The one-student recording does not establish actual peer grouping. The offline dashboard and rule-based chat are not connected to the V2 backend.

## 4. Observability and resilience

The V2 adapter appends local JSONL trace events: trace_id, span_id, agent, mode, attempt, response_id (when available), usage fields, duration_ms, status and error_type (when applicable). Raw prompts/responses are not written by this trace adapter. The parser retries invalid JSON up to three attempts. Workflow-level selected contract validation retries are separate (up to three proposals). The reused rate-limit helper retries up to five attempts and rejects delay over five minutes. Its internal retries are not separately visible in V2 JSONL. Parsed status ok does not certify semantics.

The recorded trace contains 13 generation attempts, 12 successful parsed responses, and one recovered invalid_json during teacher_review. See [evidence index](../evidence/README.md). Proposed production strategy: OpenTelemetry/Application Insights, correlation of parent/child spans and proposal rejections, latency percentiles, retry/failure rates, token cost, alerts and privacy-reviewed retention. These are not deployed.

## 5. Evaluation approach

[Offline tests](../competition_v2/test_contracts.py) exercise correct/incorrect/uncertain/missing scoring, supported retries, valid assessment, invalid uncertainty key, exact quotation checks and group membership. Nine passing cases and ten reached stages were reported in the submission. [Contracts](../competition_v2/contracts.py) are authoritative for deterministic outcomes. Quote matching does not establish entailment; teacher review remains required for semantic quality.

S01 cause-and-effect: incorrect baseline and first practice; correct after feedback and on exit. The exit task was too similar to establish transfer; further independent checks recommended. A supported retry is not independent evidence. This is synthetic, not an efficacy finding.

Future evaluation: teacher-rated age appropriateness, key/distractor correctness, interest relevance, grounding entailment and report fidelity; negative cases for malformed proposals, rejected approvals, missing/uncertain answers, interruption and odd-sized groups; independently different transfer tasks; teacher preparation time and classroom-scale cost/latency in an approved pilot.

## 6. Responsible AI and engineering learnings

- Generative assessment and interpretations are proposals; deterministic Python scores exact selected answers and retains metadata. Teacher approval is required at material/assessment and instructional decision gates.
- V2 is separately versioned from V1. Bounded roles, structured contracts, retry limits and checkpoints make failures easier to investigate. No guaranteed recovery or exactly-once execution.
- Teacher-provided illustrative reading is the evidence source in the V2 fixture. Live retrieval is not part of this run.
- Checkpoints include teacher-only answer keys and full synthetic state, so do not publish them. Local telemetry minimizes content, not all identifying metadata.
- Before real deployment: student data minimization and retention, role-based access, encryption, age-appropriate content safety, injection testing, audit history, semantic evaluation and UI integration.

## 7. Impact and reproduction

One teacher's preliminary estimate suggests preparation could drop from 2–3 hours to about one hour; 50–67% estimated reduction, not a controlled study. Validate actual teacher time and learning outcomes before claiming impact.

Follow the [README](../README.md) to install requirements, run offline tests, configure four Foundry agents and start or resume the synthetic CLI. The detailed PDF and original evidence screenshots are separate submission artifacts. No raw JSONL or test output was independently rerun or retrieved for this documentation.

**AI personalizes. Teachers guide. Students connect.**
