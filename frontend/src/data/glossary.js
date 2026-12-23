// Plain-English Dictionary of All Insurance, Regulatory, and Forensic Terms

export const GLOSSARY_TERMS = {
  'SLA': {
    title: 'Service Level Agreement (IRDAI 1-Hour Rule)',
    meaning: 'The strict legal time limit within which an insurer must decide a hospital cashless pre-authorization request.',
    why: 'Under IRDAI 2024 rules, initial cashless requests should be answered within 1 hour so patients are not left waiting at discharge counters.'
  },
  'SLA Urgency Bar': {
    title: 'SLA Urgency Bar (Clickable Timer Filter)',
    meaning: 'A live 3-row timer meter showing how many claims are Urgent (<15m left), Moderate (15–30m left), or Comfortable (30m+ left).',
    why: 'Clicking any row filters the Claims Queue immediately so Officers pick up urgent hospital requests first.'
  },
  'IRDAI': {
    title: 'Insurance Regulatory and Development Authority of India',
    meaning: 'India’s national government insurance watchdog that sets rules for policyholders, insurers, and TPAs.',
    why: 'Every tariff cut, exclusion, and settlement letter generated here strictly follows IRDAI 2024 Master Circular guidelines.'
  },
  'ABDM HCX': {
    title: 'Ayushman Bharat Digital Mission — Health Claims Exchange',
    meaning: 'India’s national digital highway connecting hospitals and insurance companies to exchange claim bills automatically.',
    why: 'Allows hospitals to send electronic bills directly to IntelliClaim and receive instant pre-auth vouchers without emailing PDFs.'
  },
  'ROHINI': {
    title: 'Registry of Hospitals in Network of Insurance',
    meaning: 'A unique 13-digit government identification number issued to every verified hospital in India.',
    why: 'Proves the hospital is genuine and part of our empanelled cashless network, stopping payouts to fake clinics.'
  },
  'NMC': {
    title: 'National Medical Commission',
    meaning: 'India’s official registry of licensed medical doctors and surgeons.',
    why: 'We cross-check every doctor’s license number and name to stop fraudsters using cancelled licenses or stolen identities.'
  },
  'Section 45': {
    title: 'Section 45 of the Insurance Act, 1938 (3-Year Cap)',
    meaning: 'A powerful Indian consumer protection law: once a health policy is active for 3+ continuous years, an insurer CANNOT reject a claim for old/pre-existing diseases or past form mistakes.',
    why: 'To legally question such a claim, the insurer must prove deliberate document forgery — which is why our pixel forensics exist.'
  },
  '1% SI Rule': {
    title: '1% Sum Insured Room Rent Cap',
    meaning: 'Most standard policies allow a maximum daily room charge equal to 1% of the total policy coverage (e.g., ₹5,000/day on a ₹5 Lakh policy; 2% for ICU).',
    why: 'If a patient chooses a costlier room, standard policies apply a proportional reduction across associated surgeon and OT fees.'
  },
  'Proportional Reduction': {
    title: 'Proportionate Deduction (IRDAI Clause)',
    meaning: 'When a hospital room costs more than the policy limit, surgery and anesthesia charges are scaled down by the same ratio.',
    why: 'Prevents manual math errors by calculating the exact fair scaling factor automatically.'
  },
  'ICD-10': {
    title: 'International Classification of Diseases (10th Revision)',
    meaning: 'Standard global medical diagnosis codes (like K35.80 for Acute Appendicitis).',
    why: 'Helps IntelliClaim verify that billed medicines and surgeries match the patient’s actual diagnosis.'
  },
  'CGHS': {
    title: 'Central Government Health Scheme Benchmarks',
    meaning: 'Official reference rates published by the Indian government for standard surgeries and medical procedures.',
    why: 'Helps spot excessive hospital price markups cleanly during Ombudsman or arbitration reviews.'
  },
  'LOS': {
    title: 'Length of Stay',
    meaning: 'The actual number of days between hospital admission and discharge dates.',
    why: 'Catches billing inflation where a hospital charges for 7 room nights when the discharge summary confirms a 2-day stay.'
  },
  'ELA': {
    title: 'Error Level Analysis',
    meaning: 'A forensic photo test that re-saves an image and compares compression differences across blocks.',
    why: 'If someone pasted a higher bill amount in Photoshop, those edited pixels shine brightly while genuine text remains uniform.'
  },
  'DQT': {
    title: 'JPEG Quantization Table Quality',
    meaning: 'The hidden compression fingerprint saved inside a JPEG file by the original scanner or editing app.',
    why: 'Calibrates our tampering scanner so ultra-clean hospital scans don’t trigger false alarms.'
  },
  'CLAHE': {
    title: 'Contrast Limited Adaptive Histogram Equalization',
    meaning: 'An image balancing step that levels out uneven shadows or scanner lighting.',
    why: 'Helps our Noise Shield spot digital whiteout boxes even on poorly lit smartphone photos.'
  },
  'SIU': {
    title: 'Special Investigation Unit',
    meaning: 'The specialist fraud team that investigates confirmed tampered documents, ghost doctors, and suspicious hospital rings.',
    why: 'Claims with high tampering confidence are escalated cleanly to SIU officers with a dedicated Forensic Lab.'
  },
  'DPDP': {
    title: 'Digital Personal Data Protection Act, 2023',
    meaning: 'India’s data privacy law requiring Aadhaar numbers and personal phone contacts to be masked on screen.',
    why: 'Keeping PII Masked protects patient privacy during routine claim checks.'
  },
  'Posology': {
    title: 'Medication Dosage vs. Stay Consistency',
    meaning: 'Checking whether the quantity of vials or tablets billed is physically reasonable for how many days the patient stayed.',
    why: 'Flags extreme overbilling such as 30 heavy antibiotic injections billed for a 2-day admission.'
  },
  'Ombudsman Dossier': {
    title: 'Insurance Ombudsman Legal Defense Dossier',
    meaning: 'A tamper-proof report bundling zoomed forensic proof, metadata signatures, and statutory math.',
    why: 'Protects the insurer cleanly if a hospital or claimant challenges a fraud rejection before the Insurance Ombudsman.'
  },
  'TPA': {
    title: 'Third-Party Administrator',
    meaning: 'Licensed intermediary organizations that process hospital claims on behalf of insurance companies.',
    why: 'IntelliClaim is built specifically for TPA adjudicators and insurer claims desks.'
  },
  'Contribution Clause': {
    title: 'IRDAI Multi-Policy Contribution Clause',
    meaning: 'When a patient holds multiple Health Indemnity policies and claims for one hospital bill, insurers split the admissible bill pro-rata by Sum Insured so total payout never exceeds 100% of actual medical cost.',
    why: 'Prevents profiting off one hospital bill across policies, while Life and Personal Accident policies still stack 100% independently.'
  },
  'Waiting Period': {
    title: 'IRDAI 30-Day & 24-Month Waiting Periods',
    meaning: 'New policies exclude normal illnesses during the first 30 days (always waived for Accidents!) and specific slow-growing illnesses (Cataract, Hernia, Joint Replacement, Gallstones) for 24 months.',
    why: 'Stops people from buying insurance after already developing an illness just before elective surgery.'
  },
  'Never Event': {
    title: 'In-Hospital Surgical Never-Event / Blunder',
    meaning: 'Serious preventable medical errors on hospital premises (e.g., retained surgical sponge, wrong-site surgery, incompatible blood transfusion).',
    why: 'Hospital must absorb corrective costs — the insurer and patient should not be billed twice for hospital negligence.'
  },
  'MLC': {
    title: 'Medico-Legal Certificate / Police FIR',
    meaning: 'An official hospital and police record required for Road Traffic Accidents (RTA), falls, burns, or poisoning injuries.',
    why: 'Confirms accidental trauma eligibility (waiving the 30-day wait) and screens for intoxication exclusions.'
  },
  'OCR': {
    title: 'Optical Character Recognition (Offline Text Reader)',
    meaning: 'Software that reads typed or printed text inside a photo or PDF hospital bill without human re-typing.',
    why: 'IntelliClaim runs RapidOCR and PyMuPDF offline on private servers so patient bills and Aadhaar never leak to public AI APIs.'
  },
  'EXIF': {
    title: 'Exchangeable Image File Metadata',
    meaning: 'Hidden technical stamp inside a file recording which camera, scanner, or software (like Adobe Photoshop) saved it.',
    why: 'Helps fraud investigators spot when an ordinary hospital scan was edited in photo software before submission.'
  },
  'Schedule I': {
    title: 'IRDAI Schedule I Non-Payable List',
    meaning: 'India’s official list of disposable non-medical items (gloves, cotton, tissue boxes, patient gowns, toiletries) excluded under standard health policies.',
    why: 'Separating these items automatically avoids confusion and makes deductions transparent to patients and hospitals.'
  },
  'PII': {
    title: 'Personally Identifiable Information',
    meaning: 'Sensitive private details like Aadhaar numbers, PAN cards, and personal mobile numbers that directly identify a patient.',
    why: 'Under India’s DPDP Act 2023, PII stays hidden behind masked characters during routine bill checks.'
  },
  'RBAC': {
    title: 'Role-Based Access Control',
    meaning: 'Security permissions ensuring each user account only opens the screens and patient data required for its job.',
    why: 'A hospital desk can only inspect its own patients’ bills, while fraud labs and company governance stay locked to specialists.'
  },
  'Signed Insurance Doc': {
    title: 'Signed Insurance Claim Document',
    meaning: 'The original insurance claim form signed by the patient (or family) that the hospital must upload along with the hospital bill.',
    why: 'Proves the patient actually consented to the claim and prevents someone else from using another person’s policy.'
  },
  'Identity Match': {
    title: 'Patient Identity Match Gate',
    meaning: 'An automatic check comparing the patient’s name on the hospital bill against the Signed Insurance Doc and policy record.',
    why: 'If the document is missing or names do not match, the claim is blocked before it ever enters the Claims Queue.'
  },
  'Pre-Authorization': {
    title: 'Cashless Pre-Authorization',
    meaning: 'The insurer’s written approval promising to pay the eligible medical amount directly to a network hospital.',
    why: 'Allows patients to get treated and discharged without paying the entire hospital bill from their own pocket.'
  },
  'Voucher ID': {
    title: 'Cashless Authorization Voucher ID',
    meaning: 'A unique confirmation number generated automatically once a Claims Officer clicks Approve Cashless.',
    why: 'Acts as the official proof of payment approval for both the hospital billing desk and the patient family.'
  },
  'Completed Records': {
    title: 'Completed Records Archive',
    meaning: 'The locked, read-only history page where every Approved and Totally Rejected claim moves after a final decision.',
    why: 'Keeps the active Claims Queue clean while letting teams view old claims, download PDFs, or export CSV reports anytime.'
  },
  'Review Status': {
    title: 'Claim Review Status Badge',
    meaning: 'A plain-English tag showing exactly where a claim stands right now (such as Looks Clean, Deductions Applied, Enquired Hospital, or Hospital Replied).',
    why: 'Helps Officers spot in one glance which claims are ready for approval, waiting on the hospital, or held for SIU.'
  },
  'Fraud Confidence Score': {
    title: 'Fraud Confidence Score (%)',
    meaning: 'A simple percentage shown inside Fraud Alert Summary estimating how strongly a bill shows signs of editing or tampering.',
    why: 'A high score warns Officers not to approve payout and to send the claim straight to the SIU Fraud Team.'
  },
  'Phantom Billing': {
    title: 'Phantom Billing',
    meaning: 'Charging the insurer for lab tests, room nights, medicines, or implants that were never actually given to the patient.',
    why: 'One of the most common reasons Officers quick-flag a Hospital Replied claim to the SIU Fraud Team.'
  },
  'Patient–Hospital Collusion': {
    title: 'Patient–Hospital Collusion',
    meaning: 'When a hospital and patient work together to exaggerate stay length, diagnosis, or bill amounts to claim extra money.',
    why: 'Requires immediate payout freeze and full SIU investigation across linked bills and records.'
  },
  'Co-Pay': {
    title: 'Policy Co-Payment (%)',
    meaning: 'A fixed percentage of the admissible medical bill that the policyholder agrees to pay from their own pocket (common in senior plans).',
    why: 'Deducted automatically after calculating eligible room and tariff rules.'
  },
  'Deductible': {
    title: 'Annual Policy Deductible',
    meaning: 'A fixed rupee amount the policyholder must pay first before the insurance policy starts paying (common in top-up plans).',
    why: 'Reduces the final payable amount accurately so patients and hospitals see clear math.'
  }
};

