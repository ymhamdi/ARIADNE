# Annex A: Idea Submission (draft), WASSEL CARE

> **Status: DRAFT v0, 29 Nov 2026.** Official deadline: **Wed 2 Dec 2026, 12:00 (Tunisia, UTC+1)**.
> This draft is in English because the official templates are in English. Its structure follows the five
> official templates (01 to 05) box by box so that a teammate can paste each box into the form.
>
> **Evidence status (state this in the form too):** as of 29 Nov 2026 the team has **not interviewed any
> patient, relative or clinician**, and no clinician has reviewed the idea. Every statement about an individual
> user is a hypothesis. Population-level facts come from the sources in the Evidence register, all checked on
> 29 Nov 2026.

## How to use this draft

* Paste each box into the matching box of the official form. **Keep the tags if there is room.** The organisers
  ask teams to *"disclose what could not be verified"*, and the tags do exactly that.
* Tag legend:
  * **[FACT — Sx]**: checked in source Sx of the Evidence register. Figures keep their data year.
  * **[SPEC SITUATION]**: one of the organisers' fictional scenarios (*"The stories are fictional and inspired by
    difficulties reported by healthcare professionals"*).
  * **[ASSUMPTION — to verify]**: our own hypothesis, not yet checked with users or clinicians. Each one is
    listed, with its check, in the last section.
  * **[DESIGN]**: what WASSEL CARE is designed to do (the planned prototype scope). What actually works is
    tracked in `PROJECT_STATUS.md`, not here.
* Before submitting: fill in the team name. Do not delete any "not verified" wording. If genuine validation
  happens before Wed 12:00, update the draft as described in "How to update this draft with genuine input" at
  the end.

---

## 01 — The problem in 5Ws

*Describe the current problem from the user's perspective. Answer the six prompts, then write a summary sentence.*

| Field | Content |
|---|---|
| **Team** | [Team name — to fill] |
| **Track** | Track 03 — Healthcare Access & Care Coordination (areas A + B) |

### WHO? Who experiences the problem?

* Adults in towns or rural areas of interior regions, far from a specialist centre, who need a specialist or a
  follow-up for a non-emergency health problem. [SPEC SITUATION]
* Their relatives (informal caregivers), who arrange the information, the travel and the appointments. [SPEC SITUATION]
* Care stage: before the first contact with a professional (area A), and between consultations after a hospital
  visit (area B). Functional need: find an appropriate service that is actually available, keep documents and
  instructions together, and know whom to contact. [SPEC SITUATION; the framing is ours]
* Example condition for the demo: follow-up of a common chronic condition. This choice must be confirmed with a
  clinician. [ASSUMPTION — to verify]
* Indirectly: the professionals who receive these patients with incomplete information. [ASSUMPTION — to verify]

### WHAT? What difficulty?

* A: the person does not know which kind of service is an appropriate first contact, which services exist nearby,
  or whether they are available. Online information conflicts, and a relative suggests a service without knowing
  whether it is available. [SPEC SITUATION]
* A: the person must weigh travel, cost and the required steps (documents, referral, coverage) without reliable
  information. [SPEC SITUATION]
* B: some results are on a phone and others on paper, a relative organises travel and appointments, and the
  patient does not know how to report a change or whether remote follow-up is possible. [SPEC SITUATION]
* 63 % of people who used a public clinic or hospital in the past 12 months found it "difficult" or "very
  difficult" to get the care they needed. They reported long waits (94 %), missing medicines or supplies (87 %),
  absent medical staff (73 %) and high cost (72 %). [FACT — S1, survey of March 2024]

### WHERE? In what setting?

* Small towns and rural areas far from a specialist centre. [SPEC SITUATION]
* Along the public care pathway: the first line is the *centres de santé de base* (CSB) and district hospitals,
  the second line is the regional hospitals, and the third line is the university hospitals in large cities.
  WHO counted 23 university, 33 regional and 109 district hospitals and 2,085 primary care centres (c. 2013).
  [FACT — S4, S6]
* Fieldworkers observed a health facility in or within walking distance of the survey area in 53 % of urban
  areas but only 27 % of rural areas. [FACT — S1, 2024]
* Specialists are concentrated on the coast: 89 % of public-sector specialists were in coastal regions in 2011,
  and the average distance to a university hospital was 219 to 333 km for six Centre-West and South
  governorates. [FACT — S5, S6; figures are dated]
* At home between consultations, often with a relative who helps from another city. [SPEC SITUATION]

### WHEN? When and how often?

* A: at symptom onset, before any contact with a professional, for every new health problem. [SPEC SITUATION]
* B: after every hospital visit that requires follow-up with another professional, and between consultations
  (over weeks or months). [SPEC SITUATION; the frequency is an ASSUMPTION — to verify]
* Contact with care is common: 47 % of Tunisians had contact with a public clinic or hospital in the past 12
  months (61 % in the Centre-West). 39 % say they or a family member went without needed medicines or care at
  least once that year. [FACT — S1]
