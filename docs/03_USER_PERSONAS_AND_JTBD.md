# INTELLICLAIM — USER PERSONAS & JOBS-TO-BE-DONE (JTBD)

**Document ID:** DOC-03-UP-JTBD  
**Lifecycle Phase:** Phase 1 (Ideation, Discovery & Business Strategy)  
**Tier:** Tier 1 — The Inception Pack (Foundational Baseline)  
**Target Domain:** Indian Health Insurance Adjudication & TPA Workflows  
**Target Release:** v1.0 Integrated Release (13-Page Role Platform across 14 Routes)  
**Current Status:** Synchronized with Implemented v1.0 Codebase  
**Date:** November 2026  

---

## 1. Executive Overview & Empathy-First Philosophy

Great enterprise software is never built around algorithms alone; it is built around **humans under intense operational pressure**.

In the Indian health insurance ecosystem, claim adjudication is often misunderstood as a cold mathematical calculation. In reality, it is a high-stakes, emotionally charged environment. A delay of 45 minutes can cause an anxious family to miss a hospital discharge window or leave an elderly patient waiting in a wheelchair in a hospital corridor. Conversely, a hurried decision by an exhausted claims officer can release lakhs of rupees to a criminal billing syndicate, driving up insurance premiums for the entire country.

To ensure IntelliClaim succeeds, we must deeply understand the people who will live inside our software every day. This document defines the **User Personas** and their underlying **Jobs-to-be-Done (JTBD)**.

```
                         THE HUMAN STAKEHOLDER ECOSYSTEM
                                        │
       ┌────────────────────────────────┼────────────────────────────────┐
       ▼                                ▼                                ▼
[ Persona 1: Frontline Adjudicator ] [ Persona 2: SIU Fraud Detective ] [ Persona 3: Hospital Desk ]
• Dr. Ramesh Verma (BAMS)            • Pooja Sundaram (Forensics)        • Ankit Sharma (Billing)
• Goal: Speed & Error-Free Review    • Goal: Catch Syndicates & Forgery  • Goal: Fast Discharge Approvals
• Pain: 1-Hour SLA Clock & Fatigue   • Pain: Clever Photoshop & No Proof • Pain: Angry Patients at Counter
```

---

## 2. Persona 1: The Frontline Claim Adjudicator (The Speed Worker)

```
  ┌────────────────────────────────────────────────────────────────────────┐
  │ NAME: Dr. Ramesh Verma                                                 │
  │ AGE: 29 | LOCATION: Bengaluru, Karnataka                              │
  │ ROLE: Senior Medical Claims Adjudicator at a Large TPA (Medi Assist)   │
  │ EDUCATION: Bachelor of Ayurvedic Medicine & Surgery (BAMS)            │
  │ TECHNICAL COMFORT: Moderate (Uses Windows, Excel, and legacy TPA ERPs) │
  └────────────────────────────────────────────────────────────────────────┘
```

### 2.1 Background & Daily Reality

Dr. Ramesh is a trained medical professional who chose a career in health insurance adjudication. Every morning at 9:00 AM, he logs into his TPA claims portal. His queue contains 45 to 65 pending claim files.

* He is evaluated primarily on two metrics: **Turnaround Time (TAT)** and **Error Rate (accuracy)**.
* For cashless claims, he is under extreme pressure from the **IRDAI 1-Hour Mandate**: if a claim sits in his queue for more than 50 minutes, his screen starts flashing red, and his supervisor receives an automated escalation alert.
* By 3:00 PM, after reading through hundreds of skewed, blurry, low-resolution phone photographs of hospital discharge summaries and handwritten doctor prescriptions, his eyes are burning and mental fatigue peaks.

### 2.2 Core Frustrations & Pain Points

