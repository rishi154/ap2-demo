# 10-Minute Demo Pitch Script

> **Audience:** Payment network executives, investors, or technical evaluators
> **Goal:** Show that AI-initiated payments can be cryptographically verified end-to-end
> **Setup:** All 4 servers running (`start.bat`), browser open at `http://localhost:8080`, user "rushikesh" registered

---

## Before You Start

```
1. Run start.bat — wait for all 4 servers
2. Open http://localhost:8080
3. Register user "rushikesh" if not already done (10 seconds)
4. Have intent text ready: "running shoes under $100"
```

---

## Minute 0–1 — The Problem (speak, don't click)

> "Every online payment has three unsolved problems.
>
> **First — the checkout form.** Every site is different. Stripe, PayPal, custom — merchants
> build it from scratch every time. There is no standard.
>
> **Second — card fraud.** When you type a card number into a form, that merchant just *trusts* you.
> No cryptographic proof it's your card.
>
> **Third — AI agents.** If an AI books a flight for you, how does the airline know the AI was
> actually authorised? How do you dispute it if it wasn't?
>
> We built two protocols that solve all three.
> **UCP** standardises the checkout wire format.
> **AP2** provides the cryptographic trust layer on top of it."

---

## Minute 1–3 — Flow 2: Standard checkout, done right

**What to say:**
> "Let's start with the baseline — a normal human buying something."

**Actions:**
1. Select **UCP REST** in the transport dropdown
2. Click **Shop Now** — product grid appears
3. Pick any product → click **Buy**
4. Point at the result: `status: completed`, `authorization_code`, `network: VISA`, `fraud_score`

**What to say:**
> "This looks like any checkout. But look at what happened underneath.
>
> The browser presented an **SD-JWT PaymentCredential** — a bank-signed token.
> The merchant didn't just trust the card number I typed.
> It cryptographically verified my bank signed this card. That's UCP's L1 credential.
>
> The payment processor ran fraud scoring and routed to Global Payments —
> a real staging gateway. That authorization code is real."

**Key point to land:** *UCP means one checkout flow works with any merchant. The SD-JWT means card details are bank-verified, not just user-typed.*

---

## Minute 3–5 — Flow 3: Same thing, agent message bus

**What to say:**
> "Now same flow, but messages travel through an agent message bus instead of direct HTTP."

**Actions:**
1. Switch to **UCP A2A** → Shop Now → pick product → Buy
2. Show identical result

**What to say:**
> "Same outcome. But now the message type is `dev.ucp.checkout.create` —
> a typed, routable message. Any agent that speaks UCP can send this,
> without knowing the merchant's REST API.
>
> This is the foundation for multi-party agent pipelines where the user's agent,
> the merchant's agent, and the payment agent are separate systems
> that have never met before."

**Key point to land:** *A2A is how agents interoperate without pre-shared API contracts.*

---

## Minute 5–7 — AP2 — Autonomous Shopping: AI does it all

**What to say:**
> "Now remove the human entirely."

**Actions:**
1. Switch to **Streaming** transport
2. Type intent: `running shoes under $100`
3. Click **Shop Now**
4. Watch steps stream in real time — point at each step as it appears:
   - `verify_intent_mandate` — AI checks user's signed permission
   - `interpret_intent` — Gemini parses natural language
   - `search_products` — AI generates product options
   - `compare_and_select` — AI picks best match
   - `create_cart_mandate` — AI signs the cart
   - `authorize_payment` — real payment authorization

**What to say:**
> "I said seven words. The AI interpreted my intent, generated three product options,
> compared them, picked the best one, and got payment authorised.
>
> Every step is backed by AP2 — the agent has a Verifiable Credential proving it's certified.
> The user signed an intent mandate authorising this spend. The merchant's credential was verified.
> The entire chain is cryptographically linked.
>
> This is the LangGraph + multi-agent pattern. This is what Amazon Alexa, Google Assistant,
> and every AI shopping product is racing to build."

**Key point to land:** *AP2 is what makes autonomous AI payments auditable — not just fast.*

---

## Minute 7–9 — Flow 5: Prove the AI was authorised

**What to say:**
> "But here's the question every payment network and regulator is asking right now:
> how do you *prove* an AI did exactly what the user said it could?"