* In remote areas, first-line consultations may only be available on some days: WHO notes general services
  available "one or two days a week", and a 2016 report states that most rural CSBs offer only one medical
  consultation per week (data mostly from 2011). [FACT — S4, S6; dated]

### WHY? Why does it matter?

* Patients from interior regions must travel long distances and pay for that travel. Difficulty in getting care
  reaches 65–68 % in the North-West, Centre-East, Centre-West and South, against 59 % in Grand Tunis.
  [FACT — S1, S6]
* A wrong or delayed first contact can postpone the medical assessment the person actually needs.
  [ASSUMPTION — to verify with clinicians]
* When information is lost between care levels, the next professional lacks context and instructions are missed.
  [ASSUMPTION — to verify] WHO lists "improve coordination and continuity of care" and "an effective referral
  system" among Tunisia's health system priorities. [FACT — S4]
* Financial strain: out-of-pocket payments made up 39.9 % of current health spending in 2017, and 81 % of
  Tunisians worry they could not obtain or pay for care if they fell ill. [FACT — S5, S1]
* Chronic conditions make follow-up a long-term need: 12.5 % of adults had raised blood glucose and 23.2 % had
  raised blood pressure in 2017. [FACT — S5]

### TODAY. How do they manage today?

* They ask relatives and neighbours, and follow a relative's suggestion without knowing whether the service is
  available. [SPEC SITUATION]
* They search online or on social media and find conflicting information. [SPEC SITUATION]
* They go to the nearest facility, or straight to a regional or university hospital. Weak first-line capacity
  pushes demand up to those hospitals. [FACT — S6 (2016 report); individual behaviour is an ASSUMPTION — to verify]
* They pay out of pocket, often in the private sector: 91 % of household out-of-pocket health spending went to
  private providers in 2015. [FACT — S7]
* They keep papers in a folder and results on phones, and a relative coordinates by phone. [SPEC SITUATION]
* Remote follow-up has been regulated since 2022 (Presidential Decree 2022-318 and two 2024 orders), but mostly
  for patients the doctor has already examined in person. Only 39.1 % of 243 doctors surveyed had heard of the
  decree. [FACT — S2, S3, S8]

### OUR PROBLEM STATEMENT

*Official format: "[Who] needs [what] because [why], but today [obstacle]."*

> **A person living far from a specialist centre, and the relative who helps them, needs to find an appropriate
> service that is actually available and to keep their results and follow-up instructions together from one
> consultation to the next, because every unclear step costs long journeys, money and continuity of care, but
> today information about services is scattered and unverified, and medical information stays split between
> paper, phones and separate facilities, with no clear way to reach the care team.**

Built from the organisers' situations A and B [SPEC SITUATION]. The burden of distance and cost is a
[FACT — S1, S6]. The claim that *every unclear step* costs journeys, money and continuity is an
[ASSUMPTION — to verify].

---

## 02 — Problem tree

*Put the problem at the center. Identify consequences and causes, then select a priority cause. Separate facts from assumptions.*

```text
CONSEQUENCES  C1 Wasted or badly targeted    C2 Clinicians get incomplete      C3 Anxiety, dependence on
              trips, extra cost, delayed     history; instructions get lost    relatives, crowded higher-
              medical assessment                                               level hospitals
                              \                      |                        /
TRUNK         People far from specialist centres cannot reliably find an appropriate, available
              service, and lose information and follow-up continuity between consultations
                              /                      |                        \
CAUSES        1 Structural: specialists on   2 Care pathways are hard to       3 Fragmented, unverified
              the coast, few opening days,   understand: entry point,          information before and
              distance, out-of-pocket cost   referral, coverage                after care   << PRIORITY
              [FACT]                         [mostly ASSUMPTION]               [FACT + ASSUMPTION]
```

### Consequence 1

* Trips that are wasted or badly targeted, extra cost, and a delayed medical assessment.
* Interior patients must travel far and pay for the travel [FACT — S6], and 72 % of public-facility users report
  high costs [FACT — S1]. How often a first contact is wrong is unknown. [ASSUMPTION — to verify]

### Consequence 2

* Clinicians see patients with an incomplete history; results are repeated or missing; follow-up instructions are
  forgotten or follow-ups are missed. [ASSUMPTION — to verify with clinicians]
* This is consistent with WHO's finding of "fragmented health information systems" and a primary care level
  that lacks "coordination with other levels of care". [FACT — S4]

### Consequence 3

* Worry and dependence on relatives: 81 % worry about not being able to obtain or pay for care [FACT — S1];
  the reliance on a relative comes from the organisers' situation [SPEC SITUATION].
* Weak first-line care leads to crowding in regional and university hospitals. [FACT — S6, 2016]

### TRUNK / CENTRAL PROBLEM

* **People living far from specialist centres cannot reliably find an appropriate service that is actually
  available, and they lose information and follow-up continuity between consultations.**
  [SPEC SITUATION A + B; supported by FACT — S1, S4]

### Cause 1

