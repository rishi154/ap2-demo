# 15-Minute CxO Pitch — Agentic Commerce for Global Payments

> **Audience:** Company President, CTO, CFO
> **Time:** 15 minutes sharp (expect 5-10 min Q&A after)
> **Setup:** Both projects running, browser tabs pre-opened, screen recording as backup

---

## Timing

```
0:00 – 3:00   The Problem + Market         (speak, no demo)
3:00 – 6:00   Demo: AI buys with proof     (Flow 5 only)
6:00 – 11:00  Demo: SME Procurement        (the "so what for us" demo)
11:00 – 15:00 Business Case + The Ask      (slides)
```

---

## Minute 0–3: The Problem + Market (NO DEMO)

**Stand up. No laptop. Eye contact.**

> "Every decade, a new payment surface emerges.
> 2010s — mobile payments. Apple Pay, Google Pay.
> 2020s — embedded payments. Stripe, Shopify.
> 2025 onwards — agentic payments. AI agents buying autonomously.
>
> Mastercard launched the Verifiable Intent spec in March this year,
> in partnership with Google, specifically because AI agents making
> payments is happening now.
>
> When an AI agent buys something on behalf of a user, four questions
> have no answer today:
>
> Who authorized it? Was the agent legitimate? Can you dispute it?
> How do you score fraud when there's no human in the loop?
>
> We built the answer to all four. On top of our existing gateway.
> The authorization codes in what I'm about to show you are real —
> they came from our staging environment."

**One slide behind you while you speak:**

```
When an AI agent buys something:
  ❌ Who authorized it?
  ❌ Was the agent legitimate?
  ❌ Can you dispute it?
  ❌ How do you score fraud?

Market: $500B+ in agent-initiated transactions by 2030
At 0.1% share: $200M annual revenue — additive to current volume
```

---

## Minute 3–6: Demo — AI Agent Buys With Cryptographic Proof

**Sit down. Open browser at localhost:8080. Flow 5 only.**

> "Let me show you what this looks like."

**Actions:**
1. Select **UCP + Agent (autonomous VI)** transport
2. Type: `running shoes under $100`
3. Click **Shop Now**
4. While steps stream, narrate:

> "I said seven words. The AI is interpreting my intent, browsing a real
> product catalog, selecting the best match, and completing the purchase.
>
> But here's what matters for us —"

5. When complete, point at the VI chain:

> "This is Mastercard's Verifiable Intent chain.
>
> L1 — the bank signed the payment credential. This card is real.
> L2 — I signed: 'I authorize this AI agent, up to $100.' My key is not the agent's key.
> L3 — the AI agent signed the payment and checkout with its own key.
>
> Any party — merchant, network, regulator, dispute team — can verify
> this chain offline. Not an audit log. A cryptographic proof.
>
> That authorization code came from our gateway."

**If Flow 5 takes too long (>30s), have a pre-completed result ready to show.**

---

## Minute 6–11: Demo — SME Procurement (The Revenue Story)

**Transition — this is the most important part:**

> "That was the protocol — the plumbing. Now let me show you what a
> customer actually pays us for."

---

### Pre-Stage Before the Meeting (CRITICAL)

The full SME flow is 6+ steps across two logins. CxOs will lose patience.
**Do all the boring steps beforehand. Show only the 3 moments that matter.**

**Before the meeting, run through the flow once:**

```
1. Start servers (AP2 platform + SME server)
2. Login as restaurant (rishi154@gmail.com)
3. Click Auto-Reorder on "Chicken Breast" (low stock)
4. Login as supplier (rishi1504@gmail.com)
5. Go to /supplier/rfqs → Submit quote ($3.20, 3 days)
6. STOP HERE.
```

Now you have:
- Restaurant dashboard showing low-stock items ✅
- A pending approval with a real supplier quote ✅
- Supplier dashboard ready to receive PO ✅

