# Agentic Commerce Use Cases - AP2 Platform

## Overview

This document outlines 10 high-value use cases where our AP2 (Agent Payments Protocol) implementation can enable autonomous agent-driven commerce. Each use case leverages our existing infrastructure: DIDComm messaging, Verifiable Credentials, mandate system, and multi-agent orchestration.

---

## 1. Autonomous Subscription Management

### Problem
Consumers waste money on unused subscriptions and miss better deals at renewal.

### Agent Flow
```
User Agent monitors subscriptions (Netflix, Spotify, gym)
  ↓
Discovers better rates from competitor merchants
  ↓
Negotiates with current provider for price match
  ↓
If no match: Cancels old subscription + signs up for new one
  ↓
Handles payment authorization automatically
```

### AP2 Implementation
- **VC Scope**: `category: "subscription", maxAmount: 50, validUntil: "2025-12-31"`
- **Mandate Chain**: Intent (monitor subscriptions) → Cart (new service) → Payment (monthly)
- **Agent Types**: Subscription monitor, price comparison, negotiation, payment

### Revenue Potential
- 100M+ subscription users globally
- Average 5 subscriptions per user
- $0.40 per switch = $200M+ market

---

## 2. Corporate Travel & Expense (T&E) Automation

### Problem
Employees spend hours booking travel and submitting expense reports. Companies struggle with policy compliance.

### Agent Flow
```
Employee Agent receives travel request
  ↓
Searches flights/hotels within company policy
  ↓
Policy Agent verifies budget and preferred vendors
  ↓
Booking Agent reserves lowest compliant option
  ↓
Payment Agent settles with corporate card
  ↓
Expense Agent auto-generates report
```

### AP2 Implementation
- **VC Scope**: `allowedMerchants: ["United", "Marriott"], maxAmount: 2000, category: "travel"`
- **Mandate Chain**: Intent (book trip) → Cart (flight + hotel) → Payment (corporate card)
- **Agent Types**: Travel search, policy enforcement, booking, expense reporting

### Revenue Potential
- $1.4T global corporate travel market
- 50M+ business travelers
- $0.40 per booking = $20B+ opportunity

---

## 3. SME Procurement Automation

### Problem
Small businesses waste time sourcing supplies, comparing prices, and managing vendor relationships.

### Agent Flow
```
Inventory Agent detects low stock
  ↓
Procurement Agent discovers suppliers via A2A
  ↓
Negotiation Agent requests quotes from 3+ vendors
  ↓
Compliance Agent verifies vendor certifications
  ↓
Payment Agent authorizes purchase order
  ↓
Logistics Agent tracks delivery
```

### AP2 Implementation
- **VC Scope**: `allowedCategories: ["office_supplies", "raw_materials"], maxAmount: 5000`
- **Mandate Chain**: Intent (restock) → Cart (bulk order) → Payment (net-30 terms)
- **Agent Types**: Inventory, procurement, negotiation, compliance, payment

### Revenue Potential
- $8T B2B procurement market
- 30M+ SMEs globally
- 0.15% take rate = $12B+ opportunity

---

## 4. Healthcare Appointment + Payment

### Problem
Patients struggle to find available doctors, verify insurance, and handle copays.

### Agent Flow
```
Patient Agent searches available doctors
  ↓
Insurance Agent verifies coverage and copay
  ↓
Scheduling Agent books appointment
  ↓
Reminder Agent sends notifications
  ↓
Payment Agent handles copay at visit
  ↓
Claims Agent submits to insurance
```

### AP2 Implementation
- **VC Scope**: `category: "healthcare", maxAmount: 200, allowedProviders: ["in-network"]`
- **Mandate Chain**: Intent (find doctor) → Cart (appointment) → Payment (copay)
- **Agent Types**: Provider search, insurance verification, scheduling, payment, claims

### Revenue Potential
- $4T healthcare spending (US alone)
- 330M+ patients
- $0.40 per appointment = $5B+ market

---

## 5. Energy/Utility Switching

### Problem
Consumers overpay for electricity/gas because switching providers is complex.

### Agent Flow
```
Energy Agent monitors monthly bills
  ↓
Compares rates from competing providers
  ↓
Calculates savings including switching costs
  ↓
Initiates switch when savings > threshold
  ↓
Handles contract termination + signup
  ↓
Pays first bill with new provider
```