* **Structural supply barriers.** Specialists and full-time first-line services are concentrated in coastal
  cities, the distances are long and out-of-pocket costs are high.
* *Fact or assumption to verify:* **FACT.**
  * WHO describes the health workforce as "highly imbalanced in favour of coastal cities". [S5]
  * WHO notes "limited accessibility to general (one or two days a week) and specialty services in remote
    areas", although the country is "well covered by physicians (non specialized)". So the gap is mainly about
    specialists and opening days. [S4]
  * 89 % of public specialists were in coastal regions in 2011. [S6]
  * A facility was within walking distance in 27 % of rural survey areas. [S1]
  * Out-of-pocket payments are about 40 % of health spending. [S5, S7]
  * The figures date from 2011 to 2017 and current values are still to be checked.

### Cause 2

* **Care pathways are hard to understand**: which entry point to use, when a referral is needed, what each CNAM
  (national health insurance fund) pathway covers, and which documents to bring. Advice from relatives and online
  sources conflicts.
* *Fact or assumption to verify:* **Mostly ASSUMPTION — to verify.**
  * The difficulty itself is described in the organisers' situation. We have **not** verified the referral rules
    for each CNAM pathway.
  * FACT: the CNAM offers three pathways: public, private and reimbursement. [S7]
  * FACT: WHO noted "the lack of referral system" (c. 2013). [S4]

### Cause 3

* **Fragmented, unverified information along the whole pathway.**
  * There is no single trustworthy source about services and whether they are currently available.
  * Results are split between paper and phones.
  * Follow-up instructions are unclear, and so is the way to contact the team, or whether remote follow-up is
    possible at all.
* *Fact or assumption to verify:* **Mixed.**
  * FACT: WHO found "fragmented health information systems" [S4]; citizens struggle to find the nearby facility
    that can handle their problem [S6]; only 39.1 % of 243 surveyed doctors knew the telemedicine decree [S8].
  * SPEC SITUATION: results are on a phone and on paper.
  * ASSUMPTION — to verify: no patient-facing directory with verified, dated availability exists, and patients
    keep no shared record.

### PRIORITY CAUSE

* **Cause 3: fragmented, unverified information along the care pathway, both before the consultation (which
  service, where, under which conditions, available or not) and after it (results, instructions, whom to
  contact).**

### WHY THIS CHOICE?

* A student team can act on it now, inside the existing pathways. It needs no new staff or facilities, unlike
  Cause 1, which is a matter of policy, human resources and financing. [ASSUMPTION — our reasoning]
* AI helps here without taking any medical decision. It turns a free-text request into structured search
  criteria (from a closed vocabulary) and organises the patient's own documents and notes. [DESIGN]
* Verified data keeps it safe:
  * Results, availability and the "why this result" explanation come only from stored fields, each with a
    source and a date.
  * Unknown information stays "information not available".
  * No diagnosis, no triage, no invented availability.
  [DESIGN]
* It also softens Causes 1 and 2:
  * fewer useless trips;
  * cost, CNAM, transport and accessibility information shown when it is known;
  * a generic, symptom-independent first-line entry point explained.
  [ASSUMPTION — to verify]
* It follows the legal framework that already exists:
  * The 2024 telemedicine order requires reports to reach the patient securely and, with the patient's consent,
    the professionals the patient designates (art. 9). [FACT — S3]
  * Our consent-based sharing follows the same logic. [DESIGN; the legal fit is still to verify]

---

## 03 — Empathy map

*Describe a specific user's experience. Distinguish observations from interpretations and never fabricate interviews.*

### Primary user: PROTO-PERSONA (hypothesis, not a real person)

* **"Salma", 58** (fictional name). She lives in a small town in an interior governorate, far from the regional
  and university hospitals. She has a chronic condition followed at her local health centre; the condition used
  for the demo is still to be chosen with a clinician. Her son "Karim", 31, works in Tunis and organises her
  appointments and transport by phone.
* This is a **composite built only from the organisers' two situations**. It is **not** based on any interview,
  and no real person is described. [ASSUMPTION — to verify]
* **Observations vs interpretations:** the only observations we have today are population-level survey facts
  (S1, S4 to S7) and the organisers' situations. Everything individual below is interpretation until the
  validation interviews (V1) take place.

### SAYS (their own words)

*Hypothetical paraphrases, **not quotes**. No interview has been conducted. Replace these with genuine,
consented quotes after V1.*

* (hypothetical) "I don't know if I should go to the health centre or straight to the hospital in town."
* (hypothetical) "My cousin says a specialist comes to the regional hospital on Tuesdays. Is that still true?"
* (hypothetical, from SPEC SITUATION B) "The hospital papers are in this bag; the lab results are on my son's phone."
* (hypothetical, from SPEC SITUATION B) "If something changes before my next appointment, who do I call?"

### THINKS (what they may not express)

* She is afraid of travelling for nothing, or of being sent somewhere else. [ASSUMPTION — to verify]
* She worries about the cost of the trip and of a private consultation. [ASSUMPTION — to verify; at population
  level, 81 % worry about obtaining or paying for care: FACT — S1]
