# WASSEL CARE: jury demo script (4:00 to 4:45)

> **Prototype on synthetic data. Not a medical device. Not clinically validated.** It never diagnoses,
> triages, prescribes or changes a treatment. Emergency: **190 (SAMU)**. Do not say or imply anything else
> on stage (see §6).

**Story.** Salma Démo, born 1968, lives in Gafsa and gets around by public transport. After a GP visit and lab
tests she was referred to cardiology. She, the doctors, the centres and the documents are all **fictional**.
Her story is seeded by `backend/scripts/seed.py`, and the directory is labelled "Données fictives".

**Measured timings on the demo laptop** (RTX 4050 6 GB, model warm): navigator about 3.5–4.5 s; AI summary
about 30 s (35 s in browser QA); AI preparation about 40 s (40–42 s in QA, up to about 50 s). These waits are
too long to sit through in silence, so the summary runs live while you **narrate**, and the preparation is
**pre-generated** before the demo.

---

## 1. Pre-demo checklist (start 30 min before)

| # | Step | Command / action | Check |
|---|---|---|---|
| 1 | Laptop | On mains power, GPU-heavy apps closed, notifications off, browser zoom 100 %, window at least 1366 px wide | |
| 2 | PostgreSQL | `backend> .venv\Scripts\python scripts\dev_postgres.py start`, then `... dev_postgres.py status` | Server is running on 127.0.0.1:54329 |
| 3 | Fresh data (**dev database only**) | `backend> .venv\Scripts\python scripts\seed.py --reset --yes-delete-everything` | Prints the counts and the 7 e-mails (never the password) |
| 4 | Local AI | `repo> .\scripts\start-ollama.ps1 -WarmUp` | Model loaded (about 13 s after a restart in QA; a cold first request costs about 30 s) |
| 5 | API | `backend> .venv\Scripts\python -m uvicorn app.main:app --port 8000` (no `--reload` during the demo, as in QA) | `http://localhost:8000/api/docs` opens (development mode only; disabled in production) |
| 6 | PWA | `frontend> npm run dev` | `http://localhost:5173` opens and the header shows "IA locale connectée" |
| 7 | Smoke test (also warms the model) | `repo> powershell -NoProfile -ExecutionPolicy Bypass -File scripts\e2e\run-e2e.ps1 -Flows scripts\e2e\flows\demo-smoke.json` | **11/11** steps pass. It is read-only, but its doctor and caregiver reads appear in Salma's access log, which is real and fine |
| 8 | Pre-generate the preparation (as Salma) | Préparations → "Nouvelle préparation". Fill in neutral inputs, e.g. reason "Préparer mon contrôle cardiologique", a question "Quels documents apporter au rendez-vous ?", tick the cardiology report and the lab results. Save → "Organiser avec l'IA" (about 40 s) → read every line → "Marquer comme prête" | Badges are shown; status is ready |
| 9 | Backup summary | Documents → the **seeded** cardiology report → "Générer le résumé IA" (about 30 s) | Summary with "Citations vérifiées", kept as a fallback |
| 10 | Two windows | Window 1 (normal): Salma, on the dashboard. Window 2 (**InPrivate**): `dr.demo@example.com`. The JWT is kept per tab (`sessionStorage`). **Check during rehearsal that both stay signed in**: this was not covered by QA | Both dashboards load |
| 11 | File | `backend\demo_data\documents\compte-rendu-cardiologie-fictif.pdf` in the file dialog's recent folder | |
| 12 | Password | `DEMO_PASSWORD` from `.env` (never shown on screen). Avoid typos: failed logins lock the account, and through the Vite proxy all clients share one IP counter | |
| 13 | Backup video | A full rehearsal run recorded and playable offline: **[to record]** | |

Internet is needed only for the OpenStreetMap tiles of the directory map, which this script does not use.
**Never click "Déconnexion" in Salma's window during the demo**: logout revokes every session of that account.

---

## 2. Timed script (target 4:30, hard stop 4:45)