export const CLAIM_STATUS_GUIDE = [
  {
    badge: 'Looks Clean ✅',
    tone: 'bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]',
    meaning: 'Bill totals match, no editing was detected, and the full claimed amount fits within policy rules.',
    nextStep: 'Claims Officer checks patient details and clicks Approve Cashless.',
  },
  {
    badge: 'Deductions Applied',
    tone: 'bg-[#FFFDF5] text-[#92400E] border-[#F3D798]',
    meaning: 'Genuine bill, but some items are reduced (such as room rent above the 1% limit or non-payable consumables).',
    nextStep: 'Officer reviews each cut inside Bill Breakdown, adjusts if needed, then approves the lower payable amount.',
  },
  {
    badge: 'Enquired Hospital',
    tone: 'bg-[#FFF8E6] text-[#B45309] border-[#F3D798]',
    meaning: 'The Officer paused payout and asked the hospital for missing documents or clearer details.',
    nextStep: 'Approval stays locked while waiting. Hospital replies from its Query Inbox; Officer may click Update Query if needed.',
  },
  {
    badge: 'Hospital Replied',
    tone: 'bg-[#E9E8FD] text-[#3A3BE0] border-[#C7C8FA]',
    meaning: 'The hospital answered the query and uploaded the requested supporting proof.',
    nextStep: 'Officer compares What We Asked vs Hospital Reply, then Approves, sends a follow-up Query, or flags a Quick SIU reason.',
  },
  {
    badge: 'Suspicious 🚩 (Requires Fraud Review)',
    tone: 'bg-[#FFF2F1] text-[#D9383A] border-[#FACAC4]',
    meaning: 'Possible tampering, edited amount, cancelled doctor license, or non-network facility alert was triggered.',
    nextStep: 'Payout is frozen. Sent to SIU Fraud Investigators for deep inspection inside the Forensic Lab.',
  },
  {
    badge: 'Cleared by SIU',
    tone: 'bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]',
    meaning: 'SIU investigators confirmed the alert was a false alarm (for example, normal WhatsApp photo compression).',
    nextStep: 'Unlocked for the Claims Officer to complete final review and approve payout.',
  },
  {
    badge: 'Approved',
    tone: 'bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]',
    meaning: 'Final cashless authorization voucher has been issued to the hospital.',
    nextStep: 'Stored safely as a read-only record in Completed Records with PDF download available.',
  },
  {
    badge: 'Totally Rejected by SIU',
    tone: 'bg-[#FEE2E2] text-[#991B1B] border-[#FACAC4]',
    meaning: 'SIU confirmed the claim or document was forged, false, or fraudulent. Payable amount is ₹0.',
    nextStep: 'Locked permanently in Completed Records for audit and Ombudsman reference.',
  },
];

export const SLA_URGENCY_GUIDE = [
  { label: 'Urgent Review Required', time: 'Under 15 minutes left', tone: 'bg-[#FFF2F1] text-[#D9383A] border-[#FACAC4]' },
  { label: 'Moderate Time Left', time: '15 to 30 minutes left', tone: 'bg-[#FFF8E6] text-[#B45309] border-[#F3D798]' },
  { label: 'Enough Time to Review', time: 'Over 30 minutes left', tone: 'bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]' },
];