* She is not sure she understood the next steps, and she does not want to "bother" the doctor.
  [ASSUMPTION — to verify]

### DOES (actions and habits)

* Asks relatives and neighbours, and follows a relative's suggestion without knowing whether the service is
  available. [SPEC SITUATION]
* Keeps paper results in a folder, with photos and messages on phones. [SPEC SITUATION]
* Relies on her son to call services and arrange the travel. [SPEC SITUATION]
* Turns to private care when the public options are unclear. [ASSUMPTION — to verify; at population level,
  91 % of household out-of-pocket health spending goes to the private sector: FACT — S7]

### FEELS (emotions)

* Anxious and uncertain when the symptoms start. [ASSUMPTION — to verify]
* Dependent on others, and frustrated by repeated trips and waiting. [ASSUMPTION — to verify; 94 % of
  public-facility users report long waits: FACT — S1]
* Alone between consultations. [ASSUMPTION — to verify]

### PAINS (frustrations, fears and barriers)

* Conflicting information that she cannot check, about whom to contact and whether they are available. [SPEC SITUATION]
* Distance, transport and cost. [FACT — S1, S6]
* Lost or forgotten documents, and having to repeat her story at every visit. [SPEC SITUATION + ASSUMPTION — to verify]
* No known channel to report a change, and no idea whether remote follow-up is possible. [SPEC SITUATION]

### GAINS (desired outcomes)

* Knowing where to go, with what, and whether the trip is worth it. [ASSUMPTION — to verify]
* Having all her documents and instructions in one place that she controls. [ASSUMPTION — to verify]
* Arriving prepared and being understood quickly. [ASSUMPTION — to verify]
* Letting her son help without taking over her information. [ASSUMPTION — to verify]

---

## 04 — User journey (the CURRENT journey: no WASSEL CARE screens)

*Describe five steps in the current journey and identify where the difficulty appears. Do not describe future solution screens.*

**Situation:** Salma (proto-persona) notices new symptoms in her town, far from a specialist centre. After a
visit to the regional hospital she must see another professional, and then keep up her follow-up from home.
[SPEC SITUATION A + B, which we merged into one storyline. All "think" lines are hypothetical.]

### Step 1: Symptoms appear in a town far from a specialist centre

| Row | Content |
|---|---|
| What they do | Waits a few days, asks relatives and neighbours, searches online and on social media, calls her son. [SPEC SITUATION + ASSUMPTION — to verify] |
| What they think | (hypothetical) "Is this serious? Whom should I see first? Is it worth the trip?" |
| What they feel | Worried and unsure. [ASSUMPTION — to verify] |
| **Where it breaks down** | The advice conflicts, and no one can tell her which entry point is appropriate. She cannot judge urgency herself, and no app should judge it for her. [SPEC SITUATION] |

### Step 2: Choosing a service and checking that it is available

| Row | Content |
|---|---|
| What they do | Follows a relative's suggestion. Her son calls the service and tries to find out the opening days, the cost, the CNAM coverage and the transport. [SPEC SITUATION + ASSUMPTION — to verify] |
| What they think | (hypothetical) "Is the specialist there this week? Do I need a referral letter? Is it covered?" |
| What they feel | Frustrated and dependent. [ASSUMPTION — to verify] |
| **Where it breaks down** | Availability is unknown or out of date [SPEC SITUATION]. Specialists are concentrated on the coast [FACT — S5, S6]. A facility is within walking distance in only 27 % of rural survey areas [FACT — S1]. The referral and coverage rules are unclear [ASSUMPTION — to verify]. |

### Step 3: Travelling and attending the consultation

| Row | Content |
|---|---|
| What they do | Travels with a relative, waits, tells her story from memory, and brings some of her papers but not all. [ASSUMPTION — to verify] |
| What they think | (hypothetical) "Did I bring the right papers? I must not forget my questions." |
| What they feel | Tired, intimidated, rushed. [ASSUMPTION — to verify] |
| **Where it breaks down** | Long waits: 94 % of public-facility users report them [FACT — S1]. Distance and travel cost [FACT — S6]. An incomplete history and missing documents in a short consultation [ASSUMPTION — to verify with clinicians]. |

### Step 4: After the hospital visit, organising follow-up with another professional

| Row | Content |
|---|---|
| What they do | Receives paper results and instructions while other results arrive on a phone. Her son arranges the next appointment and the transport. [SPEC SITUATION] |
| What they think | (hypothetical) "Who is the next doctor? What exactly must I do, and by when?" |
| What they feel | Overwhelmed, afraid of missing something. [ASSUMPTION — to verify] |
| **Where it breaks down** | The information is split between paper and phones [SPEC SITUATION]. Coordination between care levels is weak and information systems are fragmented [FACT — S4]. The next professional starts without the context [ASSUMPTION — to verify]. |

### Step 5: Between consultations, after the hospital visit, her condition changes

