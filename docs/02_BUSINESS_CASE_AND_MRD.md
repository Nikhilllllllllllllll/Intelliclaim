# INTELLICLAIM — BUSINESS CASE & MARKET REQUIREMENTS DOCUMENT (MRD)

**Document ID:** DOC-02-BC-MRD  
**Lifecycle Phase:** Phase 1 (Ideation, Discovery & Business Strategy)  
**Tier:** Tier 1 — The Inception Pack (Foundational Baseline)  
**Target Market:** Indian Health Insurance Ecosystem (TPAs & Health Insurers)  
**Target Release:** v1.0 Integrated Release (13-Page Role Platform across 14 Routes + Statutory & Multi-Policy Copilot)  
**Current Status:** Synchronized with Implemented v1.0 Codebase  
**Date:** November 2026  

---

## 1. Strategic Business Context & Executive Pitch

### 1.1 The Indian Health Insurance Landscape (2026 Snapshot)

The Indian health insurance sector is experiencing unprecedented growth. Driven by post-pandemic awareness, the expansion of corporate group health covers, and government initiatives like Ayushman Bharat (PM-JAY), the Gross Written Premium (GWP) of health insurance in India has crossed **₹1,25,000 Crore ($15 Billion+)**, growing at a Compound Annual Growth Rate (CAGR) of over 22%.

However, profitability is razor-thin. Most Indian health insurers operate with a **Combined Ratio between 98% and 108%**, meaning they pay out more in claims, hospital bills, and operational expenses than they collect in policy premiums. Underwriting profits are virtually non-existent; insurers stay afloat almost entirely on investment income from their capital float.

```
                   WHERE DOES A ₹100 HEALTH PREMIUM GO IN INDIA?
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │ [████████████████████████████████████████████████████] Claims Paid: ₹85 - 92│
  │ [███████████████] Operating Expenses & TPA Commissions: ₹12 - 16            │
  │ [█████] Underwriting Deficit / Barely Breakeven: -(₹2) to +₹1               │
  └─────────────────────────────────────────────────────────────────────────────┘
   *Inside the ₹85 - 92 paid in claims, an estimated ₹8 - 14 is lost to Fraud, 
    Waste, and Abuse (FWA).*
```

### 1.2 The Silent Hemorrhage: Fraud, Waste, and Abuse (FWA)

Industry data from the General Insurance Council (GIC) and FICCI reveals that **10% to 15% of all health insurance claim payouts in India are fraudulent, abusive, or inflated**. This translates to an annual financial leakage exceeding **₹15,000 Crore ($1.8 Billion)**.

This financial loss does not come from a single type of crime. It is divided into four distinct categories:

1. **Systematic Tariff & Room Rent Inflation (45% of leakages):** Hospitals billing ₹12,000/day for standard rooms, overcharging for consumables (gloves, syringes, PPE), or charging VIP rates for routine procedures.
2. **Medical Waste & Unnecessary Investigations (25% of leakages):** Ordering batteries of high-end CT scans, MRIs, and blood panels for minor conditions that could be treated as daycare, purely to exhaust the patient's sum insured.
3. **Forged, Altered, and Tampered Documents (15% of leakages):** Patients and rogue billing desks modifying genuine PDF invoices—changing dates to beat waiting periods, inflating totals in Photoshop, or forging doctor signatures and hospital stamps.
4. **Phantom Admissions & Impersonation (15% of leakages):** Paper admissions where a patient was never actually hospitalized, or claims submitted under an insured family member's name for an uninsured individual.

### 1.3 The Cost of Doing Nothing

If an insurer or TPA continues relying on manual human adjudication:

* **Direct Loss:** Continued financial leakage of 10%–15% of claim disbursements.
* **Regulatory Fines:** Under the new IRDAI 2024 Master Circular, failure to adhere to the **1-Hour Cashless Pre-Authorization SLA** triggers customer grievance penalties, mandatory interest payments to policyholders, and potential suspension of network empanelments.
* **Premium Escalation:** Insurers are forced to hike health policy premiums by 15%–20% every year to cover fraud losses, driving price-sensitive middle-class consumers away from purchasing health insurance.

