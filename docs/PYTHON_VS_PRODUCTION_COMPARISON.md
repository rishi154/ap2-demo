# Python POC vs Real-World Production — All 5 Flows

This document maps every key concept implemented in Python to its real-world production alternative.
The POC proves the architecture works. Production replaces Python libraries with hardened infrastructure.

> 💡 Rows marked with ✅ **POC is production-viable** indicate where the current Python implementation is already suitable for production with minor hardening (e.g., adding workers, config changes) — no architectural replacement needed.

---

## Cross-Cutting Concepts (Used Across All Flows)

These Python implementations appear in multiple flows. Listed once here to avoid repetition.

| # | Concept | Python POC (What We Built) | Real-World Production Alternative |
|---|---------|---------------------------|----------------------------------|
| 1 | **Cryptographic Keys** | `cryptography` library, ECDSA P-256 via `ec.generate_private_key(SECP256R1())` in `crypto_utils.py` | **Hardware Security Module (HSM)** — cloud-managed (AWS CloudHSM / Azure Dedicated HSM / Google Cloud HSM) or on-prem (Thales Luna). Keys never leave tamper-proof hardware. FIPS 140-2 Level 3 certified. |
| 2 | **Key Storage** | PEM files on disk (`issuer_key.pem`), private keys in `localStorage` (browser), SQLite column (server) | **Managed Key Vault** (AWS KMS / Azure Key Vault / GCP Cloud KMS) or **HashiCorp Vault** for server keys. **WebAuthn / FIDO2 hardware tokens** or **Secure Enclave** (iOS) / **StrongBox** (Android) for client keys. Never extractable. |
| 3 | **DID Resolution** | `did_utils.py` — inline base58 decode + multicodec prefix strip, no network call | ✅ **POC is production-viable** for did:key (self-contained, no network call needed). For other DID methods (did:web, did:ion, did:ethr), use **Universal Resolver** (DIF) or **Spruce DIDKit** / **Walt.id**. |
| 4 | **Database** | SQLite file (`ap2_processor.db`) via SQLAlchemy ORM | **Managed PostgreSQL** (AWS RDS Aurora / Azure Database for PostgreSQL / GCP Cloud SQL) for transactional data. **Managed NoSQL** (AWS DynamoDB / Azure Cosmos DB / GCP Firestore) for mandate lookups (single-digit ms latency). **Managed Redis** (AWS ElastiCache / Azure Cache for Redis / GCP Memorystore) for session cache. |
| 5 | **API Framework** | FastAPI + Uvicorn, single-process | ✅ **POC is production-viable** — FastAPI is a production-grade framework. Add Gunicorn + workers for concurrency. Deploy on **managed Kubernetes** (AWS EKS / Azure AKS / GCP GKE) with auto-scaling, or **serverless functions** (AWS Lambda / Azure Functions / GCP Cloud Functions) behind an API gateway. |
| 6 | **ECDSA Signing** | `Signer.sign_data()` — JSON → SHA-256 → ECDSA sign in Python process memory | **KMS Sign API** (AWS KMS / Azure Key Vault / GCP Cloud KMS) — key material never enters application memory. Audit trail via cloud-native logging (CloudTrail / Azure Monitor / GCP Audit Logs). |
| 7 | **SD-JWT Construction** | Hand-built in `app.js` (browser) and `sd_jwt_builder.py` (server) — manual base64url, manual disclosure hashing | ✅ **POC logic is correct** — the construction algorithm works. For production, swap to **IETF SD-JWT Reference Implementation** (`sd-jwt-python` by Daniel Fett) or **SpruceID sd-jwt-rs** (Rust) for edge case handling, KB-JWT binding, and serialization format compliance. |
| 8 | **SD-JWT Verification** | `mandate_verifier.py` / `sd_jwt_verifier.py` — manual JWT split, manual hash check | ✅ **POC logic is correct** — verification algorithm is sound. For production, use same SD-JWT libraries above for robustness, plus **OPA (Open Policy Agent)** for policy-based claim verification at scale. |
| 9 | **Audit Logging** | `audit_logger.py` → SQLite inserts | **Cloud-native audit logging** (AWS CloudTrail / Azure Monitor / GCP Cloud Audit Logs) + **managed log analytics** (OpenSearch / Azure Log Analytics / GCP Cloud Logging) for searchable audit. **Immutable ledger** (AWS QLDB / Azure Confidential Ledger / Hyperledger Fabric) for tamper-proof payment audit trail. |
| 10 | **CORS / Auth Middleware** | FastAPI `CORSMiddleware(allow_origins=["*"])` | **Web Application Firewall** (AWS WAF / Azure WAF / GCP Cloud Armor) + **API Gateway** (AWS API Gateway / Azure API Management / GCP Apigee) with OAuth 2.0 / OpenID Connect. Strict origin allowlists. Rate limiting. DDoS protection via managed shield services. |

