# AP2 + UCP: Cryptographically Verified AI Payments

## Slide Deck Narrative — for presentation generation

---

## Slide 1: The Problem

**Title:** Three Unsolved Problems in Online Payments

1. **No standard checkout format** — every merchant builds bespoke integrations. Stripe, PayPal, custom forms — no universal wire format.
2. **No cryptographic proof the card is real** — merchants trust what the user types. The card number is not bank-verified at the point of checkout.
3. **No way to prove an AI was authorized** — if an AI agent books a flight or buys shoes on your behalf, how does the merchant know the AI had permission? How do you dispute it if it didn't?

> Speaker note: These three problems get worse as AI agents start making purchases autonomously. Today's payment infrastructure was built for humans typing card numbers. That model breaks when the buyer is software.

---

## Slide 2: What We Built

**Title:** Two Protocols, Different Jobs, Designed to Work Together

- **UCP** (Universal Commerce Protocol) — the secure commerce substrate. Standardizes how checkout flows between buyer, merchant, and payment processor.
- **AP2** (Agent Payments Protocol) — the cryptographic consent layer. Proves who authorized what, with math, not audit logs.

**The simplest mental model:**
- UCP = the envelope (how the message is addressed and routed)
- AP2 = the contents (the signed proof of who authorized what)

Without AP2, UCP is a well-formatted checkout with no authorization proof.
Without UCP, AP2 mandates have no standard transport or session model.
Together, they solve all three problems.

> Speaker note: UCP is Google's spec (ucp.dev). AP2 builds on Google's Agent Payments Protocol. Mastercard's Verifiable Intent specification aligns with both — launched March 2026 in partnership with Google.

---

## Slide 3: UCP — The Secure Commerce Substrate

**Title:** What UCP Provides

- **Structured Sessions** — checkout follows an enforced lifecycle: created → completing → completed. The processor rejects out-of-order transitions.
- **Role Isolation** — buyer, merchant, and processor each have scoped access. The buyer cannot call merchant-only endpoints. Limits attack surface.
- **Request Integrity** — every request carries an Idempotency-Key and Request-Id. Duplicate and replayed requests are rejected.
- **Credential Presentation** — a bank-signed SD-JWT PaymentCredential is presented at completion. No card number is ever stored in the session.
- **Transport Agnostic** — the same checkout works over REST, A2A agent message bus, or any future transport. One integration, any merchant.
- **Typed Messages** — all messages use structured types (dev.ucp.checkout.create, dev.ucp.checkout.complete). Any agent that speaks UCP can participate without knowing the merchant's internal API.

> Speaker note: UCP provides transactional trust through architecture — role boundaries, state machines, scoped access. It does not provide cryptographic proof of who authorized the payment. That's AP2's job.

---

## Slide 4: AP2 — The Cryptographic Consent Layer

**Title:** What AP2 Provides

- **Decentralized Identity (DIDs)** — every participant (user, merchant, agent) has a DID. No usernames. Cryptographically verifiable.
- **Intent Mandate** — user signs what they want to buy and the maximum they'll spend. Cryptographic shopping authorization.
- **Cart Mandate** — locks specific items and price, cryptographically bound to the intent. Tamper-proof.
- **Payment Mandate** — ECDSA P-256 signed authorization for the specific charge amount.
- **Agent Delegation** — user can authorize an AI agent to act on their behalf via Verifiable Credentials. The agent holds its own key pair — it never touches the user's private key.
- **Scope Enforcement** — the agent cannot exceed the authorized amount, allowed merchants, or time window. If it tries, the system blocks it. If a dispute arises, the mandate chain proves mathematically whether the charge was within scope.

> Speaker note: AP2 answers the question "can you prove it?" Every mandate is signed with ECDSA P-256. Every signature is verifiable with the signer's public key. No database access required.

---

## Slide 5: Mastercard Verifiable Intent (VI)

**Title:** AP2 Maps to an Industry Standard

AP2's mandate chain maps directly to Mastercard's Verifiable Intent specification (launched March 2026 with Google):

| Layer | Name | Signed By | What It Proves |
|-------|------|-----------|----------------|
| L1 | PaymentCredential | Bank (issuer) | This card is real and bank-verified |
| L2 | Intent Mandate | User | "I authorize up to $X at these merchants" |
| L3a | Payment Mandate | User or AI Agent | The specific charge amount |
| L3b | Checkout Mandate | User or AI Agent | The specific product purchased |

**Two modes:**
- **Immediate Mode** — user signs all layers. Human is present, human is the signer.
- **Autonomous Mode** — user signs L2 and delegates to an AI agent (via cnf.jwk). The agent signs L3 with its own key. Proves the agent was authorized AND acted within scope.

**The key signal:** whose public key is in L2's cnf.jwk field. If it's the user's key → Immediate Mode. If it's the agent's key → Autonomous Mode (true delegation).

Any party — merchant, payment network, regulator, dispute team — can verify the full L1→L2→L3 chain offline, without access to any database.

> Speaker note: The difference between an audit log and a cryptographic proof. An audit log says "our system recorded this." A cryptographic proof says "mathematically, no one else could have produced this signature."

---

## Slide 6: Architecture

**Title:** Four Services, Clear Responsibilities

