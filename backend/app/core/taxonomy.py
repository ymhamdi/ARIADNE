"""Closed vocabularies and deterministic normalisation helpers.

The AI never invents a specialty or a place: its output is constrained to the codes below and
then re-checked with these helpers. Everything here is plain data + pure functions so it can be
used by the API, the AI validators, the seed script and the tests alike.

Content notes (to be reviewed by a native Arabic speaker / clinician, see docs/AI_DOCUMENTATION.md):
* Specialty synonyms are names of the *specialty or specialist only* — never body parts or
  symptoms (mapping symptoms to a specialty would be triage, which WASSEL CARE does not do).
* Governorate coordinates are approximate reference points (chief towns), used only to rank
  results by straight-line distance. They are labelled as estimates in the UI.
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field

# --------------------------------------------------------------------------------------------
# Text normalisation
# --------------------------------------------------------------------------------------------

_PUNCT = re.compile(r"[\-‐-―'’`´_/\\.,;:!?()\[\]{}\"«»+*&|]+")
_SPACES = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Lower-case, strip accents/diacritics and punctuation, collapse spaces."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _SPACES.sub(" ", _PUNCT.sub(" ", stripped.lower())).strip()


def contains_phrase(normalized_text: str, normalized_phrase: str) -> bool:
    """Whole-word containment on already-normalised strings."""
    if not normalized_phrase:
        return False
    return f" {normalized_phrase} " in f" {normalized_text} "


# --------------------------------------------------------------------------------------------
# Specialties
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Specialty:
    code: str
    name_fr: str
    name_en: str
    name_ar: str
    synonyms: tuple[str, ...] = field(default_factory=tuple)

    def all_terms(self) -> tuple[str, ...]:
        return (
            self.code.replace("_", " "),
            self.name_fr,
            self.name_en,
            self.name_ar,
            *self.synonyms,
        )


SPECIALTIES: tuple[Specialty, ...] = (
    Specialty(
        "general_medicine",
        "Médecine générale",
        "General practice",
        "الطب العام",
        (
            "médecin généraliste",
            "généraliste",
            "medecin de famille",
            "médecine de famille",
            "general practitioner",
            "family doctor",
            "gp",
            "tbib generaliste",
        ),
    ),
    Specialty(
        "cardiology",
        "Cardiologie",
        "Cardiology",
        "طب القلب",
        ("cardiologue", "cardiologist", "cardiologie"),
    ),
    Specialty(
        "endocrinology_diabetology",
        "Endocrinologie-diabétologie",
        "Endocrinology and diabetology",
        "الغدد الصماء والسكري",
        (
            "endocrinologue",
            "diabétologue",
            "endocrinologie",
            "diabétologie",
            "endocrinologist",
            "diabetologist",
            "diabetes specialist",
        ),
    ),
    Specialty(
        "pediatrics",
        "Pédiatrie",
        "Pediatrics",
        "طب الأطفال",
        ("pédiatre", "pediatrician", "paediatrician", "paediatrics"),
    ),
    Specialty(
        "gynecology_obstetrics",
        "Gynécologie-obstétrique",
        "Obstetrics and gynecology",
        "أمراض النساء والتوليد",
        (
            "gynécologue",
            "gynéco",
            "obstétricien",
            "gynecologist",
            "obstetrician",
            "gynecology",
            "gynécologie",
            "obstétrique",
        ),
    ),
    Specialty(
        "dermatology",
        "Dermatologie",
        "Dermatology",
        "الأمراض الجلدية",
        ("dermatologue", "dermatologist"),
    ),
    Specialty(
        "ophthalmology",
        "Ophtalmologie",
        "Ophthalmology",
        "طب العيون",
        ("ophtalmologue", "ophtalmo", "oculiste", "ophthalmologist"),
    ),
    Specialty(
        "ent",
        "Oto-rhino-laryngologie (ORL)",
        "Ear, nose and throat (ENT)",
        "الأنف والأذن والحنجرة",
        ("orl", "oto rhino laryngologiste", "oto rhino", "otorhinolaryngologist", "ent specialist"),
    ),
    Specialty(
        "pulmonology",
        "Pneumologie",
        "Pulmonology",
        "الأمراض الصدرية",
        ("pneumologue", "pulmonologist", "pneumo"),
    ),
    Specialty(
        "gastroenterology",
        "Gastro-entérologie",
        "Gastroenterology",
        "أمراض الجهاز الهضمي",
        ("gastro entérologue", "gastroentérologue", "gastroenterologist", "gastro enterologie"),
    ),
    Specialty("neurology", "Neurologie", "Neurology", "طب الأعصاب", ("neurologue", "neurologist")),
    Specialty(
        "psychiatry", "Psychiatrie", "Psychiatry", "الطب النفسي", ("psychiatre", "psychiatrist")
    ),
    Specialty(
        "psychology",
        "Psychologie (consultation)",
        "Psychology (counselling)",
        "علم النفس",
        ("psychologue", "psychologist", "psychothérapeute", "therapist"),
    ),
    Specialty(
        "rheumatology",
        "Rhumatologie",
        "Rheumatology",
        "أمراض الروماتيزم",
        ("rhumatologue", "rheumatologist"),
    ),
    Specialty(
        "nephrology", "Néphrologie", "Nephrology", "أمراض الكلى", ("néphrologue", "nephrologist")
    ),
    Specialty("urology", "Urologie", "Urology", "المسالك البولية", ("urologue", "urologist")),
    Specialty(
        "orthopedics",
        "Orthopédie-traumatologie",
        "Orthopedics and traumatology",
        "جراحة العظام",
        ("orthopédiste", "chirurgien orthopédiste", "orthopedist", "orthopaedics", "orthopédie"),
    ),
    Specialty(
        "oncology",
        "Oncologie",
        "Oncology",
        "طب الأورام",
        ("oncologue", "cancérologue", "oncologist", "cancérologie"),
    ),
    Specialty(
        "general_surgery",
        "Chirurgie générale",
        "General surgery",
        "الجراحة العامة",
        ("chirurgien", "chirurgien généraliste", "surgeon", "chirurgie"),
    ),
    Specialty(
        "internal_medicine",
        "Médecine interne",
        "Internal medicine",
        "الطب الباطني",
        ("interniste", "internist"),
    ),
    Specialty(
        "dentistry",
        "Médecine dentaire",
        "Dentistry",
        "طب الأسنان",
        ("dentiste", "dentist", "chirurgien dentiste"),
    ),
    Specialty(
        "physiotherapy",
        "Kinésithérapie et rééducation",
        "Physiotherapy and rehabilitation",
        "العلاج الطبيعي",
        (
            "kinésithérapeute",
            "kiné",
            "kinésithérapie",
            "physiotherapist",
            "rééducation",
            "physiothérapie",
        ),
    ),
    Specialty(
        "radiology",
        "Radiologie et imagerie médicale",
        "Radiology and medical imaging",
        "الأشعة والتصوير الطبي",
        (
            "radiologue",
            "radiologie",
            "imagerie médicale",
            "radiologist",
            "imaging center",
            "centre d imagerie",
        ),
    ),
    Specialty(
        "laboratory",
        "Laboratoire d'analyses médicales",
        "Medical laboratory",
        "مخبر التحاليل الطبية",
        (
            "laboratoire",
            "labo",
            "laboratoire d analyses",
            "analyses médicales",
            "medical lab",
            "laboratory",
        ),
    ),
    Specialty(
        "nutrition",
        "Nutrition et diététique",
        "Nutrition and dietetics",
        "التغذية",
        ("nutritionniste", "diététicien", "diététicienne", "nutritionist", "dietitian"),
    ),
)

SPECIALTIES_BY_CODE: dict[str, Specialty] = {s.code: s for s in SPECIALTIES}
SPECIALTY_CODES: tuple[str, ...] = tuple(s.code for s in SPECIALTIES)

_SPECIALTY_TERMS: list[tuple[str, str]] = sorted(
    {
        (normalize_text(term), spec.code)
        for spec in SPECIALTIES
        for term in spec.all_terms()
        if term
    },
    key=lambda pair: -len(pair[0]),
)


def specialty_name_fr(code: str | None) -> str | None:
    spec = SPECIALTIES_BY_CODE.get(code or "")
    return spec.name_fr if spec else None


def find_specialties_in_text(text: str) -> list[str]:
    """Specialty codes whose name/specialist title appears verbatim (whole words) in ``text``."""
    # Longest terms first; a matched term is blanked out so its sub-terms cannot match again
    # ("chirurgien dentiste" → dentistry only, not general surgery too).
    padded = f" {normalize_text(text)} "
    found: list[str] = []
    for term, code in _SPECIALTY_TERMS:
        needle = f" {term} "
        if needle in padded:
            padded = padded.replace(needle, " | ")
            if code not in found:
                found.append(code)
    return found


def resolve_specialty_code(text: str | None) -> str | None:
    """Map a code, a name or a synonym to a specialty code (exact normalised match first)."""
    if not text:
        return None
    if text in SPECIALTIES_BY_CODE:
        return text
    norm = normalize_text(text)
    for term, code in _SPECIALTY_TERMS:
        if norm == term:
            return code
    matches = find_specialties_in_text(text)
    return matches[0] if len(matches) == 1 else None


# --------------------------------------------------------------------------------------------
# Places
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Governorate:
    name: str
    name_ar: str
    latitude: float
    longitude: float


# Reference point = chief town, approximate coordinates (WGS84).
GOVERNORATES: tuple[Governorate, ...] = (
    Governorate("Tunis", "تونس", 36.8065, 10.1815),
    Governorate("Ariana", "أريانة", 36.8625, 10.1956),
    Governorate("Ben Arous", "بن عروس", 36.7531, 10.2189),
    Governorate("Manouba", "منوبة", 36.8081, 10.0972),
    Governorate("Nabeul", "نابل", 36.4561, 10.7376),
    Governorate("Zaghouan", "زغوان", 36.4029, 10.1429),
    Governorate("Bizerte", "بنزرت", 37.2744, 9.8739),
    Governorate("Béja", "باجة", 36.7256, 9.1817),
    Governorate("Jendouba", "جندوبة", 36.5011, 8.7802),
    Governorate("Le Kef", "الكاف", 36.1822, 8.7148),
    Governorate("Siliana", "سليانة", 36.0849, 9.3708),
    Governorate("Sousse", "سوسة", 35.8256, 10.6360),
    Governorate("Monastir", "المنستير", 35.7643, 10.8113),
    Governorate("Mahdia", "المهدية", 35.5047, 11.0622),
    Governorate("Sfax", "صفاقس", 34.7406, 10.7603),
    Governorate("Kairouan", "القيروان", 35.6781, 10.0963),
    Governorate("Kasserine", "القصرين", 35.1676, 8.8365),
    Governorate("Sidi Bouzid", "سيدي بوزيد", 35.0382, 9.4849),
    Governorate("Gabès", "قابس", 33.8815, 10.0982),
    Governorate("Médenine", "مدنين", 33.3549, 10.5055),
    Governorate("Tataouine", "تطاوين", 32.9297, 10.4518),
    Governorate("Gafsa", "قفصة", 34.4250, 8.7842),
    Governorate("Tozeur", "توزر", 33.9197, 8.1335),
    Governorate("Kébili", "قبلي", 33.7044, 8.9690),
)

GOVERNORATES_BY_NAME: dict[str, Governorate] = {g.name: g for g in GOVERNORATES}
GOVERNORATE_NAMES: tuple[str, ...] = tuple(g.name for g in GOVERNORATES)

_GOVERNORATE_ALIASES: dict[str, str] = {
    **{normalize_text(g.name): g.name for g in GOVERNORATES},
    **{normalize_text(g.name_ar): g.name for g in GOVERNORATES},
    "kef": "Le Kef",
    "el kef": "Le Kef",
    "la manouba": "Manouba",
    "gabes": "Gabès",
    "medenine": "Médenine",
    "kebili": "Kébili",
    "beja": "Béja",
}

# Multi-governorate regions commonly used in everyday speech.
REGION_ALIASES: dict[str, tuple[str, ...]] = {
    "grand tunis": ("Tunis", "Ariana", "Ben Arous", "Manouba"),
    "sahel": ("Sousse", "Monastir", "Mahdia"),
    "cap bon": ("Nabeul",),
}

# Well-known towns → governorate (only unambiguous ones). Cities stored in the directory are
# also used at runtime by services.directory_service.resolve_location.
CITY_HINTS: dict[str, str] = {
    "la marsa": "Tunis",
    "carthage": "Tunis",
    "le bardo": "Tunis",
    "bardo": "Tunis",
    "la goulette": "Tunis",
    "sidi bou said": "Tunis",
    "el menzah": "Tunis",
    "ariana ville": "Ariana",
    "la soukra": "Ariana",
    "raoued": "Ariana",
    "rades": "Ben Arous",
    "ezzahra": "Ben Arous",
    "hammam lif": "Ben Arous",
    "el mourouj": "Ben Arous",
    "hammamet": "Nabeul",
    "kelibia": "Nabeul",
    "korba": "Nabeul",
    "menzel temime": "Nabeul",
    "menzel bourguiba": "Bizerte",
    "mateur": "Bizerte",
    "tabarka": "Jendouba",
    "ain draham": "Jendouba",
    "tajerouine": "Le Kef",
    "makthar": "Siliana",
    "msaken": "Sousse",
    "hammam sousse": "Sousse",
    "enfidha": "Sousse",
    "ksar hellal": "Monastir",
    "moknine": "Monastir",
    "el jem": "Mahdia",
    "ksour essef": "Mahdia",
    "sakiet ezzit": "Sfax",
    "sakiet eddaier": "Sfax",
    "sbeitla": "Kasserine",
    "feriana": "Kasserine",
    "regueb": "Sidi Bouzid",
    "meknassy": "Sidi Bouzid",
    "djerba": "Médenine",
    "houmt souk": "Médenine",
    "zarzis": "Médenine",
    "ben guerdane": "Médenine",
    "remada": "Tataouine",
    "metlaoui": "Gafsa",
    "redeyef": "Gafsa",
    "nefta": "Tozeur",
    "douz": "Kébili",
}


def canonical_governorate(text: str | None) -> str | None:
    """Exact (accent/case-insensitive) governorate name, or None."""
    if not text:
        return None
    return _GOVERNORATE_ALIASES.get(normalize_text(text))


def find_place_terms(text: str) -> list[tuple[str, str]]:
    """Static place mentions found in ``text`` as (kind, canonical) pairs, longest first.

    kind ∈ {"region_alias", "city", "governorate"}; for cities the canonical value is the
    normalised city name (its governorate is ``CITY_HINTS[value]``).
    """
    norm = normalize_text(text)
    hits: list[tuple[int, str, str]] = []
    for alias in REGION_ALIASES:
        if contains_phrase(norm, alias):
            hits.append((len(alias), "region_alias", alias))
    for city in CITY_HINTS:
        if contains_phrase(norm, city):
            hits.append((len(city), "city", city))
    for alias, name in _GOVERNORATE_ALIASES.items():
        if contains_phrase(norm, alias):
            hits.append((len(alias), "governorate", name))
    hits.sort(key=lambda h: -h[0])
    return [(kind, value) for _, kind, value in hits]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle (straight-line) distance in kilometres."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# --------------------------------------------------------------------------------------------
# Navigator preferences (closed vocabulary)
# --------------------------------------------------------------------------------------------

PREFERENCE_LABELS_FR: dict[str, str] = {
    "public_transport": "Accessible en transport public",
    "wheelchair_access": "Accessible en fauteuil roulant",
    "telemedicine": "Téléconsultation possible",
    "cnam_convention": "Conventionné CNAM",
    "parking": "Parking disponible",
    "language_ar": "Consultation en arabe",
    "language_fr": "Consultation en français",
    "language_en": "Consultation en anglais",
}
PREFERENCE_CODES: tuple[str, ...] = tuple(PREFERENCE_LABELS_FR)
CENTER_LANGUAGES: tuple[str, ...] = ("ar", "fr", "en")

# --------------------------------------------------------------------------------------------
# Static safety notice
# --------------------------------------------------------------------------------------------

EMERGENCY_NUMBER = "190"
EMERGENCY_NOTICE_FR = (
    "WASSEL CARE ne peut pas évaluer l'urgence d'une situation et ne pose pas de diagnostic. "
    "Si vous pensez que votre vie ou celle d'un proche est en danger, appelez immédiatement le "
    "190 (SAMU) ou rendez-vous aux urgences les plus proches."
)

# Phrases that make the (always present) emergency notice more prominent. This is a fixed,
# deliberately over-inclusive keyword list — not an assessment of urgency.
ALARM_PHRASES: tuple[str, ...] = tuple(
    normalize_text(p)
    for p in (
        "douleur thoracique",
        "douleur à la poitrine",
        "douleur dans la poitrine",
        "mal à la poitrine",
        "difficulté à respirer",
        "du mal à respirer",
        "j'étouffe",
        "étouffement",
        "perte de connaissance",
        "évanoui",
        "évanouie",
        "inconscient",
        "inconsciente",
        "convulsion",
        "paralysie",
        "visage paralysé",
        "avc",
        "crise cardiaque",
        "infarctus",
        "saignement abondant",
        "hémorragie",
        "vomit du sang",
        "crache du sang",
        "suicide",
        "me suicider",
        "me tuer",
        "envie de mourir",
        "overdose",
        "intoxication",
        "chest pain",
        "can't breathe",
        "cannot breathe",
        "trouble breathing",
        "unconscious",
        "fainted",
        "seizure",
        "stroke",
        "heart attack",
        "heavy bleeding",
        "kill myself",
        "ألم في الصدر",
        "ضيق في التنفس",
        "فقدان الوعي",
        "نزيف",
        "انتحار",
    )
)


def contains_alarm_phrase(text: str) -> bool:
    norm = normalize_text(text)
    return any(contains_phrase(norm, phrase) for phrase in ALARM_PHRASES)