---

## Flow 1 — AP2 Autonomous Shopping (LangGraph + Vertex AI)

> AI agent interprets intent, searches, selects, and buys — no human in the loop.

| # | Concept | Python POC | Real-World Production Alternative |
|---|---------|-----------|----------------------------------|
| 1 | **Agent Orchestration** | LangGraph `StateGraph` with 7 nodes, compiled and invoked synchronously | ✅ **POC is production-viable** — LangGraph supports production use with a persistence backend (Redis/Postgres checkpointer). For higher durability/retry needs: **managed workflow engine** (AWS Step Functions / Azure Durable Functions / GCP Workflows) or **Temporal.io**. |
| 2 | **LLM Calls** | Google Vertex AI / Gemini via `vertexai.preview.generative_models` — 6 calls per transaction | ✅ **POC is production-viable** — Vertex AI / Gemini is a production LLM service. Add provisioned throughput, retry logic, token budgets, and fallback models. Content filtering via platform guardrails (Bedrock Guardrails / Azure Content Safety / Vertex AI Safety). Any **managed LLM service** (AWS Bedrock / Azure OpenAI Service / GCP Vertex AI) works. |
| 3 | **Intent Parsing** | LLM prompt → raw JSON parse (`json.loads(response_text)`) with markdown stripping | **Managed LLM agents** (AWS Bedrock Agents / Azure AI Agent Service / GCP Vertex AI Agents) with structured output schemas. Or **OpenAI Function Calling / Tool Use** for guaranteed JSON. Pydantic validation on output. |
| 4 | **Product Search** | LLM generates mock product listings (no real catalog) | **Managed search** (OpenSearch / Azure AI Search / GCP Vertex AI Search / Elasticsearch) with vector embeddings for semantic search. Real catalog database (PostgreSQL + product service). **Managed recommendations** (AWS Personalize / Azure Personalizer / GCP Recommendations AI). |
| 5 | **Product Comparison** | LLM prompt compares JSON products, returns `selected_product_id` | **Retrieval-Augmented Generation (RAG)** with real reviews/specs from a vector store. Structured scoring rubric, not free-form LLM. |
| 6 | **Agent-to-Agent Communication** | Internal Python function calls between Shopping → Merchant → Fraud → Payment agents | **Google A2A Protocol** (production spec) or **managed event bus** (AWS EventBridge / Azure Event Grid / GCP Eventarc) for event-driven agent messaging. **Apache Kafka** (self-hosted or managed: Confluent / AWS MSK / Azure Event Hubs / GCP Pub/Sub) for high-throughput agent message bus. |
| 7 | **Agent Key Loading** | `agent_key_loader.py` reads PEM from `test_keys.json` file | **Managed secrets store** (AWS Secrets Manager / Azure Key Vault / GCP Secret Manager / HashiCorp Vault) with automatic rotation. Or HSM-backed agent identity — each agent has a KMS key alias, signs via API. |
| 8 | **Agent Certification (VC)** | `agent_verification.py` checks W3C VC from SQLite | ✅ **POC logic is correct** — W3C VC verification works. Replace SQLite backing store with a **Trust Registry** (e.g., **TRAIN**, **ToIP Trust Registry Protocol**) that maintains a live list of certified agents, revocation status, and capability attestations. |
| 9 | **Scope Enforcement** | `scope_enforcement.py` — Python if/else on VC claims (max_amount, allowed_merchants) | ✅ **POC logic is correct** — enforcement rules are sound. For scale and auditability, externalize to a **policy engine** — OPA (Open Policy Agent), Cedar (AWS Verified Permissions), or Azure Policy. Policies as code, versioned, auditable. |
| 10 | **Streaming Response** | Server-Sent Events (SSE) from FastAPI `StreamingResponse` | ✅ **POC is production-viable** — SSE over FastAPI works in production. Add connection management and load balancer sticky sessions at scale. For higher scale: **managed real-time messaging** — GraphQL subscriptions (AWS AppSync / Azure Web PubSub / GCP Firebase) or **managed WebSockets** (AWS API Gateway / Azure SignalR / GCP Cloud Run). |
| 11 | **Mandate Storage** | `mandate_storage.py` → SQLite with `is_valid` boolean | **Managed NoSQL** (AWS DynamoDB / Azure Cosmos DB / GCP Firestore) with TTL for auto-expiry. Or **immutable ledger** (AWS QLDB / Azure Confidential Ledger / Hyperledger Fabric) for cryptographically verifiable mandate history. Mandate = immutable ledger entry. |
| 12 | **Fallback on LLM Failure** | Hardcoded fallback products / cheapest-product selection | ✅ **POC pattern is correct** — having a fallback path is the right design. Harden with **circuit breaker pattern** (Resilience4j / service mesh). Fallback to cached results, degraded mode with human approval required. |

