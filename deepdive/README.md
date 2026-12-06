# 🧠 DeepDive V2 — From Curiosity to Connection

**Track:** Microsoft Agent-a-thon — Architect Track  
**Technology:** Microsoft Foundry · Microsoft Agent Framework · Python  
**Target audience:** Middle school (grades 6–8)  
**Status:** Working synthetic-data multi-agent backend; offline teacher dashboard prototype

Today's students can find almost any answer in seconds. Yet access to information does not guarantee meaningful learning. DeepDive connects each student's curiosity to curriculum objectives and shared classroom experiences, while keeping teachers in control.

**AI personalizes. Teachers guide. Students connect.**

---

## 📌 Start Here

| Resource | Description |
|---|---|
| [Technical solution design](docs/technical_design.md) | Architecture, workflow, observability, evaluation and responsible AI |
| [Evidence and verification index](evidence/README.md) | Recorded results, provenance and limitations |
| [Recorded execution trace](evidence/execution_trace_transcribed.csv) | Screenshot transcription of the 13 generation attempts |
| [Agent prompt contracts](competition_v2/AGENTS.md) | Instructions for all four Foundry agents |
| [Workflow implementation](competition_v2/workflow.py) | Ten-stage Microsoft Agent Framework orchestration |
| [Assessment contracts](competition_v2/contracts.py) | Deterministic scoring and validation |
| [Offline evaluation tests](competition_v2/test_contracts.py) | Reproducible unit tests |
| [Implementation baseline](https://github.com/aava1006-95/FrontierWeekHack/tree/ebfc57daf639412df29a3ed4497a555805a777a6/deepdive/competition_v2) | Pinned V2 source used for the submission |

### Recorded technical achievements

| Metric | Recorded result |
|---|---:|
| Microsoft Foundry agents running | 4/4 |
| Workflow stages reached | 10/10 |
| Successful logical calls | 12/12 |
| Generation attempts | 13 |
| Invalid JSON failures recovered | 1 |
| Offline unit tests passed | 9/9 |

> [!NOTE]
> These are developer-reported results from the recorded synthetic S01 demonstration, not an independently rerun benchmark. The teacher dashboard is an offline prototype with rule-based chat. It displays one recorded synthetic case and four illustrative cases; it is not a live-connected classroom application.

---

## 🎯 Problem & Solution

Middle school teachers must address different interests, reading needs and learning priorities while maintaining a shared curriculum. DeepDive explores a teacher-centered alternative to AI personalization that isolates students in separate learning paths.

### Core innovation: Personalize twice

1. **Engage:** Introduce a foundational literacy skill through a student's personal interest. A basketball fan practices cause and effect through a fictional missed-pass scenario.
2. **Teach:** The teacher reviews baseline evidence, explicitly teaches the skill and introduces a common topic, such as ocean waste.
3. **Reconnect:** Agents connect the student's interest to the shared curriculum: how might litter from a basketball court reach the ocean?
4. **Collaborate:** Students exploring different interests bring complementary discoveries to a teacher-approved group task.

The illustrative classroom uses Grade 7 English, setting (L01), cause and effect (L02), and ocean waste. The fixture includes five synthetic student profiles with different interests and reading-support needs.

---

## 🛠️ Prerequisites

### Required skills

- **Python programming** — running modules, reading JSON and understanding tests.
- **Command line familiarity** — cloning repositories and activating virtual environments.
- **Basic AI agent concepts** — prompts, structured responses and orchestration.

### Required accounts and tools

| Resource | Purpose |
|---|---|
| [GitHub](https://github.com) | Source code and submission |
| [Microsoft Azure](https://azure.microsoft.com/free/) | Foundry project and hosted model access |
| [Microsoft Foundry](https://ai.azure.com) | Create and manage the four prompt agents |
| [Python](https://www.python.org/downloads/) | Run workflow and tests; use a version compatible with the pinned dependencies |
| [Git](https://git-scm.com/) | Clone the competition branch |
| [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) or Azure Cloud Shell | Azure authentication |
| [Visual Studio Code](https://code.visualstudio.com/) (optional) | Local development |

> [!IMPORTANT]
> Offline contract tests do not need Azure access. Live agent execution requires an accessible Foundry project, model deployment, appropriate Azure permissions and available quota. Check the [Azure pricing calculator](https://azure.microsoft.com/pricing/calculator/) before running cloud workloads.

---

## 🚀 Environment Setup & Quick Start

### Step 1: Clone the V2 competition branch

```bash
git clone --branch feature/deepdive-v2 https://github.com/aava1006-95/FrontierWeekHack.git
cd FrontierWeekHack
```

### Step 2: Create a Python virtual environment

**macOS / Linux / Azure Cloud Shell**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r deepdive/requirements.txt
cd deepdive
```

### Step 3: Run offline tests first

```bash
python -m pytest competition_v2/test_contracts.py -q
```

This validates the deterministic assessment and grouping contracts without making Foundry calls.

### Step 4: Configure Microsoft Foundry

1. Open the [Microsoft Foundry portal](https://ai.azure.com).
2. Create or select a project with access to a GPT-5-mini model deployment.
3. Create four prompt agents using the exact names and instructions in [AGENTS.md](competition_v2/AGENTS.md).
4. Copy the project endpoint used by the Azure AI Projects SDK.
5. Create a private `.env` file inside `deepdive/`:

```dotenv
PROJECT_CONNECTION_STRING=<your-foundry-project-endpoint>
MODEL_DEPLOYMENT_NAME=gpt-5-mini
```

The historical environment variable name `PROJECT_CONNECTION_STRING` is retained by the code; its value is passed to `AIProjectClient(endpoint=...)`. Do not substitute a different variable name.

Authenticate using an Azure identity with project access. For local development, sign in with `az login`; Azure Cloud Shell can use its existing authenticated context. The client uses `DefaultAzureCredential`.

> [!WARNING]
> Never commit your real `.env`, credentials, tokens or private project configuration. The four agents must already exist in your accessible project before running the live demo.

### Step 5: Run the synthetic classroom

From `deepdive/`, run one student to reproduce the scope of the recorded demonstration:

```bash
python -m competition_v2.demo --student S01
```

The operator simulates both student responses and teacher approvals. Follow the prompts, review proposals, select answers and provide synthetic instructional notes. To exercise the multi-student grouping path, run the full fixture:

```bash
python -m competition_v2.demo
```

Full-fixture execution requires more calls and has not been validated by the recorded S01 run.

### Step 6: Resume and inspect execution artifacts

```bash
python -m competition_v2.demo --resume
ls -lt ~/.deepdive-v2/
```

A checkpoint stores the next stage and synthetic shared state. A completed checkpoint exits without rerunning. Starting a new run replaces the latest checkpoint; preserve necessary private artifacts first.

---

## 🏗️ Solution Architecture

DeepDive uses role-based agent specialization with sequential orchestration and human approval. Generative agents propose content and interpretations; deterministic Python validates structured outputs and scores selected responses; the teacher retains instructional authority.

```mermaid
flowchart TD
    H["Teacher / synthetic student operator"] --> W["Microsoft Agent Framework<br/>10 sequential executors"]
    W <--> P["Shared state<br/>Python scoring and validation"]
    W --> A["Foundry invocation adapter"]
    A --> C["Curiosity"]
    A --> D["Discovery"]
    A --> S["Student Partner"]
    A --> T["Teacher Partner"]
    A --> L["Local JSONL telemetry"]
    W --> K["Stage checkpoint JSON"]
    U["Offline teacher dashboard<br/>Recorded and illustrative data"] -. "Not live-connected" .- W
```

### Technology stack

| Technology | Purpose |
|---|---|
| Microsoft Foundry | Hosts four specialized prompt agents |
| GPT-5-mini | Model specified by the V2 agent contracts |
| Microsoft Agent Framework | Sequential executors, workflow graph and state handoffs |
| Azure AI Projects SDK | Programmatic agent invocation |
| Azure Identity | DefaultAzureCredential authentication |
| Python | Deterministic scoring, structured validation and checkpoint persistence |
| JSON / JSONL | Agent contracts, shared state and local execution traces |
| pytest | Offline regression tests |
| Offline dashboard | Illustrates how teachers could review recorded learning evidence |

### Four specialized agents

| Agent | Modes | Responsibility |
|---|---|---|
| **Curiosity** | `interest_warmup`, `curriculum_curiosity` | Interest-based fictional assessments and curriculum-connected choices |
| **Discovery** | `baseline_assessment`, `learning_preparation`, `exploration` | Interpret scored evidence, prepare learning requirements and grounded readings |
| **Student Partner** | `individual`, `feedback`, `pair`, `exit_assessment` | Individual practice, supported retries, group proposals and independent exit checks |
| **Teacher Partner** | `baseline_report`, `teacher_review` | Instruction priorities, evidence summaries and next-lesson proposals |

The agents exchange structured information through shared workflow state, rather than autonomous peer-to-peer conversations. Separating roles allows targeted evaluation and retries, although additional model calls introduce latency and cost.

---

## 🔄 Multi-Agent Workflow

```mermaid
flowchart TD
    A["1. Warmup / Curiosity"] --> B["2. Baseline / Discovery + Teacher Partner"]
    B --> C["3. Human teacher instruction"]
    C --> D["4. Learning preparation / Discovery"]
    D --> E["5. Curriculum choices / Curiosity"]
    E --> F["6. Grounded reading / Discovery"]
    F --> G["7. Practice and feedback / Student Partner"]
    G --> H["8. Collaboration / Student Partner"]
    H --> I["9. Independent exit / Student Partner"]
    I --> J["10. Report / Teacher Partner"]
    J --> K["Teacher reviews next-lesson proposal"]
```

| Stage | Handoff or control |
|---|---|
| 1. Warmup | Teacher approves assessment; Python scores selected answers |
| 2. Baseline | Discovery interprets scores; Teacher Partner proposes instruction priorities |
| 3. Instruction | Teacher confirms simulated instruction and provides notes |
| 4. Preparation | Discovery produces learning requirements for each student |
| 5. Curiosity | Student selects one of three curriculum-connected topics |
| 6. Exploration | Reading is checked against supplied evidence and approved by teacher |
| 7. Practice | Student Partner uses approved passage, provides feedback and preserves supported-retry metadata |
| 8. Collaboration | Proposes pairs or at most one trio when sufficient willing students exist; teacher approves |
| 9. Exit | Teacher-approved independent assessment with no hints |
| 10. Report | Teacher Partner synthesizes recorded evidence and proposes next lesson for review |

> [!NOTE]
> The S01 recording demonstrates a single-student run. The collaboration stage can complete through its no-group fallback; actual peer participation or multi-student grouping is not established by that recording.

---

## 🔍 Observability & Reliability

### Implemented telemetry

The Foundry adapter records local JSONL events in `~/.deepdive-v2/`.

| Field | Diagnostic purpose |
|---|---|
| `trace_id`, `span_id` | Correlate an execution and individual attempts |
| `agent`, `mode`, `attempt` | Identify the agent responsibility and retry |
| `response_id` | Identify a Foundry response when available |
| `duration_ms` | Measure invocation duration |
| `input_tokens`, `output_tokens`, `total_tokens` | Observe model usage when returned |
| `status`, `error_type` | Diagnose successful parsing or failures |

### Recovery patterns

- **JSON parsing:** Up to three generation attempts for invalid JSON.
- **Contract validation:** Separate regeneration loop, up to three proposals for selected invalid outputs.
- **Rate limiting:** Bounded retries with backoff through the reused Foundry helper; its internal retries are not individually captured by V2 JSONL.
- **Checkpointing:** Atomic file replacement after completed stages; manual resume can repeat unfinished work.
- **Human oversight:** Rejected assessments or materials are withheld rather than automatically released.

### Recorded failure recovery

The submitted execution trace shows:

```text
teacher_partner  teacher_review  invalid_json  28.072s
teacher_partner  teacher_review  ok            26.450s
```

This is a transcription of the recorded screenshot, not a newly generated log. It demonstrates recovery from a specific malformed response. See the [full transcribed trace](evidence/execution_trace_transcribed.csv).

> [!TIP]
> A trace status of `ok` means the response parsed successfully; it does not establish semantic correctness. Production monitoring would add OpenTelemetry/Application Insights, correlated validation events, latency percentiles, token-cost budgets and alerts. Those integrations are planned, not deployed.

---

## 🧪 Evaluation Approach

### Deterministic evaluation

The nine reported passing offline test cases cover:

- Correct, incorrect, uncertain and missing responses.
- Supported-retry metadata.
- Assessment structure and valid answer keys.
- Rejection of an uncertainty option as the correct answer.
- Exact source quotation checks.
- Group coverage and membership validation.

Run the tests with:

```bash
python -m pytest competition_v2/test_contracts.py -q
```

### Recorded learning evidence

In the synthetic S01 case, cause and effect was incorrect at baseline and first practice, then correct after feedback and at exit. The report notes that the exit scenario was too similar to establish transfer and recommends independent checks.

| Evaluation dimension | Current status |
|---|---|
| Workflow completion | 10/10 stages reported |
| Agent execution | 12 successful logical calls in 13 generation attempts reported |
| Offline contracts | 9/9 tests reported passing |
| JSON failure recovery | Demonstrated in the recorded trace |
| Evidence grounding | Exact quotation validation implemented; semantic entailment still requires review |
| Teacher approval | Implemented at instructional and material gates |
| Peer collaboration | Implemented proposal/fallback path; not demonstrated with multiple students in S01 |
| Educational effectiveness | Not established; synthetic data only |
| Classroom-scale latency and cost | Planned |
| Cloud telemetry and semantic evaluation | Planned |

### Next evaluation steps

Teacher-reviewed rubrics for question quality, reading appropriateness, source entailment, interest relevance and report fidelity; negative cases for invalid proposals and interrupted workflows; genuinely different independent transfer tasks; classroom-scale load and cost measurements.

---

## 🛡️ Security & Responsible AI

> [!WARNING]
> DeepDive V2 is a synthetic-data competition prototype. Do not use real student records or deploy it as a production educational system.

### Implemented safeguards

- Teacher-approved objectives, readings, assessments and instructional proposals.
- Deterministic Python scoring rather than model-assigned correctness.
- Explicit distinctions between missing, uncertain, incorrect and correct responses.
- Supported retries are not treated as independent learning evidence.
- Teacher-provided evidence and quotation validation; fictional passages are labeled.
- Prompt contracts instruct agents not to invent mastery, student responses or participation.
- Local trace adapter avoids writing full prompt/response content, though trace identifiers and other metadata still require review.

### Before a real classroom pilot

Implement production authentication and role-based access, student data minimization, encryption, retention controls, age-appropriate content safeguards, prompt-injection testing, fairness evaluation and audit history.

Never publish raw checkpoints (which include teacher-only keys and assessment records), secrets, tokens or personally identifiable information. Review any evidence files before uploading them. Keep local demo artifacts private.

---

## 📂 Repository Structure

```text
deepdive/
├── README.md
├── competition_v2/
│   ├── AGENTS.md
│   ├── classroom.json
│   ├── contracts.py
│   ├── demo.py
│   ├── foundry.py
│   ├── test_contracts.py
│   └── workflow.py
├── docs/
│   ├── technical_design.md
│   └── legacy-v1-readme.md
├── evidence/
│   ├── README.md
│   └── execution_trace_transcribed.csv
└── requirements.txt
```

Earlier `api/`, `competition/` and `tests/` directories contain previous implementation work and reusable dependencies. The competition entry is V2; previous results are preserved in [legacy documentation](docs/legacy-v1-readme.md) and are not counted as V2 evaluation evidence.

---

## 💡 Engineering Challenges & Learnings

| Challenge | Design response |
|---|---|
| Unreliable generated assessment output | Structured contracts, teacher review and deterministic scoring |
| Malformed model responses | Bounded regeneration and separate validation retries |
| Unsupported factual claims | Supplied evidence and exact quotation checks |
| Overstating mastery | Separate supported responses from independent evidence |
| Isolated personalization | Shared curriculum and complementary group proposals |
| Interrupted execution | Stage checkpoints and manual resume |
| Unrestricted agent autonomy | Explicit teacher approval and deterministic controls |

---

## 📈 Impact & Roadmap

Preliminary feedback from one teacher estimates preparation could decrease from 2–3 hours to about one hour (50–67% estimated reduction). This is not a controlled study.

Next steps are to validate actual preparation time and learning outcomes, expand semantic and multi-student evaluation, test classroom-scale cost and latency, and connect a sanitized backend report to the teacher dashboard.

---

## 🔧 Troubleshooting

| Issue | Suggested resolution |
|---|---|
| Missing Python or Azure modules | Activate the virtual environment and install `deepdive/requirements.txt` from the repository root |
| Missing `PROJECT_CONNECTION_STRING` | Confirm private `deepdive/.env` contains the correct Foundry project endpoint |
| Authentication or authorization error | Sign in to the correct Azure tenant and verify project permissions |
| Agent not found | Verify exact V2 agent names and project selection against AGENTS.md |
| Rate limit | Check deployment quotas; allow bounded backoff or resume the incomplete run later |
| Invalid JSON / rejected proposal | Inspect local status and mode; review agent contracts; resume only when appropriate |
| Checkpoint already complete | Start a new synthetic run if desired, after preserving private artifacts |
| No group activity | At least two willing students are required; a single-student run uses the fallback |

---

## 📚 Resources

- [Microsoft Foundry documentation](https://learn.microsoft.com/azure/ai-foundry/)
- [Microsoft Agent Framework documentation](https://learn.microsoft.com/agent-framework/)
- [Microsoft Agent Framework GitHub](https://github.com/microsoft/agent-framework)
- [Azure Identity documentation](https://learn.microsoft.com/python/api/overview/azure/identity-readme)
- [Responsible AI in Microsoft Foundry](https://learn.microsoft.com/azure/ai-foundry/responsible-use-of-ai-overview)

---

**DeepDive — AI personalizes. Teachers guide. Students connect.**