1. **The PDF Nightmare:** Ramesh spends 70% of his time not doing medical analysis, but doing clerical grunt work—scrolling through 40-page unstructured PDFs, rotating sideways pages, zooming in to read faded thermal pharmacy receipts, and squinting at doctor handwriting.
2. **Mental Math Fatigue:** For every bill, he must manually calculate:
   * *Is the room rent within the 1% policy sub-limit?*
   * *Did the hospital overcharge for PPE kits and syringes?*
   * *Are the line-item totals mathematically adding up to the grand total?*
3. **The Fear of Unfair Penalties:** Ramesh is terrified of two things:
   * Approving an altered bill that later gets caught in an audit (resulting in a black mark on his performance appraisal).
   * Raising an unnecessary query on an emergency admission that angers the patient and prompts a nasty escalation to the COO.

### 2.3 His Unfiltered Thoughts
>
> *"I have a medical degree, but 80% of my day is spent acting as a human calculator and rotating crooked PDF scans. I have 7 minutes to make a decision on a ₹2,50,000 surgery bill. If I look too closely, I breach the IRDAI 1-hour SLA. If I rush, an edited Photoshop bill slips past me. I just need a tool that does the boring extraction and highlights the red flags immediately."*

### 2.4 How IntelliClaim Empowers Ramesh

* **Instant Table Extraction:** When Ramesh opens a claim, the 40-page PDF is already parsed. All line items (Room Rent, ICU, Diagnostics, Pharmacy) are neatly tabulated on his screen.
* **Color-Coded Visual Alerts:** He doesn't have to search for violations. The copilot highlights room rent in amber (*"Exceeds 1% sub-limit by ₹3,500/day"*), and flags duplicate bill numbers in red.
* **1-Click Pre-Auth Approval:** With one click, the system auto-generates the formal IRDAI-compliant approval letter with itemized deductions pre-filled. Ramesh reviews it in 45 seconds and approves.

---

## 3. Persona 2: The Senior Fraud Investigator (The Detective)

```
  ┌──────────────────────────────────────────────────────────────────────────┐
  │ NAME: Pooja Sundaram                                                     │
  │ AGE: 38 | LOCATION: Mumbai, Maharashtra                                  │
  │ ROLE: Lead Investigator, Special Investigation Unit (SIU), Health Insurer│
  │ EDUCATION: M.Sc. in Forensic Science + Certified Fraud Examiner (CFE)    │
  │ TECHNICAL COMFORT: High (Familiar with digital forensics, data tools)    │
  └──────────────────────────────────────────────────────────────────────────┘
```

### 3.1 Background & Daily Reality

Pooja heads the internal Fraud Investigation Unit at a leading standalone health insurer. She does not look at routine claims; she investigates the top 3% to 5% of suspicious claims escalated by frontline adjudicators or triggered by post-payment forensic audits.

* She deals with organized, sophisticated crime: rogue nursing homes colluding with local agents, fraudsters running "phantom clinics", and rings that submit identical bills to three different insurance carriers.
* She is responsible for preparing legal defense files for the **Insurance Ombudsman** and the **Consumer Disputes Redressal Commission**.

### 3.2 Core Frustrations & Pain Points

1. **The "Photoshop Blindspot":** Frontline adjudicators constantly miss digitally doctored documents. Fraudsters take an authentic ₹12,000 bill, change the number to ₹82,000 using Adobe Acrobat or Photoshop, and re-export it as a PDF. To a tired adjudicator reading plain text, it looks completely legitimate.
2. **Lack of Legal Hard Evidence:** Pooja often "knows" in her gut that a claim is fraudulent (e.g., a patient purportedly admitted for severe pneumonia in an unaccredited clinic with no oxygen bills), but she cannot legally reject it without indisputable forensic proof. If she rejects without hard proof, the Ombudsman overturns the decision and penalizes the insurer.
3. **Siloed Data:** She has no easy way to know if this exact same patient submitted a similar bill to a competing insurance company last month.