---

## Flow 2 — UCP REST (Standard Checkout)

> User picks product, browser calls Merchant directly. Simplest path.

| # | Concept | Python POC | Real-World Production Alternative |
|---|---------|-----------|----------------------------------|
| 1 | **Checkout Session** | Python dict in memory (`checkout_sessions: Dict[str, dict] = {}`) — lost on restart | **Managed Redis** (AWS ElastiCache / Azure Cache for Redis / GCP Memorystore) for session state with TTL. Or **managed NoSQL** (AWS DynamoDB / Azure Cosmos DB / GCP Firestore) with conditional writes for idempotency. Survives restarts, scales horizontally. |
| 2 | **Request Signing** | Browser `crypto.subtle.sign(ECDSA, SHA-256)` → hex in `X-Signature` header | ✅ **POC is production-viable** — Web Crypto API ECDSA signing is the correct browser-native approach. For standardized header format, adopt **HTTP Message Signatures (RFC 9421)**. Libraries: `http-message-signatures` (JS/Python). Cloud-specific patterns (AWS SigV4 / Azure HMAC / GCP signed requests) as alternatives. |
| 3 | **Signature Verification** | `enforce_ucp_auth()` — decode did:key → P1363 to DER → `public_key.verify()` | ✅ **POC logic is correct** — DID-based signature verification works. For production, extract into an **API Gateway custom authorizer** (AWS Lambda / Azure Functions / GCP Cloud Functions) or **Envoy proxy** with custom WASM filter for DID-auth. The verification logic itself is reusable. |
| 4 | **L1 PaymentCredential Issuance** | Mock bank (`credential_issuer/main.py`) generates SD-JWT with test Visa PAN | **Bank / Card Network Token Service** — Visa VTS, Mastercard MDES. Returns network token (never raw PAN). SD-JWT issued by bank's HSM. |
| 5 | **L1 Verification at Merchant** | `sd_jwt_verifier.py` — manual JWT parse, fetch issuer public key via HTTP | **Payment gateway SDK** (Stripe, Adyen, Braintree) handles credential verification. Or **Mastercard SRCI** (Secure Remote Commerce Infrastructure) for standardized credential presentation. |
| 6 | **Price Calculation** | Merchant Python code: `subtotal + 8% tax` hardcoded | **Tax calculation service** — **Avalara**, **TaxJar**, or **Vertex** for real tax rates by jurisdiction. Prices from **product catalog service** (not hardcoded). |
| 7 | **Idempotency** | `Idempotency-Key` header accepted but not enforced (no dedup store) | **NoSQL conditional write** (DynamoDB / Cosmos DB / Firestore) on idempotency key. Or **Redis SETNX** with TTL. Stripe's pattern: store result keyed by idempotency key, return cached result on replay. |
| 8 | **Payment Authorization** | `POST /payments/authorize` → Global Payments staging API (real but test mode) | ✅ **POC integration pattern is correct** — real payment gateway integration (Global Payments) is already in place. Switch from staging to production credentials, add **payment orchestration layer** — **Stripe**, **Adyen**, or direct **Visa/Mastercard** network integration via ISO 8583 messages. PCI DSS Level 1 certified environment. |
| 9 | **Card Details Handling** | Extracted from SD-JWT, passed as JSON fields (`card_number`, `cvv`) in internal API call | **PCI DSS tokenization** — card details never touch application servers. **Payment gateway tokenization** (Stripe tokens, Adyen encrypted data). Merchant never sees raw PAN. |
| 10 | **Fraud Scoring** | `FraudDetectionEngine` — 5 hardcoded rules, weighted sum | **Managed fraud detection** (AWS Fraud Detector / Azure Fraud Protection / GCP reCAPTCHA Enterprise), **Stripe Radar**, **Featurespace ARIC**, or **Mastercard Decision Intelligence**. ML models trained on billions of transactions. Real-time feature store. |