**Actions:**
1. Switch to **UCP + Agent (autonomous VI)**
2. Type same intent: `running shoes under $100`
3. Click Shop Now → watch steps
4. When complete, expand the VI chain summary — point at each layer:
   - **L1** — bank-signed payment credential
   - **L2** — user's signed mandate: "I authorise this AI agent, up to $100, at these merchants" — note: user's key ≠ agent's key
   - **L3a** — AI agent signed the payment mandate with its own key
   - **L3b** — AI agent signed the checkout mandate

**What to say:**
> "This is Mastercard's Verifiable Intent specification, launched March 2026 in partnership with Google. UCP — the checkout format — is Google's spec. VI — the mandate chain — is Mastercard's.
>
> L1 — the bank signed the payment credential.
> L2 — Rushikesh signed: 'I authorise this AI agent, up to $100, at these merchants.'
>       His key is not the agent's key. That's the critical difference from Flow 4.
> L3a — the AI agent signed the payment mandate with *its own* key.
> L3b — the AI agent signed the checkout mandate.
>
> Any party — merchant, payment network, regulator, dispute team —
> can verify this chain offline, without access to our database.
>
> That's the difference between an audit log and a cryptographic proof.
> An audit log says 'our system recorded this.' A cryptographic proof says
> 'mathematically, no one else could have produced this signature.'"

**Key point to land:** *Flow 5 answers the three questions regulators need: Did a real person consent? Was the AI authorised? Is this the exact purchase they agreed to?*

---

## Minute 9–10 — Close

**What to say:**
> "Three things we've just shown:
>
> **UCP** — one checkout format that works with any merchant, any agent, any handler.
> No more bespoke integrations. No more form fields.
>
> **AP2** — cryptographic proof of who did what, at every step.
> Not audit logs. Not session tokens. Mathematically verifiable signatures.
>
> **Mastercard VI** — the mandate chain that makes AI-initiated payments verifiable,
> disputable, and regulatorily compliant.
>
> The infrastructure exists. Mastercard launched the spec two weeks ago.
> Every payment network will need to handle 'agent-initiated' vs 'human-initiated'
> transactions differently — for fraud scoring, liability, regulation, and dispute resolution.
>
> The question is who builds the payment processor infrastructure for it first."

---

## Handling Common Questions

**"How is this different from 3D Secure?"**
> 3DS adds a step where the bank authenticates the *user*. AP2/VI adds a layer where the mandate chain authenticates the *agent* — and proves the specific purchase the user agreed to, not just that a card was presented.

**"What if the AI goes rogue and buys something I didn't authorise?"**
> The L2 mandate sets hard limits — max amount, allowed merchants, expiry. The AI cannot exceed the scope the user signed. If it tries, scope enforcement blocks it. And if a dispute arises, L3 proves mathematically whether the charge matched the authorised scope.

**"Is this live with real money?"**
> The authorization codes you just saw came from Global Payments' staging gateway — the same gateway that processes real transactions. The card is a test card. Everything else — the cryptography, the fraud scoring, the routing — is production code.

**"What does AP2 stand for?"**
> Agent Payments Protocol. Version 2 because it builds on earlier work in decentralised identity. It's the protocol layer we designed to sit between the UCP checkout format and the actual payment network.

---

## Timing Cheat Sheet

| Segment | Time | Flow |
|---|---|---|
| Problem statement | 0:00 – 1:00 | (no demo) |
| Standard checkout | 1:00 – 3:00 | Flow 2 — UCP REST |
| Agent message bus | 3:00 – 5:00 | Flow 3 — UCP A2A |
| AI does it all | 5:00 – 7:00 | AP2 — Autonomous Shopping |
| Cryptographic proof | 7:00 – 9:00 | Flow 5 — UCP + Agent |
| Close | 9:00 – 10:00 | (no demo) |

---

## If Something Breaks

- **Server not responding:** Check all 4 windows are open. Run `stop.bat` then `start.bat`.
- **Fraud declined:** Fraud score ≥ 0.7 — run again (score is partially random in demo mode).
- **AI takes too long:** AP2 — Autonomous Shopping makes 6 Gemini calls — normal is 20-35 seconds. Warn the audience upfront.
- **Flow 5 agent key error:** The `system_shopping_agent` must be registered in the DB. Restart the Payment Processor.