### 3.3 Her Unfiltered Thoughts
>
> *"A gut feeling doesn't stand up in court or before the Ombudsman. I need undeniable forensic evidence. Show me the metadata. Show me the pixel compression anomaly where the numbers were altered. Show me that the hospital's ROHINI code doesn't match the address on the letterhead. Give me an audit trail that makes it impossible for the fraudster to deny what they did."*

### 3.4 How IntelliClaim Empowers Pooja

* **Pixel Tamper Heatmaps (ELA):** IntelliClaim provides an interactive forensic viewer. When she toggles Error Level Analysis, any digitally edited text glows bright magenta/cyan against a dark background, proving the file was modified post-generation.
* **Metadata & Digital Stamp Inspector:** The system extracts PDF creation history (e.g., *"Created in Adobe Photoshop 2024 on a Mac"* instead of a hospital billing software export).
* **1-Click Ombudsman Legal Dossier:** Generates a court-ready, timestamped PDF report complete with side-by-side tamper comparisons, policy clause citations, and mathematical variance calculations.

---

## 4. Persona 3: The Hospital Insurance Desk Operator (The Submitter)

```
  ┌────────────────────────────────────────────────────────────────────────┐
  │ NAME: Ankit Sharma                                                     │
  │ AGE: 25 | LOCATION: Meerut, Uttar Pradesh                              │
  │ ROLE: TPA Billing Desk Executive at a 120-bed Private Hospital         │
  │ EDUCATION: B.Com                                                       │
  │ TECHNICAL COMFORT: Basic to Moderate (Uses hospital billing software)  │
  └────────────────────────────────────────────────────────────────────────┘
```

### 4.1 Background & Daily Reality

Ankit sits behind the glass counter of the hospital’s "TPA & Cashless Helpdesk". He is the face of the insurance system to the public.

* When a doctor signs a patient's discharge summary, Ankit compiles the physical file: doctor's clinical notes, indoor nursing charts, diagnostic test slips, and final pharmacy bills.
* He uses a flatbed scanner or his smartphone camera to scan these pages and uploads them to the TPA web portal.
* While he waits for approval, the patient's family members stand right in front of his counter, anxious, impatient, and asking every 10 minutes: *"Bhaiya, approval aaya kya? (Brother, did the approval come?)"*

### 4.2 Core Frustrations & Pain Points

1. **The Vague Query Cycle:** Two hours after uploading, the TPA sends back a vague, unhelpful query: *"Provide legible indoor case papers"* or *"Justify higher antibiotic dosage."* Ankit has to run upstairs to the 3rd-floor ICU to find the on-duty doctor for clarification, adding another 2 hours of delay.
2. **Bed Blockage:** Under IRDAI rules, a patient cannot be discharged until final claim authorization arrives. Ankit's hospital loses money every hour a bed remains occupied by a discharged patient waiting for paperwork, while emergency patients wait downstairs for open beds.
3. **Arbitrary Deductions:** TPAs often slash ₹20,000 from the bill under vague headings without clear line-item explanations, forcing Ankit to fight with angry patients during bill settlement.

### 4.3 His Unfiltered Thoughts
>
> *"Patients think I am the one delaying their discharge. They scream at me at the counter while I am just waiting for the TPA to reply. If the scan is blurry or if a doctor's signature is missing, tell me right when I upload! Don't make me wait two hours just to tell me page 4 was unreadable."*

### 4.4 How IntelliClaim Empowers Ankit (Indirectly & via Portal Feedback)

* **Pre-Upload Quality Guardrails:** When Ankit uploads files, IntelliClaim instantly runs a 5-second quality check: *"Warning: Page 3 (Discharge Summary) is skewed or illegible. Please re-upload before submitting."*
* **Rapid Turnaround:** Because the TPA adjudicator can review the claim in 4 minutes instead of 50 minutes, Ankit gets the final approval letter within 30 minutes of discharge, freeing hospital beds and delighting patients.
* **Transparent Deduction Breakdown:** The approval letter clearly itemizes deductions against standard CGHS benchmark ceilings, so Ankit can explain deductions to the family calmly without arguments.