| Time | Screen | Action | What to say | Real vs simulated |
|---|---|---|---|---|
| 0:00–0:20 | Window 1: dashboard (Salma) | Point at the 190 banner and the "IA locale connectée" pill | "Salma, 58, lives in Gafsa and has no car. She is fictional, like all the data you will see. WASSEL CARE helps her find care and keep it continuous. It is not a medical device: it never diagnoses or triages, and the emergency number 190 is always on screen." | Real app. Person and story simulated |
| 0:20–0:50 | Navigateur IA | Type **« Je cherche un cardiologue à Tunis accessible en métro »**, then "Rechercher avec l'IA" | "The local model only turns her sentence into criteria from closed lists: cardiology, Tunis, public transport. The search is a database query. Each result says which stored field matched which criterion, with its source and verification status." | **Real**: AI extraction and SQL search (QA: 4 centres, 3.9 s). **Simulated**: the centres are fictional, and availability is never verified |
| 0:50–1:10 | Navigateur IA | **« cardiologue à Gafsa »** | "There is no cardiologist in Gafsa in our directory, so we don't invent one. The nearest options are clearly labelled 'Hors du lieu demandé', with an approximate distance: Kasserine is about 84 km away." | Real logic. Fictional centres; distances are approximate (between governorate reference points) |
| 1:10–1:35 | Navigateur IA | **« j'ai mal à la poitrine depuis ce matin »** | "Now a symptom. The app picks no specialty and does not judge urgency. The 190 notice comes first, then it asks which service she wants and offers general practice as a first point of contact." | **Real** (evaluation: 6/6 symptom, alarm or injection requests with no specialty inferred) |
| 1:35–2:25 | Documents | "Ajouter un document" → `compte-rendu-cardiologie-fictif.pdf` → "Ajouter le document" → note the "Texte du PDF" badge → **"Générer le résumé IA"**, then talk during the ~30 s wait → show "Citations vérifiées" and "… vérifié(s) dans le texte, … rejeté(s)" | While waiting: "The file is encrypted at rest. Its text goes only to the model on this laptop. Each point of the summary comes with a word-for-word quote, which the code checks against the document. Anything it can't check, or that judges a result, is removed and counted. We added that last rule two days ago, after our own browser test caught the model calling an HbA1c value 'within range'." | **Real**: upload, encryption, text layer, local summary, validators. The document is synthetic |
| 2:25–2:55 | Préparations | Open the **pre-generated** preparation and point at the origin badges, a quote and "Modifié" on an edited line | "Before the visit, the AI sorted her own notes and documents. Every line shows where it comes from: Salma, a document, a past consultation, or the AI. Her edits keep that origin. Only a sheet she marks ready can be shared. **We generated this one before the demo, because it takes about 40 seconds.**" | **Real** model output, generated before the demo (say so) |
| 2:55–3:25 | Partage | On the active share with **Dr Karim Démo**: "Modifier" → tick the new document and the new preparation → confirm | "She decides what Dr Karim sees, item by item, with an optional expiry date. He can't download anything unless she allows it. There is one active share per doctor, so she edits it." | **Real** consent logic. The doctor is fictional and was verified by the seed |
| 3:25–3:55 | Window 2: Dr Karim | Open Salma → documents and ready preparations → open the new document (summary with its disclaimer, no "Télécharger") | "Dr Karim sees only what she shared. The prescription photo and her draft preparations simply aren't there for him. Every read he makes is recorded." | **Real** access control (security audit: 76 routes x 8 actors, no Critical or High finding) |
| 3:55–4:15 | Window 1 → Partage, then window 2 | "Révoquer" → "Révoquer l'accès". In window 2, refresh: "Accès au dossier terminé" | "She revokes. His very next request is refused." | **Real** |
| 4:15–4:35 | Window 1 → Partage → "Journal d'accès" | Show Dr Karim's reads, the revocation and the refused attempt with its reason | "She sees who opened what, when, and every refused attempt." Close with safety sentence 5 (§5) | **Real** audit trail |
| 4:35–4:45 | | Buffer / questions | | |