### AP2 Implementation
- **VC Scope**: `category: "utilities", maxAmount: 300, validUntil: "contract_end"`
- **Mandate Chain**: Intent (optimize energy) → Cart (new contract) → Payment (monthly)
- **Agent Types**: Rate monitoring, comparison, contract management, payment

### Revenue Potential
- $400B+ US utility market
- 130M+ households
- $5 per switch = $650M+ opportunity

---

## 6. Freelance/Gig Payment Escrow

### Problem
Freelancers risk non-payment. Clients risk poor work. Manual escrow is slow.

### Agent Flow
```
Freelancer Agent completes work + submits deliverables
  ↓
Client Agent verifies deliverables against contract
  ↓
Escrow Agent holds payment in mandate
  ↓
Dispute Agent mediates if needed
  ↓
Payment Agent releases funds on approval
  ↓
Tax Agent withholds and remits taxes
```

### AP2 Implementation
- **VC Scope**: `escrowRequired: true, releaseConditions: ["client_approval"]`
- **Mandate Chain**: Intent (hire freelancer) → Cart (escrow) → Payment (conditional release)
- **Agent Types**: Escrow, verification, dispute resolution, payment, tax

### Revenue Potential
- $1.5T gig economy
- 60M+ freelancers globally
- 1% escrow fee = $15B+ market

---

## 7. Insurance Claims Processing

### Problem
Claims take weeks to process. High fraud rates. Manual verification is expensive.

### Agent Flow
```
User Agent submits claim with evidence (photos, receipts)
  ↓
Insurance Agent verifies policy coverage
  ↓
Fraud Agent checks for anomalies
  ↓
Adjuster Agent calculates payout
  ↓
Payment Agent disburses claim
  ↓
Audit Agent logs for compliance
```

### AP2 Implementation
- **VC Scope**: `category: "insurance_claim", maxAmount: 10000, requiresEvidence: true`
- **Mandate Chain**: Intent (file claim) → Cart (approved amount) → Payment (disbursement)
- **Agent Types**: Claims intake, verification, fraud detection, payment, audit

### Revenue Potential
- $6T global insurance market
- 500M+ claims annually
- $2 per claim = $1B+ opportunity

---

## 8. Real Estate Rental Payments

### Problem
Rent collection is manual. Late payments are common. Security deposits cause disputes.

### Agent Flow
```
Tenant Agent pays rent on 1st of month
  ↓
Landlord Agent verifies payment received
  ↓
Maintenance Agent deducts repair costs
  ↓
Escrow Agent holds security deposit
  ↓
At move-out: Inspection Agent assesses damages
  ↓
Payment Agent returns deposit minus deductions
```

### AP2 Implementation
- **VC Scope**: `recurring: "monthly", maxAmount: 3000, escrowAmount: 3000`
- **Mandate Chain**: Intent (rent property) → Cart (monthly + deposit) → Payment (recurring)
- **Agent Types**: Rent collection, maintenance, escrow, inspection, payment

### Revenue Potential
- $500B+ US rental market
- 45M+ rental units
- $0.40 per payment × 12 = $216M+ annually

---

## 9. Charitable Giving Automation

### Problem
Donors want to give strategically but lack time to research charities.

### Agent Flow
```
User sets annual giving budget via VC
  ↓
Charity Agent discovers high-impact organizations
  ↓
Evaluation Agent checks ratings (GiveWell, Charity Navigator)
  ↓
Distribution Agent allocates budget based on criteria
  ↓
Payment Agent executes donations monthly
  ↓
Tax Agent tracks deductions for filing
```

### AP2 Implementation
- **VC Scope**: `category: "charitable", maxAmount: 10000, allowedOrgs: ["501c3"]`
- **Mandate Chain**: Intent (optimize giving) → Cart (charity portfolio) → Payment (recurring)
- **Agent Types**: Discovery, evaluation, allocation, payment, tax tracking

### Revenue Potential
- $500B+ annual charitable giving (US)
- 100M+ donors
- 0.5% platform fee = $2.5B+ market

---

## 10. Cross-Border B2B Payments

### Problem
International B2B payments are slow (3-5 days), expensive (3-5% fees), and complex (compliance).

### Agent Flow
```
Importer Agent orders goods from foreign supplier
  ↓
Exporter Agent confirms shipment + provides tracking
  ↓
Customs Agent verifies compliance and duties
  ↓
FX Agent locks exchange rate
  ↓
Payment Agent settles in local currency
  ↓
Compliance Agent files regulatory reports
```