| Row | Content |
|---|---|
| What they do | Notices a change, hesitates and calls relatives. Then she either waits for the next appointment or goes to the nearest hospital. [SPEC SITUATION + ASSUMPTION — to verify] |
| What they think | (hypothetical) "Should I tell the team? How? Can they follow me remotely?" |
| What they feel | Anxious and alone. [ASSUMPTION — to verify] |
| **Where it breaks down** | She does not know how to reach the team or whether remote follow-up is possible [SPEC SITUATION]. Remote consultation is regulated: outside tele-imaging it is mostly reserved for patients the doctor has already examined in person, and the doctor judges whether it suits the situation [FACT — S3]. Only 39.1 % of surveyed doctors had heard of the decree [FACT — S8]. |

---

## 05 — Value proposition

*Complete the user profile on the right first, then the value map on the left. Link each proposed element to an identified need.*

### USER PROFILE (right side, completed first)

#### User jobs

* **J1**: Find out which kind of service is an appropriate first contact for a non-emergency need, and which
  services exist nearby. [SPEC SITUATION]
* **J2**: Decide whether and how to go, taking into account distance, transport, cost, CNAM coverage,
  accessibility and opening days. [SPEC SITUATION]
* **J3**: Prepare a consultation: what to say, what to bring, what to ask. [SPEC SITUATION, area A: "consultation preparation"]
* **J4**: Keep results, reports and prescriptions together and pass them to the next professional. [SPEC SITUATION]
* **J5**: Follow the plan between consultations (appointments, instructions, reminders) and know whom to contact.
  [SPEC SITUATION]
* **J6** (relative): Help organise care without taking control of the patient's information.
  [SPEC SITUATION + ASSUMPTION — to verify]

#### Pains (top 3)

* **P1**: Information about whom to contact, and whether they are available, is unverified and conflicting. The
  result is wasted trips, cost and delay. [SPEC SITUATION; the burden is a FACT — S1, S6]
* **P2**: Medical information is scattered between paper, phones and facilities. The patient repeats her story,
  documents go missing and the next professional lacks context. [SPEC SITUATION; FACT — S4]
* **P3**: She does not know what to do next, how to report a change, or whether remote follow-up is possible.
  [SPEC SITUATION; FACT — S3, S8]

#### Gains (top 3)

* **G1**: Confidence about where to go, with what, and whether the trip is worth it. [ASSUMPTION — to verify]
* **G2**: Continuity under her control. All documents and instructions are in one place, shared only with the
  people she chooses, and she can revoke that sharing. [ASSUMPTION — to verify]
* **G3**: Being prepared and understood in a short consultation, with clear next steps. [ASSUMPTION — to verify]

### VALUE MAP (left side)

*Every item in the value map is a [DESIGN] statement: the planned prototype scope. It does not claim that the
feature already works or that it has been clinically validated.*

#### Products and services

* WASSEL CARE (*wassel* ≈ "connect") is a web and mobile app (PWA). It is in French first, with Arabic and
  English prepared, and its AI runs on a **local** model (Ollama, Llama 3.1 8B), so no medical data leaves the
  machine. It has five parts:
  1. **AI Care Navigator + a verified healthcare directory** → J1, J2, P1, G1
  2. **Smart medical records with grounded AI summaries** → J4, P2, G2
  3. **AI consultation preparation** → J3, P2, P3, G3
  4. **Care-continuity timeline**: follow-up instructions written by clinicians, appointments and reminders
     recorded by the patient. No real booking. → J5, P3, G3
  5. **Consent-based sharing** with verified doctors and caregivers, plus an access log visible to the patient →
     J4, J6, P2, G2

#### Pain relievers

* The navigator:
  * The AI only extracts search criteria, from a closed vocabulary.
  * The search itself is a deterministic database query.
  * Each result shows its source, its verification status and date, and which stored field matched which
    criterion.
  → P1
* Availability is shown as "verified" only when it carries a verification date. Unknown information is shown as
  "information not available", never as "no". When nothing matches, or the AI model is down, the app offers
  nearby results and a structured search that uses no AI. → P1
* Photos and PDFs live in one place, with text extraction. Every point of an AI summary carries a verbatim quote
  that is checked against the document, and points that cannot be checked are dropped. → P2
* The preparation sheet is built from her own inputs, including a change she wants to report, with symptoms and
  dates. Each line is tagged *patient*, *document*, *past consultation* or *AI*, and she can edit it before
  sharing. → P2, P3
* Follow-up instructions written by the clinician are shown separately from her own notes, and she gets
  reminders for what she recorded. → P3

#### Gain creators

* One trustworthy comparison of options, showing cost, CNAM convention, transport and accessibility when this
  information is stored. → G1
* A record that follows her from one facility to the next. She decides who sees which document and until when,
  and she can revoke access at any time. → G2
* Her son helps through his own caregiver account, without her password, and only for what she chooses to share.
  → G2, J6
