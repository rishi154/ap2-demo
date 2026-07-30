# AP2/UCP Stack: Demo → Standards-Grade Gap Plan

**Context.** The stack now runs a full agentic-checkout flow end-to-end (verified live:
register → VC delegation → shopping agent → cart/payment mandates → `purchase_chain` →
real Global Payments authorization). It is a faithful **concept demo**, but several parts
diverge from how AP2 / UCP / A2A are actually defined and used in industry. This plan
closes those gaps, ordered by trust-model dependency (fix the foundations first).

Legend — Effort: S/M/L. Risk: to the running demo. **Ext** = needs an external party.

---

## P0 — Trust model (everything's integrity depends on these)

### P0.1 Move user key custody to a real wallet  · L · high · foundational
- **Now:** `POST /api/v1/users/generate-keys` mints the user's **private key server-side and
  returns it**. A server-made/held key means the "user signature" on a mandate isn't the
  user's — defeating AP2's non-repudiation premise.
- **Standard:** the user's signing key lives **client-side** (browser wallet / WebCrypto
  non-extractable key, or an external wallet); the server only ever sees the **public key/DID**.
  All user mandates are signed **in the wallet**.
- **Change:** frontend generates the keypair (WebCrypto) → registers only the public key/DID
  (`/users/register`); remove private-key generation/return from the server. Sign Intent/Cart
  mandates in the browser. Keep a clearly-labeled `dev` fallback behind a flag.
- **Files:** `ap2_frontend_updated/app.js`; processor `routes/users.py` + `agent_public_key`.
- **Verify:** server never receives/stores a private key; a mandate signed in-wallet verifies
  server-side against the registered public key.