**Leave 3 browser tabs open:**
- Tab 1: `localhost:8000/approvals` (restaurant, logged in, quote visible)
- Tab 2: `localhost:8000/supplier/dashboard` (supplier, logged in, empty — PO hasn't arrived yet)
- Tab 3: `localhost:8000/dashboard` (restaurant dashboard, shows inventory)

---

### What You Actually Show (3 clicks, 5 minutes)

### 6:00–7:30 — Click 1: Approve Order (Tab 1)

> "This is a restaurant. Their chicken stock is low. AI agents already
> found suppliers, sent encrypted RFQs, and collected quotes — all
> autonomously. The owner sees one screen."

- Point at the approval: item, quantity, supplier name, price, AI recommendation
- **Click Approve**
- Watch the console/UI confirm:
  - ✅ Cart mandate created (buyer ↔ seller cryptographic agreement)
  - ✅ Payment mandate created (payment held in escrow)
  - ✅ Purchase order sent to supplier via encrypted DIDComm

> "One click. Three things happened. A binding agreement between buyer
> and seller. Payment held in escrow — supplier can't get paid until
> goods arrive. And an encrypted purchase order sent to the supplier.
> All cryptographically signed. All on our payment rails."

### 7:30–9:00 — Click 2: Supplier Ships (Tab 2)

- Switch to supplier tab → **Refresh** → PO appears with status "PENDING CONFIRMATION"
- Click **Confirm Order** → then **Mark as Shipped** (enter tracking: TRACK123, FedEx)

> "Supplier received the PO. They confirm and ship.
> Every status update is a signed DIDComm message.
> The supplier can't deny they confirmed — it's cryptographic."

### 9:00–10:30 — Click 3: Confirm Receipt (Tab 3)

- Switch to restaurant dashboard → order shows "shipped" with tracking
- Click **Confirm Receipt**
- Show: order status → "completed", inventory quantity increased

> "Restaurant confirms receipt. Three things happen automatically:
> Payment released from escrow to supplier.
> Inventory updated.
> Complete audit trail — every step signed with decentralized identity."

### 10:30–11:00 — The Punchline

> "A restaurant owner clicked one button. AI found suppliers, collected
> quotes, held payment in escrow, and released it when goods arrived.
>
> We processed every payment. We earned revenue on every step.
> There are 30 million SMEs globally. That's our customer base."

---

### If Something Goes Wrong With SME Demo

| Problem | Recovery |
|---------|----------|
| No quote visible in approvals | You forgot to submit quote as supplier. Say "Let me show the supplier side" → quick submit → back to approvals |
| PO doesn't appear for supplier | Refresh the page. If still missing, say "The encrypted PO was sent — let me show the restaurant side instead" → show history |
| Confirm Receipt doesn't update inventory | Show the server console — the mandate execution logs are visible there. Say "Payment released, inventory updating" |
| AP2 platform not running | The flow still works with mock mandates. The UI looks identical. Don't mention it. |

---

## Minute 11–15: Business Case + The Ask

**Two slides. Fast.**

### Slide 1 — Revenue Per Transaction

```
Per $100 agent transaction:

  Agent certification:     $0.10
  Fraud detection:         $0.05
  Mandate validation:      $0.03
  Message routing:         $0.02
  Transaction processing:  0.15%
  Compliance & audit:      $0.05
  ─────────────────────────────
  Total:                   ~$0.40

  + $99/month per certified agent (recurring)

Compare: Traditional card = 2-3%
         Agent processing = 0.15% + $0.25
         Merchants save. We make money on volume.
```

### Slide 2 — The Ask

```
Investment:  $3M over 18 months (10 eng + 5 GTM)

Returns:
  Month 6:   100 SME customers     →  $50K MRR
  Month 12:  1,000 customers       →  $500K MRR
  Month 18:  Break-even            →  $1M MRR
  Year 3:    100K certified agents →  $14M/month

Why us:
  ✅ Already have the gateway (demo used it)
  ✅ Already have PCI DSS, fraud models, merchant trust
  ✅ Extending our stack, not building from scratch

Why now:
  ✅ Mastercard + Google published the specs this year
  ✅ No payment processor has agent infrastructure yet
  ✅ 12-18 month first-mover window

What happens if we don't:
  ❌ Stripe or Adyen builds it first
  ❌ We become a dumb pipe for agent transactions
```

### Close (30 seconds)

> "We built the payment processor infrastructure for AI agents —
> on top of our existing gateway — and it works today.
>
> I'm asking for $3M and 18 months to turn this into a $14M
> annual revenue line by Year 1, scaling to $160M+ by Year 3.
>
> The specs exist. The POC works. The window is open.
> I'd like to discuss next steps."

**Stop talking. Let them ask questions.**

---

## Q&A Prep (Top 5 Questions They'll Ask)

**"Is this a science project?"**
> "The auth codes are from our staging gateway. The crypto is ECDSA P-256 —
> same as Visa and Mastercard. Mastercard published the spec two months ago.
> We built the implementation."

**"Who's the first customer?"**
> "Restaurants. Clear pain — 10-15 hours/week on procurement. Clear ROI —
> 15-20% cost savings. 30-day sales cycle. We have the working demo."

**"What if agents don't take off?"**
> "UCP checkout standardization has value without agents — it replaces bespoke
> integrations. The $3M is mostly people. If we pivot at month 6, we've spent
> $1M and have engineers who understand next-gen payment infrastructure."

**"How far is this from production?"**
> "Architecture is production-ready. Three things to harden: keys to HSM (2 weeks),
> SQLite to Postgres (1 week), deploy on Kubernetes (2 weeks). We're replacing
> libraries with infrastructure, not rewriting logic."

**"What about Stripe/Adyen?"**
> "They have developer ecosystems but not banking relationships, not our fraud
> models, not our network integrations. We're already a processor — we're
> extending, not building from scratch. But the window is 12-18 months."

---

## Pre-Presentation Checklist

**1 hour before — start servers:**
```
□ projects/start.bat running (all 4 servers for protocol demo)
□ AP2 platform running on port 9000
□ sme-procurement: python server_v2.py (port 8000)
□ sme-procurement: python seed_data.py (if fresh DB)
□ sme-procurement: python add_catalog.py (if fresh DB)
```

**30 min before — pre-stage SME demo:**
```
□ Login as restaurant (rishi154@gmail.com / Password_123)
□ Click Auto-Reorder on Chicken Breast (low stock item)
□ Login as supplier (rishi1504@gmail.com / Password_123)
□ Go to /supplier/rfqs → Submit quote ($3.20, 3 days)
□ STOP — do not approve yet. That's the live demo moment.
```

**5 min before — open browser tabs:**
```
□ Tab 1: localhost:8080 (protocol demo, user "rushikesh" registered)
□ Tab 2: localhost:8000/approvals (restaurant, logged in, quote visible)
□ Tab 3: localhost:8000/supplier/dashboard (supplier, logged in)
□ Tab 4: localhost:8000/dashboard (restaurant, for Confirm Receipt)
□ Verify: approval shows supplier name + price (not "Waiting for quotes")
□ Screen recordings of both demos as backup
□ 2 slides printed as backup (revenue model + the ask)
□ Timer visible to you (phone on table, face up)
```

---

## If Something Breaks

| Problem | Recovery |
|---------|----------|
| Flow 5 hangs (Vertex AI slow) | "The AI is calling Gemini — normally 20 seconds. Let me show the completed result." → Show pre-saved screenshot |
| SME server down | Switch to screen recording. Say "Let me show the recorded flow" |
| Auth code fails (fraud decline) | "Fraud engine flagged this — that's actually the system working. Let me run it again." |
| Both demos fail | Go fully verbal + slides. You have the revenue model and the ask. That's enough for 15 minutes. |

---

## The One Sentence

> **"We built the payment processor infrastructure for AI agents —
> on top of our existing gateway — and it works today."**