* A one-page preparation, tagged by origin, that a clinician can read quickly. → G3 [ASSUMPTION — to verify with
  clinicians]
* Medical data is processed by a local model, so nothing is sent to a cloud AI provider. Under Tunisian law, any
  transfer of personal data abroad needs prior authorisation from the INPDP, the national data protection
  authority (Organic Law 2004-63, art. 52). → G2 [FACT — S9]

#### Safety boundaries: what WASSEL CARE deliberately does NOT do (part of the value)

* **No diagnosis, no triage or urgency decision, no prescribing, no dose or treatment change.** A request that
  only describes symptoms is not mapped to a specialty. Instead, the navigator gives the generic first-line entry
  point and asks which service is wanted. → P1, G1 (trust)
* **No false reassurance.** The app never says "it is not serious" or "you can wait". A fixed notice is always
  shown: *"WASSEL CARE cannot assess urgency. Emergency: 190 (SAMU)"*. [the 190 number: FACT — S10] → P1
* **Nothing invented.** No made-up providers, phone numbers, availability or sources. No real booking either:
  appointments are the patient's own records. → P1
* **Not monitored, not a teleconsultation platform, not a medical device.** Information shared through the app
  is not watched in real time, and the app says so. [DESIGN — to confirm in the UI wording] A real telemedicine
  platform must apply for an authorisation, and the application file includes an INPDP decision and a security
  audit validated by the national cybersecurity agency. [FACT — S3] → P3 (clear expectations)
* **Humans stay responsible.** The patient reviews every AI line before sharing, only clinicians write follow-up
  instructions, and administrators never see medical content. → P2, G2
* **Synthetic data only in the prototype.** All entries are labelled "Données fictives" (fictional data); no real
  patient records. → G2

---

## Evidence register

Sources were checked on **29 Nov 2026**. "Supports" lists exactly what this draft takes from each source.