---

## 5. Persona 4: The TPA Operations Head / Compliance Officer (The Overseer)

```
  ┌────────────────────────────────────────────────────────────────────────┐
  │ NAME: Vikram Malhotra                                                  │
  │ AGE: 47 | LOCATION: Gurugram, Haryana                                  │
  │ ROLE: Chief Operating Officer (COO) at a National TPA                  │
  │ EDUCATION: MBA (Operations) + Bachelor of Engineering                  │
  │ TECHNICAL COMFORT: Strategic / Executive Dashboards                    │
  └────────────────────────────────────────────────────────────────────────┘
```

### 5.1 Background & Daily Reality

Vikram is responsible for the overall operational efficiency, staffing budgets, and regulatory compliance of over 800 claim adjudicators across 4 regional processing hubs in India.

* He reports directly to the Board of Directors and represents the TPA during annual regulatory audits conducted by the **Insurance Regulatory and Development Authority of India (IRDAI)**.
* He operates under strict contractual SLAs with 15 major insurance companies: if his team fails to maintain a 95%+ 1-hour cashless turnaround rate, the insurance carriers impose severe financial penalties and threaten to shift their portfolio to competing TPAs.

### 5.2 Core Frustrations & Pain Points

1. **Seasonal Volume Spikes:** During August–October (monsoon dengue and viral season), daily claim volumes spike by 250%. Vikram cannot hire and train 200 medical doctors for a two-month surge, resulting in catastrophic SLA breaches.
2. **Regulatory Scrutiny & Penalties:** IRDAI's consumer protection focus has zero tolerance for cashless discharge delays. Vikram lives in constant fear of regulatory show-cause notices.
3. **High Attrition:** Frontline adjudicators burn out and quit within 14 months due to repetitive screen strain and high stress, creating continuous recruitment and training costs.

### 5.3 How IntelliClaim Empowers Vikram

* **Live SLA Command Center:** An executive dashboard showing real-time queue health, current SLA breach risks, and regional adjudicator velocity.
* **Elastic Capacity:** Allows his existing workforce to process 3x the volume during peak seasonal surges without hiring panic.
* **Automated IRDAI Compliance Audit Logs:** 100% of claims adjudicated with timestamped, immutable digital logs proving every decision was evaluated within regulatory time limits.

---

## 6. The Jobs-to-be-Done (JTBD) Framework

The Jobs-to-be-Done theory asserts that users do not simply buy products; they **"hire" a product to make progress in a specific life or work situation**.

Below is the formal JTBD mapping for IntelliClaim:

```
                           THE CORE JOBS-TO-BE-DONE ARCHITECTURE
  ┌────────────────────────────────────────────────────────────────────────────────────────┐
  │ JOB STATEMENT FORMULA:                                                                 │
  │ When [Triggering Situation], I want to [Perform Action/Motivation],                    │
  │ So that I can [Achieve Expected Functional, Emotional, and Social Outcome].            │
  └────────────────────────────────────────────────────────────────────────────────────────┘
```

### Job #1: The Fast Cashless Triage Job (Dr. Ramesh Verma)

* **Triggering Situation:** When a 35-page emergency hospital pre-authorization request lands in my queue with an active 60-minute IRDAI countdown clock ticking down,
* **Action / Motivation:** I want the system to instantly extract and validate all bill amounts, room rent limits, and doctor registration details into a clean summary,
* **Expected Outcome (Functional):** So I can verify and approve the cashless admission within 5 minutes without doing manual calculator math or page flipping,
* **Expected Outcome (Emotional):** So I feel calm, confident in my accuracy, and free from the panic of supervisor SLA escalation,
* **Expected Outcome (Social):** So I am recognized as a top-performing, high-velocity adjudicator who consistently hits quarterly performance bonuses.

### Job #2: The Forensic Fraud Interception Job (Pooja Sundaram)