---

## 2. The TPA Business Model & Pain Points

To build a product that sells itself, we must understand the unit economics of our primary customer: **The Third-Party Administrator (TPA)**.

### 2.1 How TPAs Make Money

In India, TPAs (such as Medi Assist, Vidal Health, Paramount, Heritage, and Family Health Plan) are licensed by IRDAI to service claims.

* Insurance companies pay TPAs a service fee ranging from **3.0% to 5.5% of total settled claim value**, or a fixed administrative fee of **₹350 to ₹650 per processed claim**.
* TPAs run high-volume, low-margin operations. Their biggest expenditure is **human labor**: hiring hundreds of medical graduates (BAMS, BHMS, MBBS, BDS) and claim processors to manually read hospital bills.

### 2.2 The Unit Economics of Manual Adjudication

* An average TPA medical claim officer earns **₹35,000 to ₹50,000 per month**.
* A human officer can thoroughly review **25 to 35 claims per day** before mental fatigue sets in.
* The operational cost of human adjudication is roughly **₹120 to ₹180 per claim file**.
* During seasonal epidemics (monsoon dengue, malaria spikes) or policy renewal seasons, claim volumes triple. TPAs cannot hire and train doctors in two weeks; backlog explodes, and the 1-hour SLA is breached systematically.

### 2.3 The Adjudicator’s Daily Nightmare

```
                      THE ADJUDICATOR'S TIME DILEMMA
┌────────────────────────────────────────────────────────────────────────┐
│  TOTAL TIME BUDGET: 60 MINUTES (IRDAI Strict Mandate)                  │
├────────────────────────────────────────────────────────────────────────┤
│  • Download 35-page PDF from hospital portal:                4 mins    │
│  • Manually read messy doctor handwriting:                   8 mins    │
│  • Check policy vintage, waiting periods, PED clauses:       6 mins    │
│  • Cross-check hospital bill line-items against tariffs:    18 mins    │
│  • Look for potential duplicate claims in old files:         7 mins    │
│  • Type out manual approval/query notes:                     9 mins    │
├────────────────────────────────────────────────────────────────────────┤
│  TOTAL REQUIRED TIME: 52 MINUTES PER CLAIM                             │
│  REALITY: 1 officer has 8 claims in queue at any moment.               │
│  RESULT: Officers rush, skim pages, and miss fraud to beat the clock.  │
└────────────────────────────────────────────────────────────────────────┘
```

**IntelliClaim cuts this 52-minute manual workflow down to under 5 minutes.**

---

## 3. Financial Justification & Return on Investment (ROI) Model

Here is the concrete mathematical business case for a mid-sized Indian health insurer or large TPA handling **500,000 claims per year**:

### 3.1 Financial Simulation

_________________________________________________________________________________________________________________________________________________
| Metric                              | Manual Processing           | With IntelliClaim Copilot   | Annual Impact / Savings                     |
|_**_**************************_******|**(Current Baseline)********_|****___________________******|********_************************************|
| **Annual Claims Processed**         | 500,000 claims              | 500,000 claims              | —                                           |
| **Average Claim Amount**            | ₹40,000                     | ₹40,000                     | —                                           |
| **Total Claim Payouts**             | ₹2,000 Crore ($240 Million) | ₹2,000 Crore ($240 Million) | —                                           |
| **Estimated FWA Leakage (6%)**      | ₹120 Crore ($14.4 Million)  | ₹40 Crore ($4.8 Million)    | **₹80 Crore ($9.6M) Net Leakage Prevented** |
| **Average Adjudication Time**       | 50 minutes / claim          | 6 minutes / claim           | **88% Reduction in Turnaround Time**        |
| **Claims Handled per Officer/Day**  | 30 claims                   | 90 claims                   | **3x Increase in Adjudicator Productivity** |
| **IRDAI 1-Hour SLA Breach Rate**    | 16% (80,000 delayed claims) | 1.2% (6,000 edge cases)     | **92% Reduction in Compliance Breaches**    |
| **Adjudication Labor Cost / Claim** | ₹150                        | ₹45 (Assisted by AI)        | **₹5.25 Crore Labor Overhead Saved**        |
|************************************_|****_________________________|****************************_|**___________________________________________|

