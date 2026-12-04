# Product

<!-- impeccable:product-schema 1 -->

<!-- Written by /impeccable init from the repo owner's brief and the repository. The init interview was not
held live: facts marked (inferred) come from the repository and need the team's confirmation. -->

## Platform

web

## Users

- **Patients**, including older adults, who hold one health record and decide who sees which part of it. Often on
  a phone, sometimes with a relative helping.
- **Caregivers** (family members or friends) who help a patient with appointments and care tasks, only within what
  the patient ticked and only until the date the patient chose.
- **Doctors** who need a short, trustworthy brief before a visit, write signed notes and prescriptions.
- **Clinic staff** who register patients, build care teams and book visits. They see no clinical notes.
- **Pharmacists** who verify a prescription with its number and code, and dispense against it. They see one
  prescription, never the record.

## Product Purpose

WaselCare (ARIADNE) is a healthcare coordination platform for Tunisia. One patient record travels with the patient,
and every actor opens a view of it made for their job. Success means the information that already exists reaches
the next person who needs it, and nobody sees more than their part.

## Positioning

One longitudinal record per patient, with access decided on the server per role, relationship and data category,
and every piece of information carrying who stated or confirmed it. AI reads paperwork and drafts; people decide.

## Operating Context

- Five workspaces on one record: patient, caregiver, doctor, clinic, pharmacy. The admin has API access only.
- Documents (discharge sheets, lab reports) are uploaded, read, and their facts reviewed one by one next to the
  quote they came from.
- A prescription is verified at the pharmacy with its number and code; quantities can never go past what was
  prescribed.
- Follow-ups whose status nobody confirmed read "status unknown", never "missed".
- Interface language: English only today (inferred, from `frontend/src/app/layout.tsx`).

## Capabilities and Constraints

- Prototype, not a medical device, not clinically validated. Synthetic data only.
- The AI is a rule-based stand-in by default (`waselcare-mock-deterministic-v1`); it never diagnoses, prescribes or
  changes a dose.
- Signatures in the trust layer are real Web Crypto; Hedera anchoring is simulated and labelled so.
- Stack: Next.js 15, React 19, TypeScript, Tailwind 3, lucide-react. No other UI library.

## Brand Commitments

- Tone: calm, trustworthy, clinical but warm.
- Honest labels are part of the product: "Synthetic demo data", "AI Draft — Requires Review", "simulated",
  "Status unknown". They are never softened or hidden.
- Provenance must never look alike: self-reported, AI-extracted, patient-confirmed and clinician-verified each have
  their own treatment (AGENTS.md rule 2). A trust seal is not a verification status.
- Names: ARIADNE (the project) and WaselCare (the platform).

## Evidence on Hand

- README captures in `assets/readme/`, all real captures with synthetic data; sources in `docs/readme-facts.md`.
- No user has been interviewed. No accuracy, time-saved or satisfaction figure exists and none may be invented.

## Product Principles

1. **Everyone sees only their part.** Limits are enforced by the server and explained on screen.
2. **Say what you know, and how you know it.** Every value shows its source and its verification status.
3. **Unknown is not failure.** Missing information is shown as pending, never as the patient's fault.
4. **AI drafts, people decide.** Nothing machine-made enters the record without a person.
5. **Plain words.** Short sentences a worried patient can read on a phone.

## Accessibility & Inclusion

- WCAG 2.1 AA is the floor: contrast, focus visible, keyboard paths, labelled controls.
- Readability first: older adults read on small screens; body text stays large enough and line lengths short.
- Status is never carried by colour alone: every badge has words.