### AP2 Implementation
- **VC Scope**: `crossBorder: true, maxAmount: 100000, requiresCompliance: ["AML", "KYC"]`
- **Mandate Chain**: Intent (import goods) → Cart (invoice + duties) → Payment (FX + settlement)
- **Agent Types**: Trade, customs, FX, payment, compliance

### Revenue Potential
- $25T global B2B cross-border payments
- 0.5% take rate = $125B+ opportunity

---

## Implementation Priority Matrix

| Use Case | Market Size | Technical Complexity | Time to Market | Priority |
|----------|-------------|---------------------|----------------|----------|
| SME Procurement | $12B+ | Medium | 6 months | **HIGH** |
| Corporate T&E | $20B+ | Medium | 6 months | **HIGH** |
| Subscription Mgmt | $200M+ | Low | 3 months | **MEDIUM** |
| Freelance Escrow | $15B+ | Medium | 4 months | **HIGH** |
| Cross-Border B2B | $125B+ | High | 12 months | **MEDIUM** |
| Healthcare | $5B+ | High | 9 months | **LOW** |
| Insurance Claims | $1B+ | High | 9 months | **LOW** |
| Rental Payments | $216M+ | Low | 3 months | **MEDIUM** |
| Energy Switching | $650M+ | Medium | 6 months | **LOW** |
| Charitable Giving | $2.5B+ | Low | 3 months | **LOW** |

---

## Recommended Go-to-Market Strategy

### Phase 1: Prove Unit Economics (Months 1-6)
**Focus**: SME Procurement
- Clear ROI (10-20% cost savings)
- Measurable outcomes (time saved, price reductions)
- Existing pain point (manual sourcing)
- **Target**: 100 SMEs, $50K MRR

### Phase 2: Expand Vertical (Months 7-12)
**Add**: Corporate T&E
- Leverage same infrastructure
- Enterprise sales motion
- Higher ACV ($50K-$200K annually)
- **Target**: 50 enterprises, $500K MRR

### Phase 3: Platform Play (Months 13-24)
**Add**: Freelance Escrow + Subscription Management
- Open platform to third-party agents
- Network effects kick in
- Marketplace dynamics
- **Target**: 10,000 agents, $5M MRR

---

## Technical Requirements by Use Case

### All Use Cases Require:
- ✅ DIDComm messaging (already built)
- ✅ Verifiable Credentials (already built)
- ✅ Mandate system (already built)
- ✅ Multi-agent orchestration (already built)
- ✅ Fraud detection (already built)

### Additional Requirements:

**Recurring Payments** (Subscriptions, Rent, Utilities)
```python
class RecurringMandate:
    frequency: str  # "monthly", "weekly"
    max_occurrences: int
    next_execution: datetime
```

**Escrow** (Freelance, Rental Deposits)
```python
class EscrowMandate:
    required_signatures: List[str]
    release_conditions: dict
    dispute_resolution: str
```

**Negotiation** (Procurement, Subscriptions)
```python
class NegotiationMessage:
    offer_price: float
    counter_offer: Optional[float]
    accept: bool
    expires_at: datetime
```

**Cross-Border** (B2B Payments)
```python
class CrossBorderMandate:
    source_currency: str
    target_currency: str
    fx_rate_lock: float
    compliance_checks: List[str]
```

---

## Revenue Model by Use Case

| Use Case | Revenue Stream | Amount | Volume | Annual Revenue |
|----------|---------------|--------|--------|----------------|
| SME Procurement | 0.15% + $0.25 | ~$0.50 | 1B txns | $500M |
| Corporate T&E | $0.40 per booking | $0.40 | 500M | $200M |
| Subscription Mgmt | $0.40 per switch | $0.40 | 100M | $40M |
| Freelance Escrow | 1% escrow fee | $5.00 | 500M | $2.5B |
| Cross-Border B2B | 0.5% + $5 | $50 | 100M | $5B |
| Healthcare | $0.40 per appt | $0.40 | 1B | $400M |
| Insurance Claims | $2 per claim | $2.00 | 500M | $1B |
| Rental Payments | $0.40 × 12 | $4.80 | 45M | $216M |
| Energy Switching | $5 per switch | $5.00 | 10M | $50M |
| Charitable Giving | 0.5% platform fee | $5.00 | 100M | $500M |

**Total Addressable Revenue: $10B+ annually**

---

## Competitive Landscape