### P0.2 Replace `AgentAuthorizationCredential`+`paymentScope` with an AP2 Intent Mandate  · M · med
- **Now:** delegation uses a bespoke `AgentAuthorizationCredential` with `paymentScope{maxAmount}`
  (home-grown; won't interoperate).
- **Standard:** AP2 **IntentMandate** (`natural_language_description`, `merchants`, `skus`,
  `requires_refundability`, `intent_expiry`, `user_cart_confirmation_required`) — already vendored
  in `app/ap2_spec/mandate.py`.
- **Change:** issue/verify the delegation as an AP2 IntentMandate (user-signed); the shopping
  agent's authorization + scope checks read the IntentMandate constraints. Retire the custom type.
- **Files:** `app/services/vc_service.py` usage, `routes/vc_delegation.py`, `services/scope_enforcement.py`,
  `agent/langgraph_agent.py`; reuse `app/ap2_spec` + `authorization.py`.
- **Verify:** unit test IntentMandate issue/verify + scope enforcement from mandate constraints;
  live `/a2a/process` green using the IntentMandate.

---

## P1 — Merchant accountability

### P1.1 Merchant-signed Cart Mandate  · M · med
- **Now:** the **agent** creates/signs the cart mandate; the merchant never cryptographically
  attests the cart.
- **Standard:** AP2 Cart Mandate is **merchant-signed** (`merchant_authorization`), then
  user/agent-authorized (`user_authorization`). Signer already built in Phase 2b
  (`ap2_spec/authorization.py::sign/verify_cart_authorization`).
- **Change:** `merchant_server` signs the CartMandate at checkout-session build; processor
  **verifies `merchant_authorization`** before authorizing payment.
- **Files:** `merchant_server/app/routes/sessions.py`; processor `routes/ucp_checkout.py` +
  `ap2_spec/authorization.py` (already have verify).
- **Verify:** processor rejects a cart whose `merchant_authorization` is missing/invalid;
  live flow green with a merchant-signed cart.

---

## P2 — Payment credential handling (PCI + standard tokens)

### P2.1 Payment handler / network token instead of raw PAN  · L · med
- **Now:** `credential_ref:"visa_token_default"` and test card fields flow through the agent
  chain to Global Payments (raw card in-band; not PCI-appropriate).
- **Standard:** UCP **payment_handlers** with a **network token / DPAN**, or an ACP **Shared
  Payment Token** — the agent/merchant never see a PAN. The credential-issuer SD-JWT
  `PaymentCredential` (`:8082`) is the right seam; use it consistently.
- **Change:** route payment through a handler that resolves a token; strip card fields from
  `authorize_payload`; processor detokenizes only at the network boundary.
- **Files:** `agent/payment_network_agent.py`, `routes/ucp_checkout.py` (authorize_payload),
  `credential_issuer`, `sd_jwt_verifier`.
- **Verify:** no PAN in agent/merchant logs or payloads; auth succeeds via token.

---

## P3 — Network agent-presence signal  · M · med · **Ext (network/acquirer)**
- **Now:** processor computes a **local** fraud score, then calls Global Payments as a vanilla
  card auth — the **network never learns an agent is transacting** (AP2's headline value is lost
  at the boundary).
- **Standard:** the Payment Mandate conveys agent-presence + mandate proof to the **issuer/network**
  (agentic-payment program fields / network tokens with agent indicators).
- **Change:** attach the AP2 agent indicator + mandate reference to the network auth request.
- **Dependency:** requires acquirer/network support (Global Payments / card-network agent program);
  in-repo we attach the signal and **document the external dependency** — cannot be fully closed alone.

---

## P4 — Unify the runtime onto the AP2-spec mandates

### P4.1 Retire the legacy mandate model in the live path  · L · med
- **Now:** the green `/a2a/process` path uses the **legacy** DB/SD-JWT L2/L3a/L3b model in
  `langgraph_agent`; the AP2 W3C-VC mandates we vendored (`app/ap2_spec`, carried as A2A
  DataParts) are only wired into the separate `authorize_ap2` A2A op. Two mandate worlds.
- **Target:** one mandate world — the langgraph agent + `purchase_chain` produce/consume
  `IntentMandate`/`CartMandate`/`PaymentMandate` (`ap2_spec`) as A2A DataParts; delete the
  duplicate L2/L3a/L3b path.
- **Files:** `agent/langgraph_agent.py`, `agent/purchase_chain.py`, `agent/sd_jwt_builder.py`,
  `mandate_verifier.py`, `ap2_extension.py`; reuse `ap2_spec` + `a2a_agent/ap2_parts.py`.
- **Verify:** live flow green using only `ap2_spec` mandates; legacy modules removed; tests updated.

---

## P5 — Real A2A at genuine service boundaries  · M · med
- **Now:** `/a2a/process` → `purchase_chain` is in-process direct calls (correct for co-located
  processor agents). But the **orchestrator ↔ merchant_server** hop crosses a real service/ownership
  boundary and should be **A2A** (we built the merchant A2A agent on `:9110`).
- **Change:** orchestrator calls the merchant over A2A JSON-RPC (catalog + UCP checkout skills already
  exposed); processor-internal fraud/payment stay direct.
- **Files:** `agent/purchase_chain.py` (merchant step → A2A client), `merchant_server` A2A agent.
- **Verify:** live run where the merchant hop is a real A2A call (agent card + JSON-RPC), tasks advance.

---

## P6 — Human-in-the-loop per AP2 modality  · M · low
- **Now:** fully autonomous; the user never approves the actual cart.
- **Standard:** **human-present** → user approves the specific Cart Mandate; **human-not-present**
  → Intent Mandate pre-authorizes and the cart is cryptographically checked against its constraints
  (merchants/skus/amount/expiry).
- **Change:** add a cart-confirmation step (human-present) and enforce IntentMandate-constraint
  checking of the Cart Mandate (human-not-present).
- **Files:** `agent/langgraph_agent.py`, `services/scope_enforcement.py`, frontend.
- **Verify:** human-present requires explicit approval; human-not-present rejects a cart outside intent.

---

## Recommended order
**P0.1 + P0.2 first** — they fix *who really authorized what*, which every later guarantee builds on.
Then **P1** (merchant accountability), **P2** (tokenized payment), **P4** (one mandate world),
**P5** (A2A at boundaries), **P6** (human-in-loop). **P3** runs in parallel but is gated on an
external network program.

## Honest scope notes
- **P0.1** needs a client-side wallet (frontend work); **P2/P3** touch PCI + external network
  support — those cannot be fully "done" inside this repo and should be marked as integration
  dependencies, not just code changes.
- Everything else (P0.2, P1, P4, P5, P6) is in-repo and reuses machinery already built this
  session (`ap2_spec`, `authorization.py`, the a2a-sdk agents).
