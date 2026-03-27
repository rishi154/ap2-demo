# Why Each Flow Exists — Real-World Context

This document explains what real-world scenario each flow represents,
why it was built, and whether it is relevant in production today.

---

## Flow 1 — Streaming Multi-Agent

> "I want running shoes under $100" — and the AI does everything.

This is the **voice assistant / AI companion** scenario. The user states an intent in
natural language and never touches a product page. The AI interprets, searches, compares,
and buys. Real-world equivalent: Amazon Alexa ordering a product, Google Assistant booking
a restaurant, a financial AI rebalancing your portfolio.

**Why it exists today:** Every major tech company is racing to build agents that take
real-world actions. This flow demonstrates the LangGraph + multi-agent orchestration
pattern that makes that possible.

**What's missing for production:** The mandates are real and cryptographically signed
(ECDSA P-256 via `Signer.sign_data`), and the W3C VC delegation chain is verified at
every step — agent certification, scope enforcement, merchant legitimacy. What's missing
is the **portable proof** format. In Flow 1 the authorisation evidence lives in the
database — you have to trust the system's records. In Flows 4 and 5 the proof is
self-contained in SD-JWTs that any party with the public keys can verify offline, without
access to this project's database. Mastercard VI (Flow 5) is that portable proof applied
to the same autonomous agent scenario.

---

## Flow 2 — UCP REST

> Rushikesh browses, picks a product, clicks Buy.

This is **every online checkout that exists today** — Amazon, Shopify, any e-commerce
site. The only difference is the wire format follows the UCP spec: typed session objects,
minor-unit prices, SD-JWT payment credentials instead of raw card numbers in the request body.

**Why it exists:** The UCP spec is Mastercard's attempt to standardise checkout across
all payment handlers. Today every merchant implements checkout differently. UCP means a
single browser flow works with any merchant who adopts it.

**Real-world relevance:** Directly — this replaces the checkout form you fill in on every
website. The SD-JWT credential means your card details are bank-signed and verified by the
merchant, not just typed in and trusted.

---

## Flow 3 — UCP A2A

> Same checkout, but messages travel through an agent message bus instead of direct HTTP.

This is the **wallet app or browser extension** scenario. The user's client (an app, an
extension, a wallet) doesn't call the merchant directly — it speaks a typed message
protocol, and an intermediary routes it. Real-world equivalent: Apple Pay or Google Pay
acting as a relay between the user and the merchant, speaking a standardised message format.

**Why it exists:** In an agent ecosystem, not every client knows merchant REST URLs.
A2A gives agents a common vocabulary — `dev.ucp.checkout.create` means the same thing
regardless of which merchant is on the other end. The A2A server is the post office;
the message type is the address.

**Real-world relevance:** Critical for multi-party agent pipelines where the user's agent,
the merchant's agent, and the payment agent are separate systems that need to interoperate
without pre-shared API contracts.

---

## Flow 4 — UCP + AP2 (Immediate Mode)

> Rushikesh doesn't just buy — he cryptographically proves he intended to buy,
> before the charge happens.

This is the **high-value or regulated transaction** scenario. A user pre-declares intent
(L2), the merchant receives a signed mandate before charging, and the processor can prove
the charge matches the declared intent. Real-world equivalent: a signed standing order,
a pre-authorised hotel hold, or a regulated financial transaction where consent must be
documented before execution.

**Why it exists:** Fraud in card-not-present transactions is massive. A cryptographically
bound intent mandate means a fraudster who steals a session cannot complete the purchase
without also holding the user's private key. The mandate chain is the evidence trail —
not just "this card was charged" but "this person consented to this specific charge."