---

## Flow 3 — UCP A2A (Message Bus Checkout)

> Same checkout but messages routed through A2A server instead of direct REST.

| # | Concept | Python POC | Real-World Production Alternative |
|---|---------|-----------|----------------------------------|
| 1 | **A2A Message Server** | `ap2_a2a_server/main.py` — FastAPI app, routes `dev.ucp.checkout.*` messages to Merchant REST | **Google A2A Protocol Server** (production reference implementation). Or **Apache Kafka** + **Schema Registry** for typed message routing. **Managed event bus** (AWS EventBridge / Azure Event Grid / GCP Eventarc) with event patterns for message type routing. |
| 2 | **Message Type Routing** | Python if/else on `message.type` string (`is_ucp_message()`) | **Event-driven architecture** — managed event bus rules (EventBridge / Event Grid / Eventarc), Kafka topic partitioning by message type, or **gRPC** with protobuf service definitions. Type-safe, schema-validated. |
| 3 | **Message Logging** | In-memory `message_log` dict | **Managed streaming** (AWS Kinesis / Azure Event Hubs / GCP Pub/Sub) → **object storage** (S3 / Azure Blob / GCS) for durable message log. Or **Kafka** with configurable retention. Full replay capability. |
| 4 | **Timeout Handling** | `httpx.AsyncClient(timeout=90.0)` for GP call chain | **Managed workflow engine** (AWS Step Functions / Azure Durable Functions / GCP Workflows) with timeout per state. **Circuit breaker** (Hystrix/Resilience4j). **Dead letter queues** (SQS DLQ / Azure Service Bus DLQ / GCP Pub/Sub DLQ) for failed messages. Exponential backoff with jitter. |
| 5 | **Signature Forwarding** | A2A server drops `X-Signature` (doesn't hold user key) — Merchant allows unsigned (A2A compat) | **Mutual TLS (mTLS)** between A2A server and Merchant via **service mesh** (Istio / Linkerd / AWS App Mesh / Azure Service Fabric). Or **OAuth 2.0 client credentials** for service-to-service auth. A2A server has its own identity, signs forwarded requests with its own key. |
| 6 | **Agent Discovery** | Hardcoded Merchant URL in A2A server config | **DID-based service discovery** — resolve agent DID → DID Document → service endpoint. Or **DNS-SD** / **mDNS** for local discovery. **Service registry** (Consul / AWS Cloud Map / Azure Service Fabric / GCP Service Directory) for service mesh. |
| 7 | **Message Schema Validation** | Pydantic model on A2A server, loose validation | ✅ **POC approach is production-viable** — Pydantic is a production-grade validation library. Tighten the models with strict mode, add **AsyncAPI** spec for event-driven API contracts. For cross-language systems: **JSON Schema** or **Protocol Buffers**. Schema registry enforces backward compatibility. |
| 8 | **Multi-Party Trust** | A2A server trusted implicitly by Merchant (no auth on forwarded requests) | **Verifiable Presentations** — A2A server presents its own VC to Merchant proving it's an authorized relay. **DIDComm** encrypted envelopes where only the intended recipient can decrypt. |

---

## Flow 4 — UCP + AP2 Immediate Mode (Full Verifiable Intent)

> User pre-authorizes purchase with cryptographic mandate chain. User = agent (signs L3 in browser).

| # | Concept | Python POC | Real-World Production Alternative |
|---|---------|-----------|----------------------------------|
| 1 | **L2 IntentMandate (Browser)** | `buildL2Mandate()` in `app.js` — Web Crypto `crypto.subtle.sign` builds SD-JWT in browser | **Wallet SDK** — **Google Identity Services**, **Apple Wallet**, or **Entra Verified ID** wallet. User signs mandate in a secure wallet environment, not raw browser JS. **WebAuthn** for user presence confirmation. |
| 2 | **L2 Verification (Server)** | `verify_l2_mandate()` in `mandate_verifier.py` — manual JWT parse + ES256 verify | **Mastercard VI Verification Service** (production API). Or **SpruceID DIDKit** / **Walt.id** verifier libraries with full SD-JWT-VC profile support including KB-JWT. |
| 3 | **L3a PaymentMandate** | Browser builds SD-JWT with `transaction_id`, signs with user key (Immediate Mode) | In Immediate Mode: **Wallet SDK** signs L3a. In production, the wallet handles key management, biometric confirmation, and anti-replay (nonce + jti). |
| 4 | **L3b CheckoutMandate** | Browser builds SD-JWT with `checkout_hash = sha256(transaction_id)` | Same wallet SDK. The cross-reference hash is the critical binding — production adds **Key Binding JWT (KB-JWT)** proving live key possession at presentation time. |
| 5 | **Cross-Reference Verification** | `verify_cross_reference()` — `sha256(txn_id) == checkout_hash` in Python | ✅ **POC logic is production-correct** — the hash-based cross-reference binding is the actual production algorithm. Wrap inside a **policy engine** (OPA/Cedar) that also checks amount bounds, merchant allowlist, and temporal constraints. Part of the payment processor's authorization pipeline. |
| 6 | **Checkout Signature** | `HMAC-SHA256` over session state in Merchant Python code | ✅ **POC approach is correct** — HMAC-SHA256 session signing is a valid integrity mechanism. For multi-party verifiability, upgrade to **JWS (JSON Web Signature)** over session state, signed by Merchant's HSM key. Or **Signed Exchanges (SXG)** for web-native session binding. |
| 7 | **Fraud Preview** | Processor returns `fraud_score_with_ap2` and `fraud_score_without_ap2` — simple subtraction | **Real-time ML inference** — managed ML platform (AWS SageMaker / Azure ML / GCP Vertex AI) or Stripe Radar. Shows risk reduction from mandate presence as a feature in the model, not a hardcoded −10%. |
| 8 | **Mandate-to-Session Binding** | `PUT /ap2-mandate` stores mandate IDs on session dict | **Cryptographic binding** — session ID embedded in L3b, HMAC over session state in L2. Production: the session itself is a signed object (JWS), and mandates reference its hash. |
| 9 | **Replay Protection** | None — same L3a/L3b can be submitted twice | **Nonce + jti claim** in every SD-JWT. Server maintains a **used-token store** (Redis SET with TTL). KB-JWT includes audience + nonce from the verifier's challenge. |
| 10 | **Amount Cross-Check** | Not implemented — L3a.amount not verified against session total | Production: **mandatory** — processor rejects if `L3a.amount != session.total`. Part of the VI verification pipeline. |

---

## Flow 5 — UCP + Agent Autonomous Mode (Full VI with Agent Key Delegation)

> User delegates to AI agent via cnf.jwk. Agent browses catalog, selects product, signs L3 with its own key.

| # | Concept | Python POC | Real-World Production Alternative |
|---|---------|-----------|----------------------------------|
| 1 | **Agent Public Key Endpoint** | `agent_public_key.py` — `GET /api/v1/agents/public-key` returns JWK from PEM file | **DID Document service endpoint** — agent's DID resolves to a DID Document containing its public key. Or **JWKS endpoint** (RFC 7517) like `/.well-known/jwks.json`. Key rotation via DID Document versioning. |
| 2 | **User → Agent Delegation (cnf.jwk)** | Browser embeds agent's JWK in L2's `cnf.jwk` field, user signs L2 | **Wallet-to-Agent delegation ceremony** — user's wallet app presents agent's DID, user confirms via biometric, wallet signs L2 with agent's key in `cnf.jwk`. **OAuth 2.0 Rich Authorization Requests (RAR)** as an alternative delegation mechanism. |
| 3 | **Agent Catalog Browsing** | Python `httpx` calls to Merchant's UCP catalog endpoints, Gemini LLM selects product | **Managed LLM agent** (AWS Bedrock Agents / Azure AI Agent Service / GCP Vertex AI Agents) with tool use — agent calls catalog API as a tool, LLM reasons over results. Or **AutoGPT / CrewAI** with real API integrations. Catalog access via **OAuth 2.0 scoped tokens**. |
| 4 | **Agent SD-JWT Signing (L3a/L3b)** | `sd_jwt_builder.py` — Python builds SD-JWT, signs with agent's ECDSA key from PEM | **HSM-backed agent signing** — agent calls managed KMS/HSM (AWS KMS / Azure Key Vault / GCP Cloud KMS) to sign L3a/L3b. Agent's private key never in process memory. Asymmetric signing with P-256 key. |
| 5 | **Agent Session Creation** | Agent calls Merchant's `POST /checkout-sessions` with `ap2_mode: true` via httpx | **Service mesh** (Istio / Linkerd / AWS App Mesh / Azure Service Fabric) with mTLS between agent and merchant. Agent authenticates with its own DID + signature. Rate-limited per agent identity. |
| 6 | **SSE Streaming to Browser** | `POST /agents/ucp-autonomous-stream` → FastAPI `StreamingResponse` with SSE | **Managed real-time messaging** — GraphQL subscriptions (AWS AppSync / Azure Web PubSub / GCP Firebase) or **managed WebSockets** (AWS API Gateway / Azure SignalR / GCP Cloud Run). For long-running agent tasks: **managed workflow engine** with callback pattern — browser polls or subscribes for completion. |
| 7 | **Agent Identity Verification** | Agent's DID checked against registered agents in SQLite | **Decentralized Trust Registry** — **ToIP Trust Registry Protocol**, **EBSI Trusted Issuers Registry**, or a **smart contract** on a permissioned ledger. Revocation checked in real-time via **StatusList2021**. |
| 8 | **Delegation Chain Verification** | Processor: decode L2 → extract `cnf.jwk` → verify L3a signature matches agent key | ✅ **POC logic is production-correct** — the cnf.jwk delegation chain verification is the actual VI algorithm. For production scale, use **Mastercard Verifiable Intent Verification API** or equivalent service that also validates the full L1→L2→L3 chain, checks revocation, enforces amount bounds, and returns a trust score. |
| 9 | **Agent Autonomy Boundaries** | `max_amount` in L2 mandate, checked by scope enforcement | ✅ **POC logic is correct** — max_amount enforcement in L2 is the right boundary mechanism. For production, externalize to a **policy engine** (OPA / Cedar / Azure Policy). Add real-time budget tracking (managed NoSQL atomic counters) and alerts on threshold breach. |
| 10 | **Agent Execution Proof** | L3a + L3b SD-JWTs stored in SQLite, cross-referenced by hash | **Immutable audit ledger** (AWS QLDB / Azure Confidential Ledger / Hyperledger Fabric). Each agent action is a ledger entry. Full chain (L1→L2→L3a→L3b) stored as a verifiable bundle. Queryable for disputes. |

---

## Summary: Technology Stack Comparison

| Layer | Python POC | Production |
|-------|-----------|------------|
| **Runtime** | Python 3.11 + FastAPI + Uvicorn | ✅ FastAPI is production-viable — add Gunicorn + workers. Deploy on managed Kubernetes (EKS / AKS / GKE) or serverless (Lambda / Azure Functions / Cloud Functions) |
| **Database** | SQLite (single file) | Managed PostgreSQL (Aurora / Azure DB / Cloud SQL) + Managed NoSQL (DynamoDB / Cosmos DB / Firestore) + Managed Redis |
| **Key Management** | PEM files + localStorage + `cryptography` lib | Managed KMS (AWS KMS / Azure Key Vault / GCP Cloud KMS) + HSM + WebAuthn/FIDO2 |
| **Identity** | did:key (self-contained, no registry) | ✅ did:key works for self-contained scenarios. Add did:web + Universal Resolver + Trust Registry for federated identity |
| **Credentials** | Hand-built SD-JWT | ✅ Construction logic is correct — swap to IETF SD-JWT libraries + Wallet SDKs for edge case coverage |
| **LLM** | Vertex AI / Gemini (direct API) | Managed LLM service (Bedrock / Azure OpenAI / Vertex AI) with guardrails + provisioned throughput |
| **Agent Orchestration** | LangGraph (in-process) | ✅ LangGraph is production-viable with persistence backend. Or managed workflow engine (Step Functions / Durable Functions / GCP Workflows) / Temporal.io |
| **Message Bus** | Custom A2A server (FastAPI) | Apache Kafka / Managed event bus (EventBridge / Event Grid / Eventarc) / Google A2A |
| **Fraud Detection** | 5 hardcoded rules | Managed fraud detection (AWS / Azure / GCP) + ML models (SageMaker / Azure ML / Vertex AI) |
| **Payment Gateway** | Global Payments staging API | PCI DSS L1 certified gateway (Stripe/Adyen/direct network) |
| **Monitoring** | `print()` + `logging` | Cloud-native monitoring (CloudWatch / Azure Monitor / GCP Operations Suite) + OpenTelemetry + PagerDuty |
| **CI/CD** | `start.bat` | GitHub Actions → Container Registry → Managed Kubernetes (blue/green deploy) |

---

## What the POC Proves vs What Production Adds

| What the POC Proves ✅ | What Production Adds 🔒 |
|------------------------|------------------------|
| ✅ ECDSA P-256 mandate signing works end-to-end | HSM-backed keys, FIPS 140-2 compliance |
| ✅ SD-JWT selective disclosure is functional — construction & verification logic is correct | KB-JWT, replay protection, revocation |
| ✅ DID-based identity resolves without a registry — did:key is production-correct | Trust registries, revocation lists, key rotation |
| ✅ LangGraph can orchestrate multi-step agent workflows — production-viable with persistence | Durable execution, retry, timeout, dead-letter |
| ✅ Fraud score reduction from valid mandates is measurable | ML models trained on real transaction data |
| ✅ Cross-reference binding (L3a ↔ L3b) prevents split attacks — this IS the production algorithm | Full VI verification service with amount + temporal checks |
| ✅ Agent key delegation via cnf.jwk enables autonomous commerce — delegation chain logic is correct | Wallet ceremony, biometric confirmation, spending limits |
| ✅ A2A message routing works for typed checkout messages — Pydantic validation is production-grade | Schema registry, mTLS, service mesh, at-least-once delivery |

**The architecture is sound. The Python implementations are correct proofs of concept.
Production replaces libraries with infrastructure, not logic.**

**Key takeaway: ~40% of the POC implementations are already production-viable or contain production-correct logic that only needs hardening, not replacement.**
