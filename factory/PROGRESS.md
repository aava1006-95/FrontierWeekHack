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