| Service | Port | Role |
|---------|------|------|
| Credential Issuer | 8082 | Bank that issues SD-JWT PaymentCredentials |
| Payment Processor | 8080 | Fraud scoring, mandate verification, payment authorization |
| Merchant Server | 8081 | Product catalog, UCP checkout sessions |
| A2A Server | 9000 | Agent-to-agent message routing |

**Frontend:** Builds and signs mandates in-browser using Web Crypto API (ECDSA P-256). Private keys never leave the client.

**Payment Gateway:** Global Payments staging API — same gateway that processes real transactions. Authorization codes are real.

**AI:** Google Gemini for intent interpretation and product selection in autonomous flows.

> Speaker note: All four services start with a single start.bat command. The frontend is a self-contained HTML/JS application — no build step, no framework.

---

## Slide 7: Live Demo — Three Flows

**Title:** What We Demonstrate

Three flows, each building on the last:

### Flow 2 — Pure UCP (the baseline)
Standard human checkout. No AI, no agent delegation.
Shows UCP's trust properties in action:
- Request integrity (Idempotency-Key + Request-Id)
- Role isolation (Buyer → Merchant → Processor)
- Session lifecycle enforcement
- SD-JWT credential presentation (no card number transmitted)
- Fraud scoring
- Real payment authorization via Global Payments

**What it proves:** UCP works as a universal checkout format.

### Flow 1 — Pure AP2 (the consent layer)
AI agent does everything. User types seven words ("running shoes under $100").
The agent interprets intent, searches products, compares options, selects the best match, signs mandates, and completes the purchase.
Every step backed by AP2's mandate chain — intent mandate, cart mandate, payment mandate — all signed with ECDSA P-256.

**What it proves:** AI payments can be cryptographically auditable, not just fast.

### Flow 5 — UCP + Agent + Mastercard VI (the full picture)
User delegates to an AI agent by embedding the agent's public key in L2 (cnf.jwk — true cryptographic delegation).
The agent autonomously browses the live UCP product catalog, selects a product using Gemini AI, and signs L3a + L3b with its own ECDSA private key.
Full L1→L2→L3 chain verified. Global Payments authorizes.

**What it proves:** The three questions regulators need answered — Did a real person consent? Was the AI authorized? Is this the exact purchase they agreed to? — all answered with cryptographic proof.

> Speaker note: Demo order is Flow 2 → Flow 1 → Flow 5. Each flow adds one concept. By Flow 5, the audience has seen UCP (the substrate), AP2 (the consent layer), and Mastercard VI (the portable proof format) — all working together.

---

## Slide 8: Trust Properties Summary

**Title:** What Each Protocol Contributes

| Trust Property | UCP | AP2 | Mastercard VI |
|---------------|-----|-----|---------------|
| Standard checkout format | ✅ | | |
| Session lifecycle enforcement | ✅ | | |
| Role isolation (buyer/merchant/processor) | ✅ | | |
| Request replay prevention | ✅ | | |
| Credential presentation (no card exposure) | ✅ | | |
| Transport agnostic (REST, A2A, any) | ✅ | | |
| Decentralized identity (DIDs) | | ✅ | |
| Signed intent authorization | | ✅ | |
| Cart + payment mandate chain | | ✅ | |
| Agent delegation via Verifiable Credentials | | ✅ | |
| Scope enforcement | | ✅ | |
| Portable L1→L2→L3 proof format | | | ✅ |
| Offline verification by any party | | | ✅ |
| Immediate + Autonomous modes | | | ✅ |

> Speaker note: UCP prevents tampering through architecture. AP2 prevents it through cryptography. Mastercard VI makes the proof portable and ecosystem-wide.

---

## Slide 9: Production Path

**Title:** POC to Production

**Already production-grade:**
- ✅ ECDSA P-256 signatures — same algorithm used in production payment systems
- ✅ SD-JWT credentials with selective disclosure — W3C / IETF standard
- ✅ DID-based identity — W3C standard
- ✅ Global Payments staging gateway — same gateway as production
- ✅ UCP session model — spec-compliant with ucp.dev
- ✅ Web Crypto API for in-browser signing — no key extraction

**Needs production hardening:**
- 🔄 In-memory storage → managed database (AWS / Azure / GCP)
- 🔄 Mock bank credential issuer → real bank integration
- 🔄 Single-node services → distributed deployment with load balancing
- 🔄 Demo fraud scoring → ML-based fraud model
- 🔄 Test card → real card network integration

> Speaker note: The cryptography, the protocol compliance, and the payment gateway integration are production code. The infrastructure around it (storage, scaling, bank integration) is what needs hardening.

---

## Slide 10: Why This Matters Now

**Title:** The Window

- Mastercard launched the Verifiable Intent spec in March 2026 with Google
- Every payment network will need to distinguish "agent-initiated" from "human-initiated" transactions — for fraud scoring, liability, regulation, and dispute resolution
- AI agents are already making purchases (Alexa, Google Assistant, ChatGPT plugins) — but none of them can cryptographically prove authorization today
- The infrastructure to verify AI-initiated payments does not exist yet at the payment processor level

**We built it.**

UCP — one checkout format, any merchant, any agent.
AP2 — cryptographic proof of who did what, at every step.
Mastercard VI — the portable proof that any party can verify.

> Speaker note: The question is not whether this infrastructure is needed. The question is who builds it first.
