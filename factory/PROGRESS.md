# FrontierWeekHack - Factory Scenario

## Challenge 0 - Setup Completed

- [x] Azure subscription configured
- [x] Resource providers registered
- [x] Microsoft Foundry infrastructure deployed
- [x] Foundry project created
- [x] Foundry User role assigned
- [x] AI model deployed
- [x] Model playground tested
- [x] Application Insights configured

## Deployment Configuration

- Region: North Central US
- Model: gpt-5-mini
- Model version: 2025-08-07
- Deployment type: Global Standard

## Challenges Resolved

- University Azure CLI authentication restrictions
- Azure region deployment restrictions
- Missing resource provider registration
- GPT-5.4 insufficient quota
- Foundry User permissions

## Next Step

Challenge 1 - Build AI Agents

## Challenge 1 - Build AI Agents Completed

- [x] Created Anomaly Detection Agent
- [x] Created Fault Diagnosis Agent
- [x] Tested agents using factory sensor data
- [x] Executed the check_thresholds function tool
- [x] Verified agent responses and recommendations

### Technical Implementation

- Model: GPT-5-mini
- SDK: Azure AI Projects SDK
- Tool: check_thresholds()
- Data source: sensor_data.json
- Authentication: DefaultAzureCredential
- Environment: Azure Cloud Shell

### Concepts Learned

- Differences between LLMs and AI agents
- System prompts and prompt engineering
- Function calling and tool definitions
- Agentic tool-calling loops
- Data grounding
- Sequential multi-agent orchestration
- Vector databases and RAG concepts

### Next Step

Challenge 2 - Monitor AI Agents

## Challenge 2 - Monitor AI Agents Completed

- [x] Verified Application Insights connection
- [x] Enabled GenAI tracing
- [x] Successfully ran monitor.py
- [x] Inspected agent traces in Microsoft Foundry
- [x] Explored Application Insights dashboard
- [x] Reviewed agent invocations and token consumption
- [x] Inspected latency and error metrics
- [x] Verified tracing-test-agent execution

### Technical Concepts Learned

- AI observability
- OpenTelemetry instrumentation
- Distributed tracing
- Traces and spans
- Agent invocation metrics
- Input and output token consumption
- Latency and performance monitoring
- Error tracking
- Monitoring vs. evaluation

### Observed Monitoring Results

| Agent | Invocations | Tokens | Errors |
|---|---:|---:|---:|
| Anomaly Detection Agent | 4 | 8460 | 0 |
| Fault Diagnosis Agent | 2 | 5510 | 0 |
| Tracing Test Agent | 2 | 2250 | 0 |

All three agents showed zero recorded errors
in the observed monitoring period.

### Technologies Used

- Microsoft Foundry
- Azure Application Insights
- Azure Monitor
- Log Analytics
- OpenTelemetry
- GPT-5-mini

### Next Step

Challenge 3 - Evaluate AI Agents

## Challenge 3 - Evaluate AI Agents Completed

- [x] Uploaded evaluation dataset with 10 test cases
- [x] Configured Coherence and Fluency evaluators
- [x] Investigated initial N/A evaluation scores
- [x] Identified missing function tool execution
- [x] Improved agent system instructions
- [x] Validated agent responses in Foundry Playground
- [x] Successfully completed the evaluation

### Evaluation Results

| Metric | Result |
|---|---:|
| Coherence | 100% |
| Fluency | 100% |

### Problem Solving

Initial evaluations returned N/A because the agent
requested the check_thresholds function, which the
portal evaluation could not execute locally.

Resolved this by updating the agent instructions
to analyze sensor readings and thresholds directly
when sufficient data is provided, while retaining
function calling for other requests.

### Technical Concepts Learned

- LLM-as-a-judge evaluation
- Evaluation datasets and ground truth
- Coherence and fluency metrics
- Aggregate metrics and per-row analysis
- Evaluation failure debugging
- Agent versioning
- Prompt optimization
- Monitoring versus evaluation

### Limitations

Coherence and fluency measure response quality,
not necessarily factual accuracy or tool execution.
Full end-to-end tool evaluation remains separate.

### Next Step

Challenge 4 - Production Workflow and Multi-Agent
Orchestration

## Challenge 3 - Evaluation Results Confirmed

- [x] Completed evaluation using 10 test cases
- [x] Diagnosed initial N/A evaluation results
- [x] Resolved unnecessary function tool calls
- [x] Optimized agent system instructions
- [x] Verified responses in Foundry Playground

### Final Evaluation Results

- Coherence: 100%
- Fluency: 100%

### Root Cause and Resolution

The original agent requested a local Python function
that the Foundry evaluation portal could not execute.

Updated the system prompt to conditionally call tools
only when necessary information is missing.

Challenge 3 successfully completed.

## Challenge 4 - Production Workflow Completed

- [x] Executed the Python multi-agent workflow
- [x] Reused persistent Microsoft Foundry agents
- [x] Orchestrated anomaly detection and fault diagnosis
- [x] Generated a consolidated factory health report
- [x] Created a visual workflow in Microsoft Foundry
- [x] Connected both agents in a sequential workflow
- [x] Successfully tested the workflow in Playground

### Workflow Architecture

Start
  -> Anomaly Detection Agent
  -> Fault Diagnosis Agent
  -> End

### Technical Concepts Learned

- Multi-agent orchestration
- Sequential agent workflows
- Persistent hosted agents
- Visual workflow design
- SDK-based orchestration
- Agent reusability and versioning
- Production deployment patterns
- End-to-end agent testing

### Technologies Used

- Microsoft Foundry
- Azure AI Projects SDK
- GPT-5-mini
- Python
- Application Insights
- OpenTelemetry
- GitHub
- Azure Cloud Shell

## Hackathon Completion

- [x] Challenge 0 - Setup
- [x] Challenge 1 - Build AI Agents
- [x] Challenge 2 - Monitor AI Agents
- [x] Challenge 3 - Evaluate AI Agents
- [x] Challenge 4 - Production Workflow

All five challenges completed.

Evaluation results:
- Coherence: 100%
- Fluency: 100%

Successfully built, monitored, evaluated, and
orchestrated a multi-agent AI system for factory
predictive maintenance using Microsoft Foundry.