* **Triggering Situation:** When a high-value or repeat claim from a flagged private hospital looks visually clean on paper,
* **Action / Motivation:** I want to run instant pixel-level Error Level Analysis and check duplicate bill hashes across historical records,
* **Expected Outcome (Functional):** So I can immediately discover if invoice amounts, dates, or signatures were digitally altered in Photoshop,
* **Expected Outcome (Emotional):** So I feel vindicated that my professional skepticism is backed by undeniable scientific evidence,
* **Expected Outcome (Social/Legal):** So I can provide an unshakeable, legally defensible audit file that prevents the Insurance Ombudsman or Consumer Court from overturning the claim rejection.

### Job #3: The Frictionless Bed Turnover Job (Ankit Sharma)

* **Triggering Situation:** When a hospitalized patient is clinically discharged and their family is anxiously waiting at my counter,
* **Action / Motivation:** I want to upload the final itemized bills and receive immediate confirmation that the files are legible and complete,
* **Expected Outcome (Functional):** So the final cashless settlement arrives within 30 minutes rather than 3 hours,
* **Expected Outcome (Emotional):** So I am spared the stress of angry patients shouting at my counter,
* **Expected Outcome (Social):** So our hospital maintains an excellent reputation and can free up beds immediately for incoming emergency patients.

### Job #4: The Regulatory Shield & Operational Scale Job (Vikram Malhotra)

* **Triggering Situation:** When claim volumes surge by 200% during seasonal epidemics while IRDAI audits our turnaround times,
* **Action / Motivation:** I want an AI copilot to handle 80% of clerical extraction and tariff benchmarking across my team,
* **Expected Outcome (Functional):** So our organization processes 3x the claim volume without hiring hundreds of temporary staff and achieves a >98% 1-hour SLA compliance rate,
* **Expected Outcome (Emotional):** So I sleep peacefully knowing our TPA will never face regulatory fines or reputational damage,
* **Expected Outcome (Strategic):** So our TPA can pitch insurance carriers with proof that we possess the lowest turnaround time and lowest loss ratio in India.

---

## 7. Customer Journey Map: Before vs. After IntelliClaim

```
┌─────────────────┬──────────────────────────────────────────┬──────────────────────────────────────────┐
│ STAGE           │ THE PAINFUL PAST (MANUAL REVIEW)         │ THE FUTURE (WITH INTELLICLAIM COPILOT)   │
├─────────────────┼──────────────────────────────────────────┼──────────────────────────────────────────┤
│ 1. Ingestion    │ Hospital desk uploads scanned photos.    │ Upload portal pre-checks image quality.  │
│                 │ Pages are rotated, dark, or illegible.   │ Poor scans flagged in 5 seconds.         │
│                 │ Adjudicator wastes 10 mins downloading.  │ Auto-ingested & PII masked in background.│
├─────────────────┼──────────────────────────────────────────┼──────────────────────────────────────────┤
│ 2. Extraction   │ Human manually types bill numbers, room  │ OCR & Layout parser extracts itemized    │
│                 │ rent, and ICU charges into Excel/ERP.    │ table into structured JSON in 15 seconds.│
│                 │ Prone to typos; takes 15 - 20 minutes.   │ Adjudicator sees clean, structured table.│
├─────────────────┼──────────────────────────────────────────┼──────────────────────────────────────────┤
│ 3. Forensics    │ Human glances at total amount. Cannot    │ System runs ELA pixel analysis. Edited   │
│                 │ detect Photoshop edits or altered dates. │ numbers glow bright red on split-screen. │
│                 │ Tampered bills pass through unchecked.   │ Metadata flagged if created in Photoshop.│
├─────────────────┼──────────────────────────────────────────┼──────────────────────────────────────────┤
│ 4. Verification │ Officer flips back and forth to check    │ System auto-checks: 1) Section 45 rules, │
│                 │ policy age, PED waiting period, and      │ 2) 36-mo PED rules, 3) CGHS rate markup. │
│                 │ hospital agreed tariffs manually.        │ Discrepancies highlighted in amber text. │
├─────────────────┼──────────────────────────────────────────┼──────────────────────────────────────────┤
│ 5. Decision     │ Takes 45 - 65 minutes. SLA clock red.    │ Total elapsed time: 4 to 6 minutes.      │
│                 │ Rushed decision, high error risk.        │ 1-Click [Approve], [Query], or [Escalate]│
│                 │ High stress, frequent customer disputes. │ Clean audit sheet generated instantly.   │
└─────────────────┴──────────────────────────────────────────┴──────────────────────────────────────────┘
```