**Real-world relevance:** Every payment network wants this. It directly attacks friendly
fraud (chargebacks where the user claims they didn't authorise it) and account takeover
attacks.

---

## Flow 5 — UCP + Agent (Autonomous Mode)

> Rushikesh authorises an AI agent. The AI picks the product, signs the payment, and
> completes the purchase — and it is cryptographically provable that the AI, not a human,
> not a fraudster, did exactly what Rushikesh authorised.

This is the **autonomous AI commerce** scenario that the entire payments industry is
preparing for. The user delegates to an AI agent via a signed mandate. The AI executes
with its own key. The merchant and payment network receive verifiable proof of the full
chain: *who issued the card → who delegated to the agent → which agent executed →
what was purchased → for how much*.

**Why it exists:** As AI agents gain the ability to take real-world financial actions,
three questions become critical for every payment processor, merchant, and regulator:

1. Did a real person consent to this charge?
2. Was the AI agent that acted actually authorised?
3. Is this the specific purchase the user agreed to — not something the AI decided on its own?

Mastercard VI answers all three with cryptographic proof, not just audit logs.

**Real-world relevance:** This is not hypothetical. Mastercard launched the VI spec in
March 2026 in partnership with Google specifically because AI agents making payments is
happening now. Every major payment network will need to handle "agent-initiated" vs
"human-initiated" transactions differently — for fraud scoring, liability, regulation,
and dispute resolution. Flow 5 is what that infrastructure looks like.

---

## Does Flow 5 Make Flow 4 Redundant?

No. They answer different questions.

**Flow 5 answers:** "Was an AI agent authorised to make this purchase?"
The user is absent. The AI acts. The mandate chain proves the AI had delegated authority.

**Flow 4 answers:** "Did this specific human explicitly pre-authorise this specific charge?"
The user is present. The user acts. The mandate chain proves consent was given before the
charge happened — not just that a card was presented.

### When you need Flow 4 but not Flow 5

| Scenario | Why Flow 4, not Flow 5 |
|---|---|
| High-value purchase ($2,000 laptop) | User signs "I authorise this exact purchase" before the network call — chargeback-proof consent |
| Regulated transaction (financial services, insurance) | Regulator requires documented pre-authorisation — mandate is the audit record |
| Subscription sign-up | User signs a mandate once, merchant charges periodically against it |
| Hotel pre-authorisation | User signs intent before check-in, charge happens at checkout |

In all of these the user is present and making a conscious decision. No AI is involved.
The mandate chain is about **proving human consent**, not agent delegation.

### The honest assessment

Flow 4 as built (Immediate Mode, user signs everything in browser) is more of a
**demonstration stepping stone** than a standalone production pattern:

- If a human is present and clicking Buy, Flows 2 or 3 are simpler and sufficient for most purchases
- The mandate chain adds real value when there is a delegation gap — to an AI agent (Flow 5) or a standing authorisation (subscription, hotel hold)
- Flow 4 exists to show the VI wire format without the complexity of server-side agent keys — once you understand Flow 4, Flow 5 is "same chain, different key holder"

**The relationship:**

```
Flow 4 teaches the VI format
Flow 5 uses that format for its actual intended purpose
```

You need Flow 4 to understand what Flow 5 changed and why. If you showed someone
Flow 5 without Flow 4, they would not understand what Autonomous Mode means or
why `cnf.jwk` matters.

**In a production system you would have both** — Flow 4 for human-initiated mandated
payments (regulated industries, high-value transactions) and Flow 5 for AI-initiated
payments. They are not competing — they handle different risk surfaces.

---

## Summary

| Flow | Real-world scenario | Relevant today? |
|---|---|---|
| 1 — Streaming Multi-Agent | AI assistant buys on your behalf | Yes — has real ECDSA mandates + W3C VC delegation, missing portable VI proof (Mastercard SD-JWT format) |
| 2 — UCP REST | Standard e-commerce checkout, standardised format | Yes — baseline for all UCP adoption |
| 3 — UCP A2A | Wallet / extension relays messages via agent bus | Yes — foundation for agent interoperability |
| 4 — UCP + AP2 (Immediate) | User pre-authorises high-value transaction | Yes — fraud reduction, regulated payments |
| 5 — UCP + Agent (Autonomous) | AI agent acts with cryptographic delegated authority | Yes — the emerging standard for AI commerce |

The flows are not alternatives — they represent a **progression**. Flow 2 is where
commerce is today. Flow 3 is how agents will communicate tomorrow. Flow 4 adds the
consent layer that regulators and networks will require. Flow 5 is the complete picture:
autonomous AI commerce with end-to-end verifiable authorisation.