| ID | Title | Publisher / author | Year | URL | Supports |
|---|---|---|---|---|---|
| S1 | *Les Tunisiens soutiennent l'accès universel aux soins et soulignent des difficultés persistantes*, Dispatch No. 976 | Afrobarometer: A. Missaoui, I. Mezlini, Y. Meddeb (One to One for Research and Polling) | 2025 (30 Apr). Survey of 1,200 adults, March 2024, ±3 pts at 95 % (Round 10) | Page: <https://www.afrobarometer.org/publication/ad976-les-tunisiens-soutiennent-lacces-universel-aux-soins-et-soulignent-des-difficultes-persistantes/> · PDF: <https://www.afrobarometer.org/wp-content/uploads/2025/04/AD976-Tunisiens-soutiennent-lacces-universel-aux-soins-de-sante-Afrobarometer-29april25.pdf> | 47 % had contact with a public clinic or hospital (36 % in 2020; 61 % in the Centre-West). 63 % of those found getting care difficult (North-West 68 %, Centre-East 66 %, Centre-West 65 %, South 65 %; Grand Tunis 59 %, Fig. 5). Problems: waits 94 %, medicines or supplies 87 %, absent staff 73 %, cost 72 %. 81 % worry about obtaining or paying for care. 39 % went without care or medicines. 70 % have coverage. Facility in or near the survey area: 53 % urban vs 27 % rural. Most likely the "Afrobarometer 2025" source the organisers cite; this is not confirmed. |
| S2 | Décret présidentiel n° 2022-318 du 8 avril 2022, *fixant les conditions générales d'exercice de la télémédecine et les domaines de son application* (Presidential Decree setting the general conditions of telemedicine) | Republic of Tunisia (JORT) | 2022 | No URL verified. The **reference** is confirmed by its official citation in S3; we did **not** read the decree's full text. | The exact reference of the decree. Note: S8's body text cites "n°318/2022", but its reference 12 points to an unrelated decree of the same day (n° 2022-316, creating a management unit). This is a citation error in S8, re-checked on 30 Nov 2026. The official gazette (S3) confirms n° 2022-318 of 8 April 2022. |
| S3 | JORT n° 73 of 14 June 2024, pp. 1632–1634: two orders of the Minister of Health dated 13 June 2024 (specific conditions for telemedicine acts per specialty; documents required to apply for authorisation of a telemedicine platform) | Republic of Tunisia, official gazette (copy hosted by Réalités) | 2024 | <https://realites.com.tn/fr/wp-content/uploads/2024/06/jort-14-juin.pdf> | Art. 3: outside tele-imaging, a remote consultation requires that the doctor has already examined the patient in person (derogations possible). Art. 4: the doctor judges whether a teleconsultation suits the case, and no medical certificate may be issued remotely. Art. 5: a qualified health professional may assist the patient. Art. 9: reports are sent securely to the patient and, with consent, to the professionals the patient designates. The platform application file includes the INPDP decision and a security audit validated by the national cybersecurity agency. The orders also cite Organic Law 2004-63 and Law 91-21 as completed by Law 2018-43. |
| S4 | *Tunisia: Health Systems Profile* (WHO-EM/PHC/161/E) | WHO Regional Office for the Eastern Mediterranean | c. 2013 (indicators mostly 2011) | <https://applications.emro.who.int/docs/Country_profile_2013_EN_15402.pdf> | 23 university, 33 regional and 109 district hospitals, 2,085 primary care centres. Remote areas: general services "one or two days a week" and limited specialty services. Primary care lacks coordination with other levels; "lack of referral system"; "fragmented health information systems". Priorities: coordination and continuity of care, an effective referral system, equity for remote populations. |
| S5 | *Health workforce snapshot: Tunisia* (WHO-EM/HRH/647/E) | WHO Regional Office for the Eastern Mediterranean | 2020 (data 2017) | <https://applications.emro.who.int/docs/WHOEMHRH647E-eng.pdf?ua=1> | "The geographic distribution of health workforce is highly imbalanced in favour of coastal cities." Out-of-pocket = 39.9 % of current health expenditure (2017). Raised blood glucose 12.5 % and raised blood pressure 23.2 % in adults (2017). |
| S6 | *Rapport sur le droit à la santé en Tunisie* (report on the right to health in Tunisia) | Civil-society report written by Tunisian physicians (Dr H. Belhadj, Dr M. Belhaj Yahia, Dr A. El Abassi, Dr B. Sabri). The file name suggests ATDDS; the publisher is not printed in the text. Not peer-reviewed; most figures cite the Ministry of Health's *Carte sanitaire 2011*. | 2016 (Oct) | <https://inkyfada.com/wp-content/uploads/2020/12/ATDDS.pdf> | First line = CSB + 109 district hospitals; second line = 33 regional hospitals; third line = 24 university hospitals and centres in large cities. Most rural CSBs offer one consultation per week; in half of governorates, fewer than 18 % of CSBs offer consultations 6 days a week (2011). 89 % of public specialists were in coastal regions (2011). Average distance to a university hospital: 219–333 km for six Centre-West and South governorates. Interior patients travel far and pay for the travel. Crowding cascades up to regional and university hospitals. Citizens struggle to find the right nearby facility. |
| S7 | Ismaïl S., Zaouali N. *Santé et assurance maladie en Tunisie : les enjeux de la réforme de 2004*. EMHJ 28(6):444–453, doi:10.26719/emhj.22.040 | Eastern Mediterranean Health Journal (WHO EMRO) | 2022 | <https://applications.emro.who.int/EMHJ/V28/06/1020-3397-2022-2806-444-453-fre.pdf> | Three CNAM pathways (public 54 %, private 18.5 %, reimbursement 21 % of insured people, 2015). Out-of-pocket 39.8 % of health spending (2015), 91 % of it spent in the private sector. |
| S8 | Nouira M., Souayeh N. *Towards implementing telemedicine in Tunisia: a knowledge, attitude and practice study among medical doctors*. F1000Research 12:1025 (v2) | F1000Research (v2: 2 referees approved, 1 approved with reservations) | 2023 / 2024 | <https://f1000research.com/articles/12-1025/v2> | 39.1 % of 243 surveyed doctors had heard of the telemedicine decree. Limits: web survey from October 2022 with a 4.9 % response rate; not representative. |
| S9 | Loi organique n° 2004-63 du 27 juillet 2004, *portant sur la protection des données à caractère personnel* (Organic Law on personal data protection) | Republic of Tunisia. Consolidated French text from the database *La législation du secteur de la sécurité en Tunisie*. | 2004 | <https://legislation-securite.tn/wp-content/uploads/sites/5/2023/11/Loi-n%C2%B0-2004-63-du-27-Juillet-2004-Fr.pdf> | Art. 7: prior declaration to the INPDP. Art. 11: only the data necessary for the purpose. Art. 14: health data may be processed only with express consent "leaving a written trace" (or other listed exceptions). Art. 18: security duties. Art. 52: prior INPDP authorisation for any transfer abroad. Art. 62: lawful cases for processing health data (consent; benefit to the person's health or follow-up; …). Art. 63: processing only by doctors or by people bound by professional secrecy. Art. 64: no longer than necessary. |
| S10 | *Tunisie, Conseils aux voyageurs, Contacts utiles* (travel advice page) | French Ministry for Europe and Foreign Affairs | Page updated 15 Sep 2026 | <https://www.diplomatie.gouv.fr/fr/information-par-pays/tunisie/conseils-aux-voyageurs-contacts-utiles> | Medical emergency number: SAMU 190. |
| S11 | HackNHeal 2026 official specification (Track 03, areas A and B, situations, medical requirements) | Android Club INSAT × Symbio INSAT | 2026 | The organisers' PDF (not in this repository) | Every [SPEC SITUATION]; the framing of the medical, safety and confidentiality requirements. |

### Searched but not used (could not be verified on 29 Nov 2026)

* **Referral rules for each CNAM pathway** (for example, whether the first line must be consulted first in the
  public pathway). We found only press articles from 2008 and 2026, no official text. → A5
