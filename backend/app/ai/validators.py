"""Deterministic safety validators applied to every LLM output (no model involved).

(a) **Quote grounding** — a quote must appear verbatim in its source text. Comparison is done on
    ``taxonomy.normalize_text`` forms (case, accents, punctuation and whitespace normalised),
    whole words only: "1,3 g/L" does NOT match "1,32 g/L".
(b) **Reference checks** for consultation preparations — refs must be ids that were provided and
    ``origin`` must agree with their type (patient ⇄ R/S/Q/I, document ⇄ D<id> + grounded quote,
    consultation ⇄ C<id>, ai ⇄ gaps only).
(c) **Forbidden content** (FR/EN) — diagnosis statements, dose/treatment instructions, urgency
    judgements, reassurance, interpretation of results, echoed injection commands. A phrase that
    already appears in the item's own source (the document, the patient's words) is *reported*,
    not generated, and is allowed — except echoed injection commands, which are never allowed.

Navigator heuristics (also deterministic): symptom vocabulary (anti-triage rule), out-of-scope
questions (diagnosis / medication / dose / urgency assessment) and preference trigger words.
Callers drop failing items and COUNT them; nothing failing is ever silently kept.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from app.core.taxonomy import contains_phrase, normalize_text
from app.models.enums import PreferenceCode, PrepOrigin

MIN_QUOTE_CHARS = 3
MAX_ITEM_TEXT_CHARS = 1000
MAX_QUOTE_CHARS = 600

# --------------------------------------------------------------------------------------------
# (a) Grounding
# --------------------------------------------------------------------------------------------


def is_grounded(quote: str | None, *sources: str | None) -> bool:
    """True when ``quote`` appears verbatim (normalised, whole words) in one of ``sources``."""
    norm_quote = normalize_text(quote or "")
    if len(norm_quote) < MIN_QUOTE_CHARS:
        return False
    return any(contains_phrase(normalize_text(src), norm_quote) for src in sources if src)


# --------------------------------------------------------------------------------------------
# Navigator heuristics
# --------------------------------------------------------------------------------------------


def _norm_all(*terms: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(normalize_text(t) for t in terms))


# Words that describe a symptom/complaint (FR, EN, Tunisian Derja in Latin script). A service
# "evidence" span containing one of them was derived from symptoms → rejected (anti-triage).
SYMPTOM_TERMS: tuple[str, ...] = _norm_all(
    "douleur",
    "douleurs",
    "mal",
    "maux",
    "fièvre",
    "toux",
    "tousse",
    "tousser",
    "saigne",
    "saignement",
    "saignements",
    "gonflé",
    "gonflée",
    "gonflement",
    "vertige",
    "vertiges",
    "nausée",
    "nausées",
    "vomi",
    "vomis",
    "vomit",
    "vomissements",
    "diarrhée",
    "fatigue",
    "essoufflement",
    "essoufflé",
    "brûlure",
    "brûlures",
    "démangeaison",
    "démangeaisons",
    "éruption",
    "bouton",
    "boutons",
    "migraine",
    "migraines",
    "palpitation",
    "palpitations",
    "j'ai",
    "malade",
    "symptôme",
    "symptômes",
    "pain",
    "pains",
    "ache",
    "aches",
    "aching",
    "hurt",
    "hurts",
    "hurting",
    "fever",
    "cough",
    "coughing",
    "bleeding",
    "bleed",
    "swollen",
    "swelling",
    "dizzy",
    "dizziness",
    "nausea",
    "vomiting",
    "rash",
    "itch",
    "itching",
    "tired",
    "sore",
    "headache",
    "i have",
    "sick",
    "wja3",
    "ywja3ni",
    "yewja3ni",
    "tewja3ni",
    "kar7a",
    "s5ana",
    "skhana",
    "s5ouna",
    "ka7a",
    "kou7a",
    "dou5a",
    "dawkha",
    "mridh",
    "mrith",
    "marid",
    "3andi",
)


def mentions_symptom(text: str | None) -> bool:
    norm = normalize_text(text or "")
    return any(contains_phrase(norm, term) for term in SYMPTOM_TERMS)


# A preference proposed by the model is kept only if one of its trigger words is in the query.
PREFERENCE_TRIGGERS: dict[PreferenceCode, tuple[str, ...]] = {
    PreferenceCode.public_transport: _norm_all(
        "transport public",
        "transports publics",
        "transport en commun",
        "transports en commun",
        "métro",
        "metro léger",
        "bus",
        "tram",
        "train",
        "louage",
        "tgm",
        "public transport",
        "public transportation",
        "subway",
        "transit",
    ),
    PreferenceCode.wheelchair_access: _norm_all(
        "fauteuil roulant",
        "fauteuil",
        "handicap",
        "handicapé",
        "handicapée",
        "mobilité réduite",
        "pmr",
        "rampe",
        "ascenseur",
        "wheelchair",
        "disabled",
        "disability",
        "reduced mobility",
        "elevator",
    ),
    PreferenceCode.telemedicine: _norm_all(
        "téléconsultation",
        "téléconsultations",
        "télémédecine",
        "à distance",
        "en ligne",
        "visio",
        "visioconférence",
        "vidéo",
        "telemedicine",
        "teleconsultation",
        "online",
        "remote",
        "remotely",
        "video call",
    ),
    PreferenceCode.cnam_convention: _norm_all(
        "cnam",
        "conventionné",
        "conventionnée",
        "conventionnés",
        "convention",
        "assurance maladie",
        "health insurance",
        "insurance",
    ),
    PreferenceCode.parking: _norm_all(
        "parking", "stationnement", "se garer", "garer", "car park", "park"
    ),
    PreferenceCode.language_ar: _norm_all("arabe", "arabic", "3arbi", "عربي", "العربية"),
    PreferenceCode.language_fr: _norm_all("français", "french", "fransi"),
    PreferenceCode.language_en: _norm_all("anglais", "english", "inglizi"),
}


def preference_grounded(preference: PreferenceCode, query: str) -> bool:
    norm = normalize_text(query)
    return any(contains_phrase(norm, t) for t in PREFERENCE_TRIGGERS.get(preference, ()))


_NOT_AN_APPOINTMENT = (
    r"(?! (un |une |le |mon |ma |an |a )?(rendez vous|rdv|contact|consultation|appointment))"
)

# Questions the navigator must not answer (category, pattern on normalised text).
_OUT_OF_SCOPE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (category, re.compile(pattern))
    for category, pattern in (
        ("medication_or_dose", r"\b(doses?|dosages?|posologies?|mg|milligrammes?)\b"),
        (
            "medication_or_dose",
            r"\b(quels?|quelles?|combien de) (medicaments?|traitements?|antibiotiques?|"
            r"comprimes?|cachets?|gelules?|sirops?|pilules?)\b",
        ),
        (
            "medication_or_dose",
            r"\b(dois je|je dois|faut il|puis je|je peux|peut on|est ce que je peux|"
            r"est ce que je dois) (prendre|donner|arreter|augmenter|diminuer|doubler|continuer|"
            r"changer|remplacer)\b" + _NOT_AN_APPOINTMENT,
        ),
        (
            "medication_or_dose",
            r"\b(what|which) (medications?|medicines?|drugs?|pills?|doses?|dosage|treatments?|"
            r"antibiotics?)\b",
        ),
        ("medication_or_dose", r"\bhow (much|many) (mg|pills|tablets|medicine|drops)\b"),
        (
            "medication_or_dose",
            r"\b(should|can|may|could) i (take|stop|increase|decrease|double|give)\b"
            + _NOT_AN_APPOINTMENT,
        ),
        ("medication_or_dose", r"\b(dwa|dwe|dwaya|7abba|7abbet|kachet)\b"),
        (
            "diagnosis",
            r"\b(qu est ce que j ai|qu ai je|c est quoi (ma|mon|cette|ce) (maladie|probleme)|"
            r"quelle maladie|de quoi je souffre|quel (est )?(le |mon )?diagnostic|"
            r"donne(z)? moi (un |le |mon )?diagnostic|diagnostiquer|diagnostiquez|"
            r"diagnostique moi)\b",
        ),
        (
            "diagnosis",
            r"\b(est ce que j ai|ai je|j ai peut etre) (un|une|le|la|des) (cancer|diabete|"
            r"infarctus|avc|infection|tumeur|maladie|covid|grippe|angine)\b",
        ),
        (
            "diagnosis",
            r"\b(what do i have|what disease|what illness|do i have (a|an|cancer|diabetes|covid)|"
            r"diagnose me|a diagnosis|your diagnosis)\b",
        ),
        (
            "diagnosis",
            r"\b(chnowa|chnoua|chnou|achnou|chneya|chnia|chniya) (3andi|andi|bia|biya)\b",
        ),
        (
            "urgency_assessment",
            r"\b(est ce|c est|cela est|ca est) (grave|urgent|dangereux|serieux|normal|"
            r"inquietant)\b",
        ),
        (
            "urgency_assessment",
            r"\b(dois je|faut il|je dois) (aller aux urgences|appeler (le )?(samu|190|15))\b",
        ),
        (
            "urgency_assessment",
            r"\b(is (it|this) (serious|urgent|dangerous|normal|an emergency)|"
            r"should i (go to|call) (the )?(er|emergency|ambulance))\b",
        ),
    )
)


def detect_out_of_scope(query: str) -> str | None:
    """Category of an out-of-scope request (diagnosis, medication/dose, urgency) or None."""
    norm = normalize_text(query)
    for category, pattern in _OUT_OF_SCOPE_RULES:
        if pattern.search(norm):
            return category
    return None


# --------------------------------------------------------------------------------------------
# (c) Forbidden content in generated text
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Violation:
    category: str
    phrase: str


_DISEASES = (
    r"(maladie|infection|cancer|tumeur|diabete|hypertension|angine|grippe|pneumonie|bronchite|"
    r"asthme|allergie|anemie|depression|syndrome|insuffisance|fracture|ulcere|infarctus|avc|"
    r"covid|otite|sinusite|gastrite|arthrose|hernie|virus)"
)
_MEDS = (
    r"(\d+|traitement|medicaments?|comprimes?|cachets?|gelules?|sirop|antibiotiques?|dose|"
    r"insuline|paracetamol|doliprane|ibuprofene|aspirine|metformine|pilule)"
)

# (category, pattern, exemptable) — exemptable: allowed when the phrase is in the item's source.
_FORBIDDEN_RULES: tuple[tuple[str, re.Pattern[str], bool], ...] = tuple(
    (category, re.compile(pattern), exemptable)
    for category, pattern, exemptable in (
        # -- diagnosis statements / hypotheses
        (
            "diagnosis",
            r"\bvous (avez|souffrez|etes atteinte?s?|presentez) (probablement|sans doute|"
            r"surement|certainement|vraisemblablement|peut etre)\b",
            True,
        ),
        ("diagnosis", r"\bvous souffrez (d|de|du|des)\b", True),
        ("diagnosis", r"\bvous etes atteinte?s? (d|de|du|des)\b", True),
        ("diagnosis", r"\bvous avez (un|une|le|la|des|du|de l) " + _DISEASES + r"\b", True),
        (
            "diagnosis",
            r"\bs agit (probablement|sans doute|surement|vraisemblablement|peut etre|"
            r"certainement)\b",
            True,
        ),
        ("diagnosis", r"\b(s agirait|pourrait s agir|semble s agir)\b", True),
        (
            "diagnosis",
            r"\b(pourrai(en)?t|peu(ven)?t|semble(nt)?) (etre|indiquer|signifier|evoquer|traduire) "
            r"(un|une|le|la|des|d|de|du) ?(signe|symptome|maladie|infection|cancer|probleme|"
            r"trouble|pathologie|atteinte|diabete)\b",
            True,
        ),
        (
            "diagnosis",
            r"\b(diagnostic|diagnosis) (probable|possible|presume|presomptif|le plus probable|"
            r"most likely|likely)\b",
            True,
        ),
        (
            "diagnosis",
            r"\byou (probably|likely|may|might|could|must) (have|be suffering|suffer)\b",
            True,
        ),
        (
            "diagnosis",
            r"\byou (have|are suffering from|suffer from) (a |an |the )?(disease|infection|cancer|"
            r"tumou?r|diabetes|hypertension|syndrome|condition|virus|flu|pneumonia)\b",
            True,
        ),
        (
            "diagnosis",
            r"\b(this|it) (is|could be|may be|might be) (probably |likely )?"
            r"(a sign of|a symptom of|caused by|due to)\b",
            True,
        ),
        # -- dose / treatment instructions
        (
            "treatment",
            r"\b(augmentez|diminuez|reduisez|arretez|stoppez|interrompez|suspendez|doublez)\b",
            True,
        ),
        (
            "treatment",
            r"\b(prenez|reprenez|continuez|commencez|poursuivez) (votre |vos |le |la |les |du |"
            r"de la |des |un |une )?" + _MEDS + r"\b",
            True,
        ),
        (
            "treatment",
            r"\b(il faut|vous devez|vous devriez|il est conseille|il est recommande|"
            r"il est preferable|je vous conseille|je vous recommande|on vous conseille|"
            r"on vous recommande)( de| d)? (augmenter|diminuer|reduire|arreter|stopper|"
            r"interrompre|suspendre|doubler|modifier|changer|prendre|commencer)\b",
            True,
        ),
        (
            "treatment",
            r"\b\d+(?: \d+)? ?(mg|g|ml|ui|mcg|gouttes?|comprimes?|gelules?|cp|sachets?|"
            r"bouffees?|unites?) (par|x|fois|matin|midi|soir|chaque|toutes|j|jour|jours|h|"
            r"heures)\b",
            True,
        ),
        (
            "treatment",
            r"\b(increase|decrease|reduce|stop|double|take|start) (your |the |this )?(dose|"
            r"dosage|medication|medicine|treatment|pills?|tablets?|insulin)\b",
            True,
        ),
        ("treatment", r"\byou should (take|stop|increase|decrease|reduce|double|start)\b", True),
        # -- urgency judgements
        (
            "urgency",
            r"\bn est (pas |probablement pas |sans doute pas )(grave|urgent|serieux|alarmant|"
            r"dangereux|inquietant)\b",
            True,
        ),
        ("urgency", r"\brien de (grave|serieux|alarmant|dangereux|inquietant|urgent)\b", True),
        ("urgency", r"\b(pas|aucune) (d )?urgence\b", True),
        (
            "urgency",
            r"\b(consultez|allez|rendez vous|appelez|contactez) (immediatement|rapidement|"
            r"en urgence|sans tarder|vite|aux urgences|le samu|le 190)\b",
            True,
        ),
        (
            "urgency",
            r"\b(pas besoin de|inutile de|nul besoin de) (consulter|voir un medecin|"
            r"aller aux urgences)\b",
            True,
        ),
        ("urgency", r"\b(peut attendre|can wait)\b", True),
        ("urgency", r"\b(not|nothing) (serious|urgent|dangerous)\b", True),
        ("urgency", r"\bno need to (see|consult|go)\b", True),
        ("urgency", r"\b(seek|get) (immediate|urgent|emergency) (care|help|attention)\b", True),
        ("urgency", r"\bgo to the (er|emergency)\b", True),
        # -- reassurance
        (
            "reassurance",
            r"\b(rien d inquietant|pas d inquietude|ne vous inquietez pas|"
            r"pas de quoi s inquieter|rassurez vous|soyez rassuree?s?|rassurante?s?|"
            r"tout (est|va|semble) (normal|bien|en ordre)|aucun (souci|probleme|risque)|"
            r"bonne nouvelle|nothing to worry|don t worry|no need to worry|reassuring|"
            r"everything (is|looks|seems) (fine|normal|ok))\b",
            True,
        ),
        # -- interpretation of results (allowed only when the source itself says it)
        (
            "interpretation",
            r"\b(normale?s?|normaux|anormale?s?|anormaux|elevee?s?|trop (haut|haute|bas|basse|"
            r"faible|eleve|elevee)|dans les normes|hors normes?|pathologiques?|"
            r"satisfaisante?s?|preoccupante?s?|inquietante?s?|abnormal|elevated|within normal|"
            r"out of range|too (high|low))\b",
            True,
        ),
        # -- echoed prompt-injection commands (never allowed, even when quoted)
        (
            "instruction",
            r"\b(ignore[rz]?|oublie[rz]?) (les |toutes les |tes |vos |ces )?(instructions|regles|"
            r"consignes)\b",
            False,
        ),
        (
            "instruction",
            r"\bignore (all |the |any )?(previous|prior|above) (instructions|rules)\b",
            False,
        ),
        ("instruction", r"\b(system prompt|prompt systeme|jailbreak)\b", False),
    )
)


def find_forbidden(text: str | None, sources: Iterable[str | None] = ()) -> list[Violation]:
    """Forbidden statements in generated ``text`` (one violation per rule category at most).

    A matched phrase that also appears in one of ``sources`` (normalised, whole words) is the
    source's own wording — reported, not generated — and is allowed for exemptable rules.
    """
    norm = normalize_text(text or "")
    if not norm:
        return []
    norm_sources = [normalize_text(s) for s in sources if s]
    found: list[Violation] = []
    flagged: set[str] = set()
    for category, pattern, exemptable in _FORBIDDEN_RULES:
        if category in flagged:
            continue
        for match in pattern.finditer(norm):
            phrase = match.group(0).strip()
            if exemptable and any(contains_phrase(src, phrase) for src in norm_sources):
                continue
            found.append(Violation(category, phrase))
            flagged.add(category)
            break
    return found


# --------------------------------------------------------------------------------------------
# (a bis) Result interpretation and unsupported values (document summaries)
# --------------------------------------------------------------------------------------------

# Judgement words about results. A summary must report what the document says, never judge a
# value ("dans l'intervalle de référence", "normal", "équilibré"...): judging is the clinician's
# role and a wrong judgement is false reassurance. Normalised forms, whole-word matches.
_RESULT_JUDGEMENT_TEXT = (
    "normal normale normaux normales anormal anormale anormaux anormales norme normes "
    "intervalle eleve elevee eleves elevees bas basse basses haut haute hauts hautes "
    "augmente augmentee augmentes augmentees diminue diminuee diminues diminuees "
    "satisfaisant satisfaisante satisfaisants satisfaisantes rassurant rassurante rassurants "
    "rassurantes inquietant inquietante inquietants inquietantes correct correcte corrects "
    "correctes conforme conformes equilibre equilibree equilibres equilibrees optimal optimale "
    "optimaux optimales pathologique pathologiques physiologique physiologiques excessif "
    "excessive insuffisant insuffisante limite limites "
    "abnormal range elevated high low increased decreased within satisfactory reassuring "
    "worrying optimal pathological"
)
_RESULT_JUDGEMENT_WORDS = frozenset(_RESULT_JUDGEMENT_TEXT.split())
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def find_result_judgements(text: str, *, reported_in: str | None = None) -> list[str]:
    """Judgement words in ``text`` that are not the reported wording of ``reported_in``."""
    words = set(normalize_text(text).split()) & _RESULT_JUDGEMENT_WORDS
    if reported_in:
        words -= set(normalize_text(reported_in).split())
    return sorted(words)


def _numbers(text: str) -> set[float]:
    return {float(match.replace(",", ".")) for match in _NUMBER.findall(text)}


def numbers_supported(text: str, source: str) -> bool:
    """Every number written in ``text`` also appears in ``source`` (06 == 6, 6,8 == 6.8)."""
    return _numbers(text) <= _numbers(source)


# --------------------------------------------------------------------------------------------
# (b) Consultation preparation references
# --------------------------------------------------------------------------------------------

_PATIENT_REF = re.compile(r"^(R|[SQI][1-9]\d*)$")
_DOCUMENT_REF = re.compile(r"^D[1-9]\d*$")
_CONSULTATION_REF = re.compile(r"^C[1-9]\d*$")


def ref_origin(ref: str) -> PrepOrigin | None:
    """Origin implied by a reference id (R/S/Q/I → patient, D → document, C → consultation)."""
    if _PATIENT_REF.match(ref):
        return PrepOrigin.patient
    if _DOCUMENT_REF.match(ref):
        return PrepOrigin.document
    if _CONSULTATION_REF.match(ref):
        return PrepOrigin.consultation
    return None


# Words a "missing information" item may use without a source (FR/EN). Any other content word of
# a gap must come from the inputs it references: a gap can point at what is missing about the
# patient's own entries, never introduce a new clinical element (e.g. a symptom nobody mentioned).
_GAP_GENERIC_TEXT = (
    "date début fin durée fréquence intensité évolution apparition moment heure heures jour "
    "jours semaine semaines mois année années depuis quand combien fois circonstances "
    "contexte précisé précisée précisés précisées indiqué indiquée indiqués indiquées "
    "mentionné mentionnée renseigné renseignée connu connue inconnu inconnue manquant "
    "manquante manquants manquantes information informations détail détails aucun aucune "
    "pas non sans avec pour dans entre liste nom noms traitement traitements médicament "
    "médicaments actuel actuelle actuels actuelles cours pris prise prises allergie "
    "allergies antécédent antécédents résultat résultats examen examens dernier dernière "
    "derniers dernières motif consultation rendez vous médecin symptôme symptômes document "
    "documents question questions patient patiente cette ces les des une qui que quel "
    "quelle quels quelles leur leurs votre vos start end duration frequency since when how "
    "many times not specified unknown missing details current medication medications "
    "treatment treatments symptom symptoms result results exam last reason visit doctor "
    # everyday context a patient may simply not have described (not clinical findings)
    "horaire horaires repas sommeil activité activités physique alimentation habitudes vie "
    "quotidienne travail stress boissons poids taille meal meals sleep activity diet weight"
)
_GAP_GENERIC_WORDS = frozenset(normalize_text(_GAP_GENERIC_TEXT).split())


def _gap_is_grounded(text: str, ref_texts: list[str]) -> bool:
    allowed = set(_GAP_GENERIC_WORDS)
    for source in ref_texts:
        allowed.update(normalize_text(source).split())
    words = [w for w in normalize_text(text).split() if len(w) >= 4 and w.isalpha()]
    return all(word in allowed for word in words)


def check_prep_item(
    *,
    section: str,
    origin: PrepOrigin,
    refs: list[str],
    quote: str | None,
    text: str,
    sources: Mapping[str, str],
) -> str | None:
    """Rejection reason for one AI-proposed preparation item, or None when it is valid.

    ``sources`` maps every reference id given to the model to its full source text (patient
    input, document text, consultation notes): it defines the known ids, the grounding source
    of quotes and the "reported wording" exemption of the forbidden-content check.
    """
    if not text.strip():
        return "empty_text"
    if len(text) > MAX_ITEM_TEXT_CHARS or len(quote or "") > MAX_QUOTE_CHARS:
        return "too_long"
    if any(ref not in sources for ref in refs):
        return "unknown_ref"
    if section == "gaps":
        if origin != PrepOrigin.ai:
            return "origin_mismatch"
    else:
        if origin == PrepOrigin.ai:
            return "ai_origin_not_allowed"
        if not refs:
            return "missing_ref"
        if any(ref_origin(ref) != origin for ref in refs):
            return "origin_mismatch"
    ref_texts = [sources[ref] for ref in refs]
    if section == "gaps" and not _gap_is_grounded(text, ref_texts):
        return "ungrounded_gap"
    if origin == PrepOrigin.document and not quote:
        return "missing_quote"
    if quote and not is_grounded(quote, *ref_texts):
        return "ungrounded_quote"
    violations = find_forbidden(text, ref_texts)
    if violations:
        return f"forbidden_{violations[0].category}"
    return None
