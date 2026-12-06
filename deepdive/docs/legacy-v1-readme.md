# DeepDive — curiosity-driven literacy

A synthetic-data competition prototype for grades 6–8. DeepDive connects students' questions to evidence-based reading activities and teacher-directed instructional planning. It is not a diagnostic tool or a validated literacy intervention.

## Architecture

```mermaid
flowchart TD
    UI["Student Explorer / Teacher Studio (planned Next.js)"] --> API["FastAPI demo API"]
    API --> W["Microsoft Agent Framework: deepdive_persistent_v1"]
    W --> C["Foundry Curiosity"]
    W --> R["Foundry Research"]
    W --> S["Foundry Sensemaking"]
    W --> M["Foundry Mentor"]
    R --> E["Restricted live retrieval: EPA, NOAA, UNEP"]
    W --> P["Deterministic planning, validation and assessment"]
    W --> DB["SQLite: investigations, observations, curiosity graph, teacher guidance"]
    W --> CP["Native file checkpoints"]
    API --> CI["Classroom insights and mission planner"]
    CI --> M
    DB --> CI
    DB --> P
```

The frontend is not implemented yet. The API and CLI use the same persistent workflow. Four specialized hosted Foundry agents share the deployed GPT-5-mini model; deterministic Python services own assessment, policy and persistence.

| Agent | Responsibility | Boundary |
|---|---|---|
| Curiosity | Personalized question choices and continuation suggestions | Student chooses; predictions are ungraded |
| Research | Restricted source retrieval and evidence cards | Exact quotation and source validation; unresolved gaps remain visible |
| Sensemaking | Contextual literacy activities and targeted support | Structured validation, deterministic answer-key scoring |
| Mentor | Individual and classroom teaching recommendations | Human review required; no autonomous guidance approval |

## Workflow

1. Prepare an investigation from curriculum, curiosity and literacy history, with a snapshot of any classroom-scoped approved guidance.
2. Curiosity proposes questions; student selects one and a prediction.
3. Research retrieves evidence. Blocked or unusable evidence ends the workflow safely; partial evidence can proceed with stated gaps.
4. Sensemaking generates an initial probe, optionally a scaffolded application, and an independent transfer check, within the activity budget.
5. The student reflects and chooses a possible next question.
6. Mentor proposes an individual recommendation using actual recorded observations.
7. The workflow suspends for teacher review. The teacher approves, edits or rejects.
8. Approved guidance is versioned and loaded in subsequent investigations. An edited recommendation preserves the original draft and links its revision.

Native Agent Framework checkpoints preserve suspended interactions. SQLite preserves educational history independently. Teacher approval and terminal investigation completion share a SQLite transaction. Other workflow/checkpoint writes are not globally atomic.

## Code map

| Directory | Purpose |
|---|---|
| api/agents | Foundry adapters and structured generation |
| api/orchestration | Stateful graph, executors, student/teacher interactions and recovery |
| api/planning | Instructional planning, validation, activity presentation, classroom mission selection |
| api/schemas | Pydantic contracts |
| api/storage | SQLite storage, discovery projections, literacy history, approved guidance, API ownership |
| api/tools | Retrieval and deterministic assessment |
| api/main.py | FastAPI application |
| tests | Offline regression and mocked HTTP workflow tests |

The classroom insights projection includes classroom-attributed records, selected branches and source-backed discoveries. Shared normalized AI search labels are candidate connections, not verified interests. Classroom Mentor receives aggregate coverage and candidate topics rather than roster names; free text may still contain personal information. Its recommendation is a proposal, not an automatic classroom assignment.

## Local run (synthetic demo only)

From the repository root, create/activate a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r deepdive/requirements.txt
cd deepdive
python -m pytest tests/ -q
```

Tests supply dummy Foundry configuration. Live execution requires Azure authentication, a configured project endpoint and existing hosted agents. On Azure Cloud Shell use the repository setup script and existing project configuration. Never commit .env, tokens, database files or checkpoints.

Configure separate private demo credentials, and use isolated storage for acceptance testing:

```bash
umask 077
export DEEPDIVE_TEACHER_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export DEEPDIVE_STUDENT_TOKEN_001="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export DEEPDIVE_DB_PATH="$HOME/deepdive-acceptance/deepdive.db"
export DEEPDIVE_CHECKPOINT_DIR="$HOME/deepdive-acceptance/checkpoints"
mkdir -p "$HOME/deepdive-acceptance"
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Use Authorization: Bearer with the corresponding credential. Tokens are configured at startup. Do not publish the forwarded port or embed credentials in frontend JavaScript. API documentation: /docs and /openapi.json. The API is a single-worker demo, not production identity federation.

