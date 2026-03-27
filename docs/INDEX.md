# Documentation Index

All project documentation in one place. Start here.

---

## Getting Started

| File | What it covers |
|---|---|
| [HOW_TO_RUN.md](HOW_TO_RUN.md) | How to start all servers, environment setup, prerequisites |
| [AP2_TERMINOLOGY_GUIDE.md](AP2_TERMINOLOGY_GUIDE.md) | Glossary — AP2, UCP, VI, SD-JWT, DID, mandates, L1/L2/L3 explained |
| [VALIDATION_CHECKLIST.md](VALIDATION_CHECKLIST.md) | Step-by-step checklist to verify each flow is working correctly |

---

## Understanding the Flows

| File | What it covers |
|---|---|
| [WHY_EACH_FLOW.md](WHY_EACH_FLOW.md) | **Start here.** Real-world scenario for each flow, why it exists, relevance today. Includes Flow 4 vs Flow 5 comparison. |
| [UCP_NARRATIVE.md](UCP_NARRATIVE.md) | Plain-language walkthrough of all 6 flows end-to-end |
| [FLOW_NARRATIVE.md](FLOW_NARRATIVE.md) | Detailed step-by-step narrative with wire format details and known gaps |

---

## Flow Reference Diagrams

| File | What it covers |
|---|---|
| [AGENT_FLOW_DIAGRAMS.md](AGENT_FLOW_DIAGRAMS.md) | Mermaid diagrams: Flow 1 multi-agent A2A sequence, registration flows (user/merchant/agent), VC ecosystem, cart mandate decision flowchart, DB entity relationships |
| [UCP_FLOWS.md](UCP_FLOWS.md) | Mermaid sequence diagrams for Flow 2 (UCP REST) and Flow 3 (UCP A2A) |
| [UCP_AP2_FLOW.md](UCP_AP2_FLOW.md) | Mermaid sequence diagram for Flow 4 (UCP + AP2 Immediate Mode) |

> Flow 5 (UCP + Agent Autonomous) follows the same sequence as Flow 4 at the
> Merchant/Processor level — the difference is the agent signs L3 server-side.

---

## Architecture

| File | What it covers |
|---|---|
| [AGENT_VERIFICATION_ARCHITECTURE.md](AGENT_VERIFICATION_ARCHITECTURE.md) | How agent identity verification works — DID resolution, VC chain, trust registry |
| [AGENT_WORKFLOWS_SUMMARY.md](AGENT_WORKFLOWS_SUMMARY.md) | Summary of all agent workflows and their interaction patterns |
| [AGENT_MARKETPLACE_FLOW.md](AGENT_MARKETPLACE_FLOW.md) | Agent marketplace registration and discovery flow |
| [AP2_IMPLEMENTATION_GAP_ANALYSIS.md](AP2_IMPLEMENTATION_GAP_ANALYSIS.md) | What is implemented vs what would be needed for production |

---

## Business & Strategy

| File | What it covers |
|---|---|
| [AGENTIC_COMMERCE_USECASES.md](AGENTIC_COMMERCE_USECASES.md) | Use cases for agentic commerce across verticals |
| [BUSINESS_MODEL_SUMMARY.md](BUSINESS_MODEL_SUMMARY.md) | Business model and monetisation summary |
| [CUSTOMER_SEGMENT_ANALYSIS.md](CUSTOMER_SEGMENT_ANALYSIS.md) | Target customer segments and their payment needs |
| [FRAMEWORK_USECASE_MAPPING.md](FRAMEWORK_USECASE_MAPPING.md) | Maps framework components to specific use cases |
| [TOP_3_USECASES_STRATEGY.md](TOP_3_USECASES_STRATEGY.md) | The three highest-value use cases and go-to-market strategy |
| [UNEXPLORED_DOMAIN_USECASES.md](UNEXPLORED_DOMAIN_USECASES.md) | Use cases not yet implemented — future opportunities |
| [PITCH_REVIEW_SME_PROCUREMENT.md](PITCH_REVIEW_SME_PROCUREMENT.md) | SME procurement pitch review and feedback |

---

## Implementation Notes

| File | What it covers |
|---|---|
| [UI_IMPROVEMENTS_SUMMARY.md](UI_IMPROVEMENTS_SUMMARY.md) | Frontend UI changes and improvements log |
| [SDK_EXTRACTION_SUMMARY.md](SDK_EXTRACTION_SUMMARY.md) | How the AP2 SDK was extracted from the processor codebase |
| [A2A_PRODUCTION_READINESS.md](A2A_PRODUCTION_READINESS.md) | A2A server production readiness assessment |
| [FRONTEND_AGENT_MARKETPLACE.md](FRONTEND_AGENT_MARKETPLACE.md) | Frontend agent marketplace UI documentation |

---

## Component READMEs

These stay in their respective directories as entry points for each component.

| File | Component |
|---|---|
| [../ap2_payment_processor_complete/README.md](../ap2_payment_processor_complete/README.md) | Payment Processor (:8080) |
| [../ap2_a2a_server/README.md](../ap2_a2a_server/README.md) | A2A Server (:9000) |
| [../ap2_frontend_updated/README.md](../ap2_frontend_updated/README.md) | Browser UI |
| [../ap2-sdk/README.md](../ap2-sdk/README.md) | AP2 SDK |
| [../mcp_server/README.md](../mcp_server/README.md) | MCP Server (has its own [docs/](../mcp_server/docs/)) |