### 3.2 The Bottom Line (Payback Period)

* **Total Value Delivered Annually:** **₹85.25 Crore** (combining ₹80 Crore in fraud/leakage recovery + ₹5.25 Crore in operational labor savings).
* **Cost of Software:** Even if IntelliClaim charges a SaaS fee of ₹25 per processed claim (₹1.25 Crore/year), the customer gets an **ROI of over 6,700% (68x return)**.
* **Payback Period:** Less than **14 operating days**.

---

## 4. Market Sizing: TAM, SAM, and SOM

```
                       INTELLICLAIM MARKET SIZING (INDIA FOCUS)
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │ TOTAL ADDRESSABLE MARKET (TAM)                                              │
  │ Global Healthcare InsurTech & Fraud Analytics Spend                         │
  │ ₹96,000 Crore ($11.5 Billion)                                               │
  ├─────────────────────────────────────────────────────────────────────────────┤
  │   SERVICEABLE ADDRESSABLE MARKET (SAM)                                      │
  │   Indian Health Insurance Tech & Claims Automation Spend                    │
  │   ₹1,800 Crore ($215 Million)                                               │
  ├─────────────────────────────────────────────────────────────────────────────┤
  │     SERVICEABLE OBTAINABLE MARKET (SOM)                                     │
  │     Top 12 Indian TPAs + 6 Standalone Private Health Insurers               │
  │     ₹140 Crore ($17 Million Annual Recurring Revenue)                       │
  └─────────────────────────────────────────────────────────────────────────────┘
```

1. **TAM (Total Addressable Market):** Global spend on healthcare claims adjudication, fraud detection, and payment integrity software (~$11.5 Billion by 2028).
2. **SAM (Serviceable Addressable Market):** Annual software and claims tech budget of Indian general and health insurers and TPAs (~₹1,800 Crore).
3. **SOM (Serviceable Obtainable Market — Beachhead Target):** The top 12 licensed TPAs (who control 75% of Indian health claims) and 6 Standalone Health Insurers (Star Health, Care, Niva Bupa, Aditya Birla, ManipalCigna, Narayana Health Insurance). Capturing just 10% of this beachhead yields **₹14 Crore ($1.7M) in ARR**.

---

## 5. Market Requirements: Customer Segments & Profiles

IntelliClaim addresses three distinct enterprise buyer personas within the Indian insurance ecosystem:

```
                            CUSTOMER SEGMENTATION MATRIX
                                         │
        ┌────────────────────────────────┼────────────────────────────────┐
        ▼                                ▼                                ▼
[ Segment 1: The TPA ]          [ Segment 2: SAHI Insurers ]     [ Segment 3: Multi-Line GI ]
• Medi Assist, Vidal, Paramount • Star Health, Care Health       • ICICI Lombard, HDFC ERGO
• Priority: 1-Hr SLA & Speed    • Priority: Loss Ratio & Fraud   • Priority: Scalable Enterprise API
• Buying Decision: COO / Ops VP • Buying Decision: Head of Claims• Buying Decision: Chief Risk Officer
```

### Segment 1: Third-Party Administrators (TPAs)

* **Examples:** Medi Assist, Vidal Health, Paramount TPA, Heritage Health.
* **Core Motivation:** Volume processing, SLA adherence, reducing headcount strain, avoiding hospital disputes.
* **What they need most:** The **SLA Countdown Timer**, instant OCR line-item extraction, and pre-drafted query generation.

### Segment 2: Standalone Health Insurers (SAHIs)

* **Examples:** Star Health, Care Health Insurance, Niva Bupa, Aditya Birla Health.
* **Core Motivation:** Slashing their Claim Loss Ratio by 3%–5% to achieve underwriting profitability; having rock-solid legal evidence when denying fraudulent claims.
* **What they need most:** **Pixel Tamper Forensics (ELA)**, CGHS tariff benchmarking, and **Section 45 legal audit sheets**.

### Segment 3: Multi-Line General Insurers (GIs)

