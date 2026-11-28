from duomenys import EVAL
from search import METODAI, ieskoti
from enrich import istraukti_rakta

import json
import re
import unicodedata


FRAZES = EVAL / "frazes.jsonl"
TEISINGI = EVAL / "teisingi.jsonl"


def nuskaityti_jsonl(kelias):
    """Nuskaito JSONL failą ir grąžina įrašų sąrašą."""
    with open(kelias, encoding="utf-8") as failas:
        return [
            json.loads(eilute)
            for eilute in failas
            if eilute.strip()
        ]


def nuskaityti_frazes(kelias=FRAZES):
    """Nuskaito vertinimo klausimus."""
    return nuskaityti_jsonl(kelias)


def nuskaityti_teisingus(kelias=TEISINGI):
    """Grąžina žodyną: klausimo ID -> teisingų fragmentų ID aibė."""
    irasai = nuskaityti_jsonl(kelias)

    teisingi = {}

    for irasas in irasai:
        frazes_id = irasas["frazes_id"]
        fragmentai = irasas["fragmentai"]

        if frazes_id in teisingi:
            raise ValueError(
                f"Pasikartojantis klausimo ID teisingi.jsonl: {frazes_id}"
            )

        teisingi[frazes_id] = set(fragmentai)

    return teisingi


def normalizuoti_reiksme(reiksme):
    """Suvienodina tekstą palyginimui."""
    if reiksme is None:
        return ""

    tekstas = str(reiksme).casefold().strip()
    tekstas = unicodedata.normalize("NFKC", tekstas)
    tekstas = re.sub(r"\s+", " ", tekstas)

    return tekstas


def reiksmu_sarasas(reiksme):
    """Paverčia vieną reikšmę arba sąrašą į normalizuotų reikšmių aibę."""
    if reiksme is None:
        return set()

    if not isinstance(reiksme, (list, tuple, set)):
        reiksme = [reiksme]

    return {
        normalizuoti_reiksme(elementas)
        for elementas in reiksme
        if elementas is not None
    }


def precision_at_k(rezultatu_id, teisingi_id, k=5):
    """
    Apskaičiuoja Precision@k:
    kiek iš pirmų k rezultatų yra teisingi.
    """
    if k <= 0:
        raise ValueError("k turi būti didesnis už 0.")

    if not rezultatu_id:
        return 0.0

    pirmi = rezultatu_id[:k]

    teisingu = sum(
        1
        for fragmento_id in pirmi
        if fragmento_id in teisingi_id
    )

    return teisingu / k


def rakto_tikslumas(frazes):
    """
    Palygina iš frazės ištrauktus raktus su faile nurodytais raktais.

    Vertinami tik klausimai, kurių rusis yra 'su_raktu'.
    """
    laukai = ("kalbetojas", "frakcija", "metai", "menuo")

    teisingu = 0
    is_viso = 0
    detales = {}

    for irasas in frazes:
        if irasas.get("rusis") != "su_raktu":
            continue

        tikras_raktas = irasas.get("raktas")

        if not isinstance(tikras_raktas, dict):
            continue

        fraze = irasas["fraze"]
        istrauktas_raktas = istraukti_rakta(fraze)

        if not isinstance(istrauktas_raktas, dict):
            istrauktas_raktas = {}

        klausimo_teisingi = 0
        klausimo_laukai = 0

        for laukas in laukai:
            tiketinos_reiksmes = reiksmu_sarasas(
                tikras_raktas.get(laukas)
            )

            if not tiketinos_reiksmes:
                continue

            klausimo_laukai += 1
            isgautos_reiksmes = reiksmu_sarasas(
                istrauktas_raktas.get(laukas)
            )

            if tiketinos_reiksmes & isgautos_reiksmes:
                klausimo_teisingi += 1

        if klausimo_laukai:
            teisingu += klausimo_teisingi
            is_viso += klausimo_laukai

            detales[irasas["id"]] = {
                "teisingi_laukai": klausimo_teisingi,
                "visi_laukai": klausimo_laukai,
            }

    tikslumas = teisingu / is_viso if is_viso else 0.0

    return {
        "tikslumas": tikslumas,
        "teisingi": teisingu,
        "is_viso": is_viso,
        "detales": detales,
    }


def patikrinti_duomenis(frazes, teisingi):
    """Patikrina, ar klausimų ir atsakymų failai suderinti."""
    fraziu_id = [irasas["id"] for irasas in frazes]

    if len(fraziu_id) != len(set(fraziu_id)):
        raise ValueError("frazes.jsonl yra pasikartojančių klausimų ID.")

    if set(fraziu_id) != set(teisingi):
        truksta = set(fraziu_id) - set(teisingi)
        papildomi = set(teisingi) - set(fraziu_id)

        raise ValueError(
            "Klausimų ir teisingų fragmentų ID nesutampa. "
            f"Nėra teisingi.jsonl: {sorted(truksta)}. "
            f"Nėra frazes.jsonl: {sorted(papildomi)}."
        )

    for irasas in frazes:
        if not irasas.get("fraze"):
            raise ValueError(
                f"Tuščia frazė, klausimo ID: {irasas['id']}"
            )

        if irasas.get("rusis") not in ("be_rakto", "su_raktu"):
            raise ValueError(
                f"Neteisinga klausimo rūšis, ID: {irasas['id']}"
            )

        if irasas["rusis"] == "be_rakto" and irasas.get("raktas") is not None:
            raise ValueError(
                f"Klausimas {irasas['id']} yra be_rakto, "
                "bet turi nurodytą raktą."
            )

        if irasas["rusis"] == "su_raktu" and not irasas.get("raktas"):
            raise ValueError(
                f"Klausimas {irasas['id']} yra su_raktu, "
                "bet neturi rakto."
            )


def ivertinti(fragmentai, vektoriai=None, modelis=None, k=5):
    """
    Įvertina paieškos metodus pagal teisingų fragmentų failą.

    Parametrai:
        fragmentai: visi fragmentai.
        vektoriai: iš anksto apskaičiuoti fragmentų vektoriai.
        modelis: naudojamas BGE modelis.
        k: kiek pirmųjų paieškos rezultatų vertinti.
    """
    if k <= 0:
        raise ValueError("k turi būti didesnis už 0.")

    if vektoriai is None:
        raise ValueError("Būtina perduoti fragmentų vektorius.")

    if modelis is None:
        raise ValueError("Būtina perduoti BGE modelį.")

    frazes = nuskaityti_frazes()
    teisingi = nuskaityti_teisingus()

    patikrinti_duomenis(frazes, teisingi)

    rezultatai = {}

    for metodas in METODAI:
        tikslumai = []

        for irasas in frazes:
            frazes_id = irasas["id"]
            fraze = irasas["fraze"]

            rasti_fragmentai = ieskoti(
                fraze,
                metodas,
                k,
                fragmentai,
                vektoriai=vektoriai,
                modelis=modelis,
            )

            rezultatu_id = [
                fragmentas["id"]
                for fragmentas in rasti_fragmentai
            ]

            tikslumas = precision_at_k(
                rezultatu_id,
                teisingi[frazes_id],
                k,
            )

            tikslumai.append(tikslumas)

        rezultatai[metodas] = (
            sum(tikslumai) / len(tikslumai)
            if tikslumai else 0.0
        )

    rezultatai["rakto_tikslumas"] = rakto_tikslumas(frazes)

    return rezultatai