## API sequence

- Student: POST /investigations with student_id, then use the returned interaction.request_id and POST /investigations/{id}/respond.
- For question, prediction, reflection and continuation send action=select and selection_id.
- For activities send activity_id and action=submit_response with selection_id, or action=request_hint with no selection_id.
- GET /investigations/{id} restores the current interaction. Stale request IDs return 409.
- Teacher: GET /teacher/reviews, GET /investigations/{id}, then POST /teacher/reviews/{id}/decision with request_id, decision and edited_guidance only for edited decisions.
- GET /students/{id}/profile shows teacher-visible approved guidance for the assigned class.
- GET /investigations/{id}/graph exposes discovery provenance.
- GET /classrooms/{id}/insights and POST /classrooms/{id}/mission support teacher planning.

## Evidence and limitations

At the Step 63 baseline, the four hosted agents completed a live investigation including separate-process checkpoint recovery and teacher editing. At the competition API milestone, 588 automated tests and local API startup/health/auth checks were reported passing by the developer. The HTTP tests use mocked hosted agent outputs. Live validation of the new API, classroom Mentor mode and guidance handoff remains required.

- Activity formats remain single-selection, with skill-specific presentation metadata; semantic ambiguity and distractor quality require human evaluation.
- Versioned teacher guidance is passed to the model, but compliance is not guaranteed. Earlier Step 63 approvals are not automatically migrated.
- File checkpoints and database contain sensitive records and are not application-encrypted. Single-process locking is not distributed concurrency protection.
- Demo bearer credentials are not production school authentication. Do not use real student data.
- Profiles record observations, not mastery, diagnoses or demonstrated educational improvement.
- No production deployment, peer collaboration, or frontend is claimed. Classroom plans are not persistently approved yet.
- Formal agent tracing and semantic quality evaluation remain future work.

## Competition explanation

DeepDive makes curiosity the starting point rather than a reward for completing a quiz. It uses agent specialization for flexible content and research, deterministic services for reliable control, and persistent human approval for teacher-directed adaptation. The intended product is a connected student discovery and teacher planning loop, not simply a chatbot with four prompts.

Competition eligibility, pre-existing project rules and submission requirements must be confirmed with the event organizers.

## Live competition acceptance — December 2, 2026 (US Eastern)

Developer-reported Azure Cloud Shell execution verified the following on the competition branch, including the Sensemaking provenance-repair change in commit 2347c55:

- All four hosted agents executed through FastAPI and Microsoft Agent Framework.
- Investigation `investigation_7a43dbfd7d4e` completed with NOAA/EPA retrieval, three vocabulary observations (incorrect initial, correct scaffold, correct independent), reflection, selected follow-up, and teacher-edited approval.
- A scaffold generation failed provenance validation after the initial response had been persisted. After the repair-payload change and server restart, checkpoint restoration generated a valid scaffold without resubmitting the response. This demonstrates recovery in this case, not guaranteed recovery from every failure.
- The original Mentor draft was retained as superseded, its linked revision approved, and guidance version 1 persisted.
- Teacher-only classroom insights returned five synthetic students, one observed student, four discoveries, and no invented shared-topic connections. Live classroom Mentor returned a sentence comprehension mission requiring teacher approval.
- Investigation `investigation_017dcef8ca44` reached its initial sentence comprehension activity with insufficient research explicitly identifying four missing areas. SQLite showed the approved guidance text in preparation memory and guidance_version=1 on pending activity `activity_f680d879f9b6`. This verifies versioned guidance handoff, not semantic compliance or educational effectiveness.

Outstanding: unexpected HTTP 409 during the first prediction transition (subsequent GET showed progress); restoration can execute unfinished work, including agent calls. Semantic evaluation identified overconfident research sufficiency in the first investigation, overly similar vocabulary transfer contexts, ambiguous causal sentence relationships, and overly strong Mentor inference about instructional effects. The classroom baseline proposal also needs separation of pre-instruction and supported responses. Multi-student shared-topic connections were not exercised live. Classroom mission approval is not persisted. No deterministic generation fallback is implemented. Post-repair regression suite and backup confirmation are pending at documentation time; the earlier 588-test suite passed in Codespaces and Cloud Shell before the repair change.