* **Examples:** ICICI Lombard, HDFC ERGO, Bajaj Allianz, Tata AIG.
* **Core Motivation:** Seamless REST API connectivity into existing core insurance systems (Guidewire, SAP, or custom microservices).
* **What they need most:** Headless API endpoints, enterprise role-based access control, and ISO/DPDP-compliant data residency.

---

## 6. Functional Market Requirements (What the Product MUST Do)

To satisfy the market, IntelliClaim must fulfill the following functional requirements:
________________________________________________________________________________________________

| ID | Requirement Category | Description & Market Justification | Priority |
| :--- | :--- | :--- | :--- |
| **FMR-01** | Multi-Page PDF & Image Ingestion | Must ingest multi-page scanned PDFs, smartphone photos (JPG/PNG), and high-res documents. Scans in India are often skewed, low-contrast, or photographed under bad hospital lighting. | **P0 (Critical)** |
| **FMR-02** | Intelligent Medical Bill OCR | Extract patient details, hospital name, dates, diagnosis, and an itemized table of charges (Room Rent, ICU, Pharmacy, Diagnostics, Procedures) into structured JSON. | **P0 (Critical)** |
| **FMR-03** | 4-Layer Pixel Tampering & EXIF Forensics | Run Vectorized ELA with DQT Quality Calibration, Structural Border Masking, CLAHE Noise Residual Shield (catching WhatsApp `Q=68` flattening), and Raw-Upload EXIF metadata inspection. | **P0 (Implemented v1.0)** |
| **FMR-04** | Duplicate & Cross-Policy Detection | Compute SHA-256 document/invoice fingerprints plus person-event cross-policy tracking (`module_d_validators.py`) against SQLite-persisted records to stop both duplicate payouts and undisclosed multi-policy double dipping. | **P0 (Implemented v1.0)** |
| **FMR-05** | CGHS Tariff, Room Tiers & Multi-Policy Math | Compare hospital line items against **44 CGHS rates** stored in SQLite, enforce `1% SI` / `2% ICU` caps and **Room Tier Downgrades** (`General Ward` vs `Single Private`), plus coordinate **Multi-Policy Contribution vs. 100% Life/PA Stacking**. | **P0 (Implemented v1.0)** |
| **FMR-06** | Statutory, Clinical & Mishap Rules | Check IRDAI 1-hour SLA, Section 45 (3-year rule), 30-day/24-month/36-month waiting periods (with accident/Day-Care waivers), 38 `ICD-10` clinical pathways, RTA Police MLC/FIR, Intoxication exclusions, and Hospital Surgical "Never Events". | **P0 (Implemented v1.0)** |
| **FMR-07** | Glass-Box Line-by-Line Explainability | Display deterministic **bulleted findings and custom Officer Notes** per hospital bill line item plus hover-to-learn jargon explanations (`JargonTooltip`) — zero unexplainable black-box scores. | **P0 (Implemented v1.0)** |
| **FMR-08** | 13-Page (14-Route) Role Portal & Safe Workbench | Role-colored web app (Indigo Officer, Amber SIU, Coral Hospital, Teal Leadership) featuring a centered Login popup modal on `/` (`/login` redirects to `/?login=1`), **50/50 Claim Review Screen**, **Claims Queue**, **Completed Records**, **Bill Forensic Check**, **Linked Claims & Fraud Patterns**, **Hospital Cashless Desk**, **Claims & Savings Overview**, **Staff, Registries & Activity Log**, **Privacy & Compliance**, Role Tour, Searchable User Manual, and **Zero Keyboard Shortcuts** (click-only modals). | **P0 (Implemented v1.0)** |
| **FMR-09** | DPDP Act Data Sanitization | Automatically mask Aadhaar numbers and contact phones (`PII Masked`) with explicit officer-controlled toggle before revealing personal data. | **P1 (Implemented v1.0)** |
| **FMR-10** | Settlement PDF & Ombudsman Dossier | Stream official 1-page A4 PDF Settlement Authorization Letters and export Ombudsman Forensic Defense Dossiers citing exact statutory clauses and image overlays. | **P1 (Implemented v1.0)** |