### Our Advantages:
1. **Payment processor infrastructure** - Already have banking relationships
2. **Fraud detection expertise** - Can adapt models for agent transactions
3. **Compliance infrastructure** - PCI-DSS, AML/KYC certified
4. **Agent certification system** - Trust layer competitors lack
5. **DIDComm + VC implementation** - Complex to replicate

### Competitors by Use Case:
- **Procurement**: Coupa, Ariba (no agent support)
- **T&E**: Concur, Expensify (no autonomous agents)
- **Escrow**: Escrow.com (manual, no agents)
- **Cross-Border**: Wise, Payoneer (no B2B agent automation)

**Key Differentiator**: We're the only platform built specifically for autonomous agent commerce.

---

## Next Steps

1. **Choose vertical**: Recommend SME Procurement (clear ROI, fast sales cycle)
2. **Build MVP additions**: Recurring mandates, negotiation protocol
3. **Pilot program**: 10 beta customers, 90-day trial
4. **Measure metrics**: Cost savings, time saved, transaction volume
5. **Iterate**: Refine based on feedback
6. **Scale**: Expand to 100 customers, then add second vertical

---

## Conclusion

Our AP2 platform is uniquely positioned to enable agentic commerce across 10+ high-value verticals representing $10B+ in annual revenue opportunity. The infrastructure is built. The market is emerging. The timing is perfect.

**Recommendation**: Start with SME Procurement, prove unit economics in 6 months, then expand to Corporate T&E and Freelance Escrow.

---

## Framework Coverage — What's Already Built

The AP2 framework handles **81% of requirements** across all 10 use cases. Here is what exists today and what needs to be added.

### Core Infrastructure ✅

| Component | What It Does | File |
|-----------|--------------|------|
| DIDComm Messaging | Agents communicate securely | `app/didcomm_messaging.py` |
| Verifiable Credentials | Authorization & delegation | `app/services/vc_service.py` |
| Mandate System | Intent → Cart → Payment flow | `app/routes/mandates.py` |
| Multi-Agent Orchestration | Chain agents together | `app/routes/multi_agent_a2a.py` |
| Agent Certification | Trust & capability verification | `app/services/agent_verification.py` |
| Scope Enforcement | Payment limits & rules | `app/services/scope_enforcement.py` |
| Fraud Detection | Risk scoring | `app/agent/fraud_agent.py` |
| Payment Processing | Real gateway integration | `app/services/global_payments.py` |
| A2A Server | Dynamic agent registry | `ap2_a2a_server/main.py` |
| Trust Registry | Issuer verification | `app/services/trust_registry.py` |

### Coverage by Use Case

| Use Case | Framework Handles | Need to Build | Time to MVP |
|----------|------------------|---------------|-------------|
| Subscription Management | 90% | Recurring logic | 1 week |
| Corporate T&E | 85% | Approval workflow | 2 weeks |
| SME Procurement | 80% | Negotiation protocol | 2 weeks |
| Healthcare | 75% | Insurance APIs | 1 week |
| Energy Switching | 85% | Recurring logic | 1 week |
| Freelance Escrow | 70% | Escrow + disputes | 2 weeks |
| Insurance Claims | 80% | Claims workflow | 1 week |
| Rental Payments | 85% | Recurring + escrow | 1 week |
| Charitable Giving | 90% | Charity ratings | 1 week |
| Cross-Border B2B | 70% | FX + multi-currency | 3 weeks |

**Average: 81% of requirements already implemented.**

### The Missing 19% — Build Priorities

**Priority 1 — Recurring Mandates** (1 week) — enables Subscriptions, Energy, Rentals
```python
class RecurringMandate(BaseModel):
    frequency: str        # "monthly", "weekly"
    next_execution: datetime
    max_occurrences: int
    auto_renew: bool
```

**Priority 2 — Escrow Logic** (2 weeks) — enables Freelance, Rentals
```python
class EscrowMandate(BaseModel):
    release_conditions: List[str]
    required_signatures: List[str]
    dispute_resolution: str
```

**Priority 3 — Approval Workflows** (2 weeks) — enables Corporate T&E, SME Procurement
```python
class ApprovalMandate(BaseModel):
    requires_approval: bool
    approval_threshold: float
    approver_did: str
```

**Priority 4 — Negotiation Protocol** (2 weeks) — enables SME Procurement, Subscriptions
```python
class NegotiationMessage(BaseModel):
    offer_price: float
    counter_offer: Optional[float]
    accept: bool
    expires_at: datetime
```

**7 weeks of work unlocks all 10 use cases and $181B+ in market opportunity.**