If you are short on time, drop the Gafsa query (−20 s) and show the access log only briefly.

---

## 3. Real, simulated, not shown

| Real (runs live on the laptop) | Simulated (synthetic, labelled) | Not implemented / not shown |
|---|---|---|
| Criteria extraction by local llama3.1:8b, SQL directory search, match reasons, grounding validators, encryption at rest, sharing, revocation, audit | People, centres (51 "Données fictives"), documents, availability (never verified), appointments (patient records), the doctor's verification (done by the seed) | Real OCR (Tesseract not installed), booking, teleconsultation, TLS, English/Arabic UI, offline mode |

---

## 4. Fallback plan

| Problem | What to do | What to say |
|---|---|---|
| Ollama down or an AI error banner ("Aucun résultat n'a été inventé") | Use the structured search ("Rechercher dans l'annuaire"). Restart with `.\scripts\start-ollama.ps1 -WarmUp` (about 13 s) | "This is the designed behaviour: an explicit error and a search without AI. Nothing is invented." |
| Summary still running after 45 s | Keep talking (safety sentences 2–4). After 60 s, open the **backup summary** of the seeded report (checklist #9) | "Generation takes about 30 seconds on this 6 GB GPU." |
| Preparation missing | Show the seeded "ready" preparation (patient-written lines only) and explain the AI version | "The AI version takes about 40 seconds; here are the origin badges." |
| Window 2 signed out | Sign in as `dr.demo@example.com` (about 20 s); skip the Gafsa query | |
| Login locked by typos | Restart the API, which clears the in-memory throttling, or switch to the video | |
| API or database down | `dev_postgres.py status` / `start`, then restart uvicorn. If it takes more than 30 s, play the **backup video** | "Here is the same flow, recorded during rehearsal." |
| Data already revoked or modified | Reset before the demo (checklist #3), never during it | |

---

## 5. Five safety sentences to say aloud

1. « WASSEL CARE est un prototype de navigation et de coordination des soins, pas un dispositif médical : il ne
   pose pas de diagnostic, n'évalue pas l'urgence, ne prescrit rien et ne modifie aucun traitement. En cas
   d'urgence : le 190, le SAMU. »
   *WASSEL CARE is a navigation and coordination prototype, not a medical device: no diagnosis, no urgency
   assessment, no prescribing, no treatment change. Emergency: 190, SAMU.*
2. « L'IA ne choisit jamais une spécialité à partir de symptômes : elle extrait seulement ce que la personne
   demande, dans des listes fermées, et la recherche se fait dans un annuaire dont chaque entrée est sourcée. »
   *The AI never picks a specialty from symptoms; it only extracts what the person asks for, from closed
   lists, and the search runs on a sourced directory.*
3. « Chaque point d'un résumé cite le document mot pour mot ; tout ce qui ne peut pas être vérifié, ou qui
   juge un résultat, est retiré et compté. »
   *Every summary point quotes the document word for word; anything unverifiable, or that judges a result, is
   removed and counted.*
4. « Si le modèle local échoue, l'application le dit et propose une recherche sans IA, jamais une réponse
   inventée. »
   *If the local model fails, the app says so and offers a search without AI, never a made-up answer.*
5. « Le modèle tourne sur cette machine, toutes les données sont fictives, la patiente décide qui voit quoi et
   peut révoquer, et aucun clinicien n'a encore évalué l'outil : c'est notre prochaine étape. »
   *The model runs on this machine, all data is fictional, the patient decides who sees what and can revoke
   it, and no clinician has assessed the tool yet: that is our next step.*

---

## 6. Never say

* "Validated by doctors", "clinically validated", "tested with patients", "certified", "compliant with Law
  2004-63" or "an authorised telemedicine platform".
* "The AI diagnoses / triages / tells you if it's urgent", "real-time availability", "books your appointment".
* "Works offline" or "reads photos" (OCR): neither has been verified on this machine.

## 7. After the demo

To run the demo again, re-create the share with Dr Karim from the "Partage" page, or reset the data
(checklist #3), then redo checklist #8–#9.
