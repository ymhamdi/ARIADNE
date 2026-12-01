"""Synthetic demo data of WASSEL CARE (used by ``scripts/seed.py``).

Everything here is FICTIONAL: centre names carry "Démo" and "(fictif/fictive)" and do not imitate
real Tunisian institutions; phones are null or the invalid pattern "+216 00 000 0NN (fictif)";
coordinates are the governorate reference point + a small offset (approximate); texts are marked
"(donnée fictive)"; availability is never "verified". People are fictional, e-mails @example.com.

Storyline used by the demo (docs/DATABASE.md):
* Salma Démo lives in Gafsa: there is NO cardiology and NO neurology in Gafsa, so
  "cardiologue à Gafsa" shows the nearby fallback ranked by distance (Kasserine, Sidi Bouzid, ...).
* Tunis has 4 cardiology centres (+1 Ariana, +1 Ben Arous) with different public-transport,
  wheelchair, CNAM and language values, so preference ranking is visible.
* Sousse and Sfax offer cardiology and endocrinology-diabetology; one Sousse endocrinology
  service is a telemedicine follow-up programme.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import CenterType, DocumentCategory, Role, ServiceType

SOURCE = "WASSEL CARE — jeu de données synthétique v1 (établissements fictifs)"
VERIFICATION_NOTE = "Établissement fictif créé pour la démonstration : aucune donnée réelle."

# Small offsets (degrees) applied to the governorate reference point, per centre of a governorate.
OFFSETS = ((0.008, -0.006), (-0.011, 0.009), (0.015, 0.012), (-0.006, -0.014), (0.004, 0.018))

HOURS = {
    CenterType.public_hospital: "Consultations lun–sam 8h00–14h00 (donnée fictive)",
    CenterType.private_clinic: "Lun–sam 8h30–19h00 (donnée fictive)",
    CenterType.primary_care_center: "Lun–ven 8h00–17h00, sam 8h00–13h00 (donnée fictive)",
    CenterType.medical_office: "Lun–ven 9h00–18h00 (donnée fictive)",
    CenterType.laboratory: "Lun–sam 7h00–18h00, prélèvements à jeun le matin (donnée fictive)",
    CenterType.imaging_center: "Lun–sam 8h00–18h00 (donnée fictive)",
}
COST_PUBLIC = "Tarif du secteur public, carnet de soins accepté (donnée fictive)"
COST_CNAM = "Conventionné CNAM, tiers payant selon la filière (donnée fictive)"
COST_PRIVATE = "Tarif privé affiché à l'accueil, non conventionné (donnée fictive)"
AVAILABILITY = {
    CenterType.public_hospital: "Consultations le matin, sur rendez-vous (donnée fictive)",
    CenterType.private_clinic: "Sur rendez-vous, délai indicatif 1 à 2 semaines (donnée fictive)",
    CenterType.primary_care_center: "Sans rendez-vous aux heures d'ouverture (donnée fictive)",
    CenterType.medical_office: None,
    CenterType.laboratory: "Prélèvements sans rendez-vous le matin (donnée fictive)",
    CenterType.imaging_center: "Sur rendez-vous (donnée fictive)",
}
TRANSPORT_YES = "Ligne de bus fictive, arrêt à environ 200 m (donnée fictive)"
TRANSPORT_METRO = "Métro léger : station fictive « Démo » à 300 m (donnée fictive)"
TRANSPORT_NO = "Aucune desserte de transport public signalée (donnée fictive)"

CONSULT = {
    "general_medicine": "Consultation de médecine générale",
    "cardiology": "Consultation de cardiologie",
    "endocrinology_diabetology": "Consultation d'endocrinologie-diabétologie",
    "pediatrics": "Consultation de pédiatrie",
    "gynecology_obstetrics": "Consultation de gynécologie-obstétrique",
    "dermatology": "Consultation de dermatologie",
    "ophthalmology": "Consultation d'ophtalmologie",
    "ent": "Consultation ORL",
    "pulmonology": "Consultation de pneumologie",
    "neurology": "Consultation de neurologie",
    "nephrology": "Consultation de néphrologie",
    "orthopedics": "Consultation d'orthopédie-traumatologie",
    "general_surgery": "Consultation de chirurgie générale",
    "internal_medicine": "Consultation de médecine interne",
    "dentistry": "Soins dentaires",
    "nutrition": "Consultation de nutrition",
}


@dataclass(frozen=True)
class ServiceSeed:
    specialty_code: str
    service_type: ServiceType
    name: str
    telemedicine_available: bool | None = None
    appointment_required: bool | None = None
    description: str | None = None


def consult(code: str, *, tele: bool | None = None, rdv: bool | None = True) -> ServiceSeed:
    return ServiceSeed(code, ServiceType.consultation, f"{CONSULT[code]} (démo)", tele, rdv)


LAB = ServiceSeed(
    "laboratory", ServiceType.laboratory_test, "Analyses de biologie médicale (démo)", False, False
)
LAB_HOME = ServiceSeed(
    "laboratory", ServiceType.other, "Prélèvement à domicile (démo)", False, True
)
IMAGING = ServiceSeed("radiology", ServiceType.imaging, "Radiographie et échographie (démo)", False)
PREVENTION = ServiceSeed(
    "general_medicine", ServiceType.other, "Vaccination et prévention (démo)", False, False
)
GP = consult("general_medicine", rdv=False)


@dataclass(frozen=True)
class CenterSeed:
    name: str
    center_type: CenterType
    governorate: str
    city: str
    languages: tuple[str, ...]
    wheelchair: bool | None
    transport: bool | None
    parking: bool | None
    cnam: bool | None
    services: tuple[ServiceSeed, ...]
    transport_info: str | None = None
    cost_info: str | None = None


H, C, P, O, L, I = (  # noqa: E741 - short aliases keep the table below readable
    CenterType.public_hospital,
    CenterType.private_clinic,
    CenterType.primary_care_center,
    CenterType.medical_office,
    CenterType.laboratory,
    CenterType.imaging_center,
)
AR_FR, AR_FR_EN, AR = ("ar", "fr"), ("ar", "fr", "en"), ("ar",)
cardio = consult("cardiology")

CENTERS: tuple[CenterSeed, ...] = (
    # --- Tunis: 4 cardiology centres with different preference values ---------------------
    CenterSeed(
        "Clinique Démo Azur (fictive)",
        C,
        "Tunis",
        "El Menzah",
        AR_FR_EN,
        True,
        True,
        True,
        False,
        (
            consult("cardiology", tele=False),
            ServiceSeed("cardiology", ServiceType.imaging, "Échocardiographie (démo)", False, True),
            consult("internal_medicine"),
            IMAGING,
        ),
        TRANSPORT_METRO,
        COST_PRIVATE,
    ),
    CenterSeed(
        "Centre Médical Démo Méridien (fictif)",
        O,
        "Tunis",
        "Le Bardo",
        AR_FR,
        False,
        True,
        None,
        True,
        (
            consult("cardiology", tele=True),
            ServiceSeed(
                "cardiology",
                ServiceType.follow_up_program,
                "Suivi tensionnel et cardiovasculaire (démo)",
                True,
                True,
            ),
            consult("general_medicine"),
        ),
        TRANSPORT_YES,
        COST_CNAM,
    ),
    CenterSeed(
        "Hôpital Démo Zénith (fictif)",
        H,
        "Tunis",
        "Tunis",
        AR_FR,
        True,
        None,
        False,
        True,
        (
            consult("cardiology", tele=False),
            consult("neurology", tele=False),
            consult("endocrinology_diabetology", tele=False),
            consult("general_surgery", tele=False),
            LAB,
            IMAGING,
        ),
        None,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Cabinet Démo Iris (fictif)",
        O,
        "Tunis",
        "La Marsa",
        ("fr", "en"),
        None,
        False,
        True,
        None,
        (
            consult("cardiology", tele=True),
            ServiceSeed(
                "cardiology", ServiceType.other, "Holter et mesure ambulatoire de la tension (démo)"
            ),
        ),
        TRANSPORT_NO,
        None,
    ),
    CenterSeed(
        "Centre de santé de base Démo Lumière (fictif)",
        P,
        "Tunis",
        "Tunis",
        AR_FR,
        None,
        True,
        False,
        True,
        (GP, PREVENTION),
        TRANSPORT_METRO,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Laboratoire Démo Prisme (fictif)",
        L,
        "Tunis",
        "Tunis",
        AR_FR_EN,
        True,
        True,
        None,
        True,
        (LAB, LAB_HOME),
        TRANSPORT_YES,
        COST_CNAM,
    ),
    # --- Grand Tunis ------------------------------------------------------------------------
    CenterSeed(
        "Polyclinique Démo Horizon (fictive)",
        C,
        "Ariana",
        "La Soukra",
        AR_FR_EN,
        True,
        False,
        True,
        True,
        (
            cardio,
            consult("endocrinology_diabetology"),
            consult("pediatrics"),
            consult("gynecology_obstetrics"),
        ),
        TRANSPORT_NO,
        COST_CNAM,
    ),
    CenterSeed(
        "Centre de santé de base Démo Saphir (fictif)",
        P,
        "Ariana",
        "Raoued",
        AR_FR,
        False,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Clinique Démo Corail (fictive)",
        C,
        "Ben Arous",
        "El Mourouj",
        AR_FR,
        None,
        True,
        True,
        False,
        (cardio, consult("orthopedics"), IMAGING),
        TRANSPORT_YES,
        COST_PRIVATE,
    ),
    CenterSeed(
        "Laboratoire Démo Topaze (fictif)",
        L,
        "Ben Arous",
        "Hammam Lif",
        AR_FR,
        True,
        True,
        False,
        True,
        (LAB, LAB_HOME),
        TRANSPORT_YES,
        COST_CNAM,
    ),
    CenterSeed(
        "Centre de santé de base Démo Cèdre (fictif)",
        P,
        "Manouba",
        "Manouba",
        AR_FR,
        True,
        True,
        None,
        True,
        (GP, consult("pediatrics", rdv=False)),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    # --- North-east and north-west ---------------------------------------------------------
    CenterSeed(
        "Hôpital régional Démo Opale (fictif)",
        H,
        "Nabeul",
        "Nabeul",
        AR_FR,
        True,
        True,
        True,
        True,
        (cardio, consult("gynecology_obstetrics"), consult("general_surgery"), IMAGING, LAB),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Cabinet Démo Sirocco (fictif)",
        O,
        "Nabeul",
        "Hammamet",
        AR_FR_EN,
        False,
        None,
        True,
        False,
        (consult("dermatology"), consult("general_medicine")),
        None,
        COST_PRIVATE,
    ),
    CenterSeed(
        "Centre de santé de base Démo Nacre (fictif)",
        P,
        "Zaghouan",
        "Zaghouan",
        AR_FR,
        None,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Lagune (fictif)",
        H,
        "Bizerte",
        "Bizerte",
        AR_FR,
        True,
        True,
        False,
        True,
        (cardio, consult("pediatrics"), consult("ophthalmology"), IMAGING),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Ancre (fictif)",
        P,
        "Bizerte",
        "Mateur",
        AR,
        None,
        None,
        None,
        True,
        (GP, PREVENTION),
        None,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Colline (fictif)",
        H,
        "Béja",
        "Béja",
        AR_FR,
        True,
        True,
        True,
        True,
        (
            consult("general_medicine"),
            consult("pediatrics"),
            consult("gynecology_obstetrics"),
            LAB,
            IMAGING,
        ),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Chêne (fictif)",
        P,
        "Jendouba",
        "Aïn Draham",
        AR_FR,
        False,
        False,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_NO,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Fougère (fictif)",
        H,
        "Jendouba",
        "Jendouba",
        AR_FR,
        True,
        True,
        None,
        True,
        (
            consult("general_medicine"),
            consult("pediatrics"),
            consult("gynecology_obstetrics"),
            LAB,
            IMAGING,
        ),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Plateau (fictif)",
        P,
        "Le Kef",
        "Tajerouine",
        AR,
        None,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Laboratoire Démo Quartz (fictif)",
        L,
        "Le Kef",
        "Le Kef",
        AR_FR,
        True,
        None,
        True,
        True,
        (LAB, LAB_HOME),
        None,
        COST_CNAM,
    ),
    CenterSeed(
        "Centre d'imagerie Démo Lumen (fictif)",
        I,
        "Le Kef",
        "Le Kef",
        AR_FR,
        True,
        True,
        True,
        None,
        (
            IMAGING,
            ServiceSeed("radiology", ServiceType.imaging, "Mammographie (démo)", False, True),
        ),
        TRANSPORT_YES,
        None,
    ),
    CenterSeed(
        "Centre de santé de base Démo Amande (fictif)",
        P,
        "Siliana",
        "Makthar",
        AR_FR,
        None,
        False,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_NO,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Épi (fictif)",
        H,
        "Siliana",
        "Siliana",
        AR_FR,
        True,
        True,
        True,
        True,
        (consult("general_medicine"), consult("pediatrics"), IMAGING, LAB),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    # --- Sahel ------------------------------------------------------------------------------
    CenterSeed(
        "Clinique Démo Émeraude (fictive)",
        C,
        "Sousse",
        "Sousse",
        AR_FR_EN,
        True,
        True,
        True,
        False,
        (cardio, consult("endocrinology_diabetology"), consult("neurology"), IMAGING),
        TRANSPORT_YES,
        COST_PRIVATE,
    ),
    CenterSeed(
        "Centre Démo Polaris — suivi du diabète (fictif)",
        O,
        "Sousse",
        "Hammam Sousse",
        AR_FR_EN,
        True,
        True,
        None,
        True,
        (
            ServiceSeed(
                "endocrinology_diabetology",
                ServiceType.follow_up_program,
                "Programme de suivi du diabète en téléconsultation (démo)",
                True,
                True,
                "Suivi à distance avec téléconsultations régulières (démo, donnée fictive).",
            ),
            consult("nutrition", tele=True),
        ),
        TRANSPORT_YES,
        COST_CNAM,
    ),
    CenterSeed(
        "Centre de santé de base Démo Galaxie (fictif)",
        P,
        "Sousse",
        "Msaken",
        AR_FR,
        None,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital Démo Phare (fictif)",
        H,
        "Monastir",
        "Monastir",
        AR_FR,
        True,
        True,
        True,
        True,
        (cardio, consult("neurology"), consult("ophthalmology"), LAB),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Cabinet Démo Vague (fictif)",
        O,
        "Monastir",
        "Ksar Hellal",
        AR_FR,
        False,
        True,
        None,
        None,
        (consult("dentistry"), consult("general_medicine")),
        TRANSPORT_YES,
        None,
    ),
    CenterSeed(
        "Hôpital régional Démo Écume (fictif)",
        H,
        "Mahdia",
        "Mahdia",
        AR_FR,
        True,
        None,
        True,
        True,
        (
            consult("general_medicine"),
            consult("pediatrics"),
            consult("gynecology_obstetrics"),
            IMAGING,
        ),
        None,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Mosaïque (fictif)",
        P,
        "Mahdia",
        "El Jem",
        AR_FR,
        None,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    # --- Sfax and the centre ------------------------------------------------------------------
    CenterSeed(
        "Clinique Démo Albatros (fictive)",
        C,
        "Sfax",
        "Sfax",
        AR_FR_EN,
        True,
        True,
        True,
        False,
        (
            cardio,
            consult("endocrinology_diabetology"),
            consult("neurology"),
            consult("nephrology"),
            IMAGING,
        ),
        TRANSPORT_YES,
        COST_PRIVATE,
    ),
    CenterSeed(
        "Hôpital Démo Olivaie (fictif)",
        H,
        "Sfax",
        "Sakiet Ezzit",
        AR_FR,
        True,
        None,
        False,
        True,
        (
            ServiceSeed(
                "cardiology",
                ServiceType.follow_up_program,
                "Suivi cardiologique (démo)",
                False,
                True,
            ),
            consult("endocrinology_diabetology"),
            consult("pulmonology"),
            LAB,
        ),
        None,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Amphore (fictif)",
        P,
        "Sfax",
        "Sakiet Eddaier",
        AR,
        None,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Aquila (fictif)",
        H,
        "Kairouan",
        "Kairouan",
        AR_FR,
        True,
        True,
        True,
        True,
        (cardio, consult("pediatrics"), consult("general_medicine"), LAB, IMAGING),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Bassin (fictif)",
        P,
        "Kairouan",
        "Haffouz",
        AR,
        None,
        False,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_NO,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Alfa (fictif)",
        H,
        "Kasserine",
        "Kasserine",
        AR_FR,
        True,
        True,
        True,
        True,
        (cardio, consult("general_medicine"), consult("pediatrics"), LAB, IMAGING),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Romarin (fictif)",
        P,
        "Kasserine",
        "Sbeitla",
        AR_FR,
        None,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Steppe (fictif)",
        H,
        "Sidi Bouzid",
        "Sidi Bouzid",
        AR_FR,
        True,
        False,
        True,
        True,
        (cardio, consult("gynecology_obstetrics"), LAB, IMAGING),
        TRANSPORT_NO,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Verger (fictif)",
        P,
        "Sidi Bouzid",
        "Regueb",
        AR,
        None,
        None,
        None,
        True,
        (GP, PREVENTION),
        None,
        COST_PUBLIC,
    ),
    # --- South ------------------------------------------------------------------------------------
    CenterSeed(
        "Hôpital régional Démo Golfe (fictif)",
        H,
        "Gabès",
        "Gabès",
        AR_FR,
        True,
        True,
        True,
        True,
        (cardio, consult("pulmonology"), LAB, IMAGING),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Cabinet Démo Henné (fictif)",
        O,
        "Gabès",
        "Gabès",
        AR_FR,
        False,
        True,
        None,
        False,
        (consult("dermatology"), consult("general_medicine")),
        TRANSPORT_YES,
        COST_PRIVATE,
    ),
    CenterSeed(
        "Clinique Démo Mirage (fictive)",
        C,
        "Médenine",
        "Djerba",
        AR_FR_EN,
        True,
        False,
        True,
        False,
        (cardio, consult("ophthalmology"), consult("ent"), IMAGING),
        TRANSPORT_NO,
        COST_PRIVATE,
    ),
    CenterSeed(
        "Centre de santé de base Démo Ksar (fictif)",
        P,
        "Médenine",
        "Ben Guerdane",
        AR,
        None,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Dune (fictif)",
        P,
        "Tataouine",
        "Remada",
        AR,
        None,
        False,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_NO,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Météore (fictif)",
        H,
        "Tataouine",
        "Tataouine",
        AR_FR,
        True,
        True,
        True,
        True,
        (consult("general_medicine"), consult("pediatrics"), LAB, IMAGING),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    # Gafsa: NO cardiology and NO neurology (demonstrates the nearby fallback).
    CenterSeed(
        "Centre de santé de base Démo Oasis (fictif)",
        P,
        "Gafsa",
        "Gafsa",
        AR_FR,
        False,
        True,
        None,
        True,
        (
            GP,
            ServiceSeed(
                "general_medicine",
                ServiceType.follow_up_program,
                "Suivi des maladies chroniques (démo)",
                False,
                True,
            ),
            PREVENTION,
        ),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Hôpital régional Démo Sablier (fictif)",
        H,
        "Gafsa",
        "Gafsa",
        AR_FR,
        True,
        True,
        True,
        True,
        (
            consult("general_medicine"),
            consult("pediatrics"),
            consult("gynecology_obstetrics"),
            consult("general_surgery"),
            LAB,
            IMAGING,
        ),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Laboratoire Démo Turquoise (fictif)",
        L,
        "Gafsa",
        "Metlaoui",
        AR_FR,
        None,
        True,
        None,
        True,
        (LAB, LAB_HOME),
        TRANSPORT_YES,
        COST_CNAM,
    ),
    CenterSeed(
        "Centre de santé de base Démo Caravane (fictif)",
        P,
        "Tozeur",
        "Nefta",
        AR_FR,
        None,
        True,
        None,
        True,
        (GP, PREVENTION),
        TRANSPORT_YES,
        COST_PUBLIC,
    ),
    CenterSeed(
        "Centre de santé de base Démo Gazelle (fictif)",
        P,
        "Kébili",
        "Douz",
        AR,
        False,
        None,
        None,
        True,
        (GP, PREVENTION),
        None,
        COST_PUBLIC,
    ),
)


# --- demo accounts -----------------------------------------------------------------------------


@dataclass(frozen=True)
class UserSeed:
    email: str
    full_name: str
    role: Role
    governorate: str | None = None
    city: str | None = None
    birth_year: int | None = None
    accessibility_needs: tuple[str, ...] = ()
    specialty_code: str | None = None
    license_number: str | None = None
    verified: bool = False
    practice_center: str | None = None


ADMIN = UserSeed("admin.demo@example.com", "Admin Démo", Role.admin)
SALMA = UserSeed(
    "patient.demo@example.com",
    "Salma Démo",
    Role.patient,
    "Gafsa",
    "Gafsa",
    1968,
    ("public_transport",),
)
HEDI = UserSeed(
    "patient2.demo@example.com",
    "Hédi Démo",
    Role.patient,
    "Kasserine",
    "Sbeitla",
    1975,
    ("wheelchair_access",),
)
KARIM = UserSeed(
    "dr.demo@example.com",
    "Dr Karim Démo",
    Role.doctor,
    specialty_code="cardiology",
    license_number="FICTIF-0001",
    verified=True,
    practice_center="Centre Médical Démo Méridien (fictif)",
)
LEILA = UserSeed(
    "dr.endo.demo@example.com",
    "Dr Leila Démo",
    Role.doctor,
    specialty_code="endocrinology_diabetology",
    license_number="FICTIF-0002",
    verified=True,
    practice_center="Centre Démo Polaris — suivi du diabète (fictif)",
)
SAMI = UserSeed(
    "dr.pending.demo@example.com",
    "Dr Sami Démo",
    Role.doctor,
    specialty_code="pediatrics",
    license_number="FICTIF-0003",
    verified=False,
)
YOUSSEF = UserSeed("aidant.demo@example.com", "Youssef Démo", Role.caregiver)

USERS: tuple[UserSeed, ...] = (ADMIN, SALMA, HEDI, KARIM, LEILA, SAMI, YOUSSEF)
DOCTOR_VERIFICATION_NOTE = (
    "Compte fictif marqué vérifié pour la démonstration (aucune vérification réelle)."
)


# --- demo documents (files in backend/demo_data/documents, see make_demo_documents.py) -----------


@dataclass(frozen=True)
class DocumentSeed:
    filename: str
    mime_type: str
    title: str
    category: DocumentCategory
    document_date: str  # ISO date printed on the document


CARDIO_REPORT_DOC = DocumentSeed(
    "compte-rendu-cardiologie-fictif.pdf",
    "application/pdf",
    "Compte rendu de consultation de cardiologie (fictif)",
    DocumentCategory.medical_report,
    "2026-10-02",
)
LAB_RESULTS_DOC = DocumentSeed(
    "analyses-biologiques-fictives.pdf",
    "application/pdf",
    "Analyses biologiques du 24/09/2026 (fictives)",
    DocumentCategory.lab_result,
    "2026-09-24",
)
PRESCRIPTION_DOC = DocumentSeed(
    "ordonnance-fictive.png",
    "image/png",
    "Ordonnance du 02/10/2026 (fictive)",
    DocumentCategory.prescription,
    "2026-10-02",
)
GLYCEMIA_DOC = DocumentSeed(
    "suivi-glycemie-fictif.pdf",
    "application/pdf",
    "Fiche de suivi glycémique (fictive)",
    DocumentCategory.lab_result,
    "2026-11-10",
)
DOCUMENT_NOTE = "Document fictif de démonstration (aucune donnée réelle)."

# --- Salma's patient-entered texts (all simulated) -----------------------------------------------

PREP_REASON = "Contrôle cardiologique prévu avec le Dr Karim Démo"
PREP_SYMPTOM = "Fatigue en fin de journée"
PREP_QUESTIONS = (
    "Dois-je refaire un électrocardiogramme lors du contrôle ?",
    "Puis-je faire le bilan lipidique au laboratoire de Metlaoui ?",
)
PREP_INFO = "Je viens de Gafsa en transport public : un rendez-vous en fin de matinée m'arrange."
CARE_PLAN_INSTRUCTIONS = (
    "Contrôle dans 4 mois avec bilan lipidique (cholestérol total, LDL-cholestérol). Apporter le "
    "compte rendu de consultation et les derniers résultats d'analyses. (Consigne fictive de "
    "démonstration.)"
)