---

## 8. UX & Engineering Directives Implemented from Personas

Every screen in the implemented **13-Page (14-Route) Role Platform** (`frontend/src/App.jsx`, `frontend/src/config/roles.js` & `pages/`) enforces these safety and usability rules:

1. **Calm Editorial Clarity & Zero Keyboard Shortcuts (Safety First):**
   * Claims officers multitask across policy PDFs, chats, and hospital calls. Therefore, **keyboard shortcuts are strictly disabled platform-wide (`Zero Keyboard Shortcuts Active`)** so stray keystrokes never accidentally approve or escalate a multi-lakh payout. Decisions require deliberate clicks and confirmation modals, paired with a persistent 1-Hour `SLA` badge and hover-to-learn jargon explanations (`JargonTooltip.jsx`).
2. **Role-Specific Color Themes, Centered Login Modal & Dedicated Workspaces:**
   * Each authorized staff team signs in through the centered glassmorphic **Login popup modal** on `/` (`/login` redirects cleanly to `/?login=1`) using their whitelist credentials: Claims Officer (**Indigo `#4F50FF`** `/queue` `Claims Queue`, `/workspace` `Claim Review Screen`, `/archive` `Completed Records`, and Officer Fraud Alert Summary on `/forensic-lab`), SIU Investigator (**Amber `#FFAE00`** `/queue` `Flagged Claims Queue`, `/forensic-lab` `Bill Forensic Check`, `/siu-intel` `Linked Claims & Fraud Patterns`, `/archive` `Completed Records`), Hospital TPA Desk (**Coral `#FF6B3D`** `/hospital` `Hospital Cashless Desk`, `/archive` `Completed Records`), and Leadership Executive (**Deep Ocean Teal `#05404A`** `/analytics` `Claims & Savings Overview`, `/admin` `Staff, Registries & Activity Log`, `/queue` oversight).
   * The `Claim Review Screen` uses a crisp **50/50 split** (document viewer on left; Final Payable Summary, Multi-Policy Split, Bill Breakdown with Line-by-Line Bullet Officer Notes, and Timeline on right), while the SIU `Bill Forensic Check` (`/forensic-lab`) displays synchronized side-by-side zoom across Original, Edit Heatmap (`ELA`), Whiteout/Noise View (`CLAHE`), and EXIF inspection.
3. **Plain-English Bullet Findings, Custom Officer Notes & Help System:**
   * Every flagged hospital line item presents bulleted explanations plus a custom **Officer Note** right underneath, alongside interactive newcomer walkthroughs (`/onboarding`) and a searchable User Manual (`/manual`) explaining every button and term.
4. **Data Privacy Guardrails (DPDP Act 2023):**
   * An explicit **"PII Masked / PII Visible"** button keeps Aadhaar, PAN, and patient mobile contacts masked by default (`XXXX-XXXX-8921`) unless explicitly unmasked during identity verification.

---

## 9. Summary & Next Steps

Understanding these four personas guarantees that:

* We build **features people actually use**, rather than theoretical computer science exercises.
* Our upcoming **Product Requirements Document (PRD)** will directly address these specific human pains with concrete technical specifications.

---
*End of Document 03 — User Personas & Jobs-to-be-Done (JTBD).*