---

## 7. Non-Functional Market Requirements (Performance & Security)

* **NFMR-01 (Speed & Latency):** Full OCR extraction, tamper analysis, and risk scoring must complete in **< 30 seconds** for a standard 10-page claim file.
* **NFMR-02 (High Availability):** **99.9% uptime**. Cashless admissions occur 24 hours a day, 365 days a year across emergency departments.
* **NFMR-03 (Data Residency & DPDP Compliance):** Zero patient data can leave Indian territorial jurisdiction. All databases and cloud processing must reside in Indian data centers (e.g., AWS Mumbai / Azure Pune).
* **NFMR-04 (False Positive Threshold):** The system must maintain a **false positive rate below 4%**. An automated tool that constantly flags genuine emergency claims will be turned off by adjudicators within 48 hours.

---

## 8. Commercialization & Monetization Model

To capture market share rapidly, IntelliClaim will offer two flexible pricing tiers:

```
                       COMMERCIAL MONETIZATION OPTIONS
                                      │
           ┌──────────────────────────┴──────────────────────────┐
           ▼                                                     ▼
[ Model 1: Pay-Per-Claim (SaaS) ]             [ Model 2: Annual Enterprise License ]
• ₹20 - ₹35 per processed claim               • ₹35 Lakh - ₹75 Lakh annual flat fee
• Zero upfront capital investment             • Unlimited claim processing
• Ideal for mid-sized TPAs                    • Dedicated VPC deployment
• Revenue scales directly with volume         • Ideal for large insurers (Star, Care)
```

### Go-To-Market (GTM) Strategy

1. **Phase 1 (Pilot Beachhead):** Partner with 1 progressive mid-sized TPA (e.g., handling 50,000 claims/month) for a 60-day sandbox trial. Offer the copilot on a shadow mode: human officers review as usual while IntelliClaim runs in the background to measure how many fraudulent claims it catches that humans missed.
2. **Phase 2 (TPA Expansion):** Publish the verified case study showing a 4% drop in loss ratio and an 80% reduction in SLA breaches. Use this case study to pitch top-tier TPAs and Standalone Health Insurers.
3. **Phase 3 (Enterprise Direct):** License the core engine directly into private health insurers' core claims workflows.

---

## 9. Business Risks & Mitigation Strategies

____________________________________________________________________________________________________________________________
| Risk Category   | Specific Risk                                                            | Impact | Mitigation Strategy |
|_****************|****************______________________________________________________****|****__**|**___________________|
| **Operational** | Adjudicator resistance (fear of AI replacing their jobs).                | High   | Position IntelliClaim as a **"Copilot"**, not a replacer. Show adjudicators that it eliminates boring data entry and helps them hit their speed bonuses without working overtime. |
| **Technical**   | Terrible scan quality (crumpled bills, faded ink from thermal printers). | Medium | Use specialized OpenCV image pre-processing (adaptive thresholding, deskewing, contrast enhancement) before OCR. |
| **Regulatory**  | IRDAI modifies claim norms or waiting periods.                           | Low    | Build a **Declarative Rule Engine** where policy rules and waiting periods are stored as configurable JSON schemas, not hardcoded into software code. |
| **Market** | Incumbent software vendors (e.g., core insurance ERPs) building native OCR.   | Medium | ERP vendors build generic workflows; they do not have visual pixel forensics (ELA) or Indian CGHS benchmark comparisons. Our specialized depth is our moat. |

---

## 10. Summary & Sign-Off

The business case for IntelliClaim is airtight:

1. **The Market Demand is Urgent:** Insurers are losing ₹15,000+ Crore to fraud while under severe regulatory pressure to process cashless claims in 60 minutes.
2. **The Unit Economics are Compelling:** Delivering an ROI exceeding 60x with a payback period of under 2 weeks makes the software an essential operational tool rather than an optional luxury.
3. **The Roadmap is Clear:** Solving the TPA cashless chokepoint establishes our presence, opening the door to enterprise insurer contracts, motor claims, and national health exchange (HCX) protocols.

---
_End of Document 02 — Business Case & Market Requirements Document (MRD)._