* **A current, post-2017 count of specialists per governorate.** The Ministry of Health statistics site
  (santetunisie.rns.tn) could not be reached, so only the dated figures (2011, 2014, 2017) are used.
* **Any figure on how often patients make useless or wrong trips.** None found. → A6
* **Any figure on smartphone or internet use among older or rural Tunisians.** None used. → A9
* **The full text of decree 2022-318.** Not read. We rely only on its official citation and on the two 2024
  orders (S3).

---

## What we still need to validate before 4 December

### Assumptions behind this draft (all to verify)

| ID | Assumption | How we will check |
|---|---|---|
| A1 | No patient-facing source lists public and private services with verified, dated availability. | Desk check + V3 |
| A2 | People mostly choose a service through relatives, neighbours and social media. | V1 |
| A3 | Results and instructions end up split between paper and phones, and patients bring incomplete documents. | V1, V2 |
| A4 | Patients do not know how to contact the team between consultations, or whether remote follow-up exists. | V1, V2 |
| A5 | Referral requirements depend on the CNAM pathway. | V4 |
| A6 | Wrong or useless first contacts are frequent and costly. No Tunisian figure has been found, so we use none. | V1 (qualitative only) |
| A7 | A structured preparation sheet, tagged by origin, saves clinician time and is trusted. | V2 |
| A8 | Patients accept consent-based digital sharing with doctors and relatives, with expiry and revocation. | V1, V6 |
| A9 | Target users can use a smartphone web app, alone or with a relative's help. No figure is used. | V1, V6 |
| A10 | A real deployment can fit Law 2004-63 (art. 62–63: consent, professional secrecy) and the telemedicine orders. | V5 |
| A11 | A French-first interface suits the target users; some may need Arabic first. | V1, V6 |
| A12 | The demo's example condition (a chronic condition with follow-up) is realistic and well chosen. | V2 |

### Planned validation actions: all **PLANNED, none done** as of 29 Nov 2026

| ID | Action | With whom | What we show or ask | Output | Target date |
|---|---|---|---|---|---|
| V1 | Short structured conversations (about 15 min) | 5–10 adult patients or relatives from interior regions (team members' network), with oral consent | The 7 process questions below. **No medical details are recorded.** | Anonymised notes, counts, and verbatim quotes only with permission | Before Tue 1 Dec 20:00 (to update Annex A); more by Thu 3 Dec |
| V2 | Review of the navigation rules and safety messages | 1–2 physicians (general or family medicine) or senior medical students or interns. We will also ask the organisers or mentors (Symbio INSAT) whether a medical mentor is available. | The navigator rules (no symptom-to-specialty mapping; the first-line message), the emergency notice text, the alarm-phrase list, the preparation template, and an AI summary of a **synthetic** document. Question: "What could mislead a patient or a clinician?" | Written comments and a list of the changes we made | Wed 2 Dec |
| V3 | Check of the directory data model | 1 healthcare worker (a CSB nurse or doctor, regional hospital staff or a pharmacist) | The field list: centre type, services, consultation days, availability info with its verification date, CNAM convention, accessibility, transport, documents to bring | Missing or misleading fields | Wed 2 Dec |
| V4 | Check of the care-pathway rules | The same healthcare worker, plus official CNAM information | Entry points and referral needs for each pathway; how follow-up appointments are given | Corrected pathway notes (A5) | Thu 3 Dec |
| V5 | Regulatory reading | The texts of Law 2004-63 and the telemedicine orders; a law student or lawyer if we can reach one | What a real deployment would need: INPDP declaration or authorisation, art. 63, platform authorisation | A short note. We claim **no** compliance. | Thu 3 Dec |
| V6 | Usability test of the prototype | 3–5 people, including one older adult and one relative | Think-aloud on the demo flow, in French, plus an Arabic-need check | List of issues, then fixes | Thu 3 Dec (after feature freeze) |

**V1 questions** (about the care process only; no diagnosis, no personal medical details):

1. The last time you or a relative needed a specialist or a follow-up, how did you find out where to go?
2. What took the most time, or what went wrong?
3. How did you know whether the service was open or the doctor was available?
4. Where do you keep results, prescriptions and reports? What happened with them at the next visit?
5. After a hospital visit, how did you know what to do next and whom to contact?
6. Would you share documents with a doctor or a relative through an app? Under what conditions?
7. Who helps you organise your care, and how?

### How to update this draft with genuine input

* Add findings under a new tag such as **[USER INPUT — V1, n = X, dates, informal, not representative]**. Never
  round numbers up.
* Replace a hypothetical SAYS line only with a **genuine quote, and only with the speaker's permission**. Keep the
  rest marked "hypothetical".
* If a finding contradicts an assumption, change the assumption and say so; do not hide it.
* Record clinician comments as **[CLINICIAN REVIEW — role, date]**. Never write "validated by", and never imply
  a clinical validation.
* If nothing has been done by Wed 2 Dec 12:00, **submit as is**. The draft already says plainly that no
  interviews or reviews have taken place yet.
