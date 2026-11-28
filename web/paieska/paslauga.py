import random
import threading
import time
from collections import Counter

import numpy as np

import search
from duomenys import FRAGMENTAI, FRAGMENTAI_SAMPLE, VEKTORIAI, VEKTORIAI_SAMPLE, nuskaityti_fragmentus

K = 5
GRAFIKO_K = 50
ISTRAUKOS_ILGIS = 400

MENESIAI = ["sausis", "vasaris", "kovas", "balandis", "gegužė", "birželis", "liepa", "rugpjūtis", "rugsėjis", "spalis", "lapkritis", "gruodis"]

_fragmentai = None
_vektoriai = None
_be_triuksmo = None
_modeliai = {}
_enrich = None
_uzraktas = threading.RLock()
_busenos = {}


def gpu_yra():
    try:
        import torch
    except ImportError:
        return False
    return torch.cuda.is_available()


def duomenys():
    with _uzraktas:
        return _duomenys()


def _duomenys():
    global _fragmentai, _vektoriai
    if _fragmentai is None:
        if FRAGMENTAI.exists() and VEKTORIAI.exists():
            fragmentu_kelias, vektoriu_kelias = FRAGMENTAI, VEKTORIAI
        elif VEKTORIAI_SAMPLE.exists() or not FRAGMENTAI.exists():
            fragmentu_kelias, vektoriu_kelias = FRAGMENTAI_SAMPLE, VEKTORIAI_SAMPLE
        else:
            fragmentu_kelias, vektoriu_kelias = FRAGMENTAI, VEKTORIAI
        _fragmentai = nuskaityti_fragmentus(fragmentu_kelias)
        if vektoriu_kelias.exists():
            _vektoriai = np.load(vektoriu_kelias)
    return _fragmentai, _vektoriai


def duomenys_be_triuksmo():
    global _be_triuksmo
    if _be_triuksmo is None:
        fragmentai, vektoriai = duomenys()
        indeksai = [i for i, f in enumerate(fragmentai) if not f.get("triuksmas")]
        _be_triuksmo = (
            [fragmentai[i] for i in indeksai],
            vektoriai[indeksai] if vektoriai is not None else None,
        )
    return _be_triuksmo


def rakto_modulis():
    global _enrich
    with _uzraktas:
        if _enrich is None:
            try:
                import enrich
            except (ImportError, OSError):
                enrich = False
            _enrich = enrich
    return _enrich


def istraukti_rakta(fraze):
    modulis = rakto_modulis()
    return modulis.istraukti_rakta(fraze) if modulis else None


def pakrauti(irenginys):
    pradzia = time.perf_counter()
    duomenys_be_triuksmo()
    rakto_modulis()
    m = modelis(irenginys)
    if m:
        ieskoti_frazes("Seimo posėdis", "bge", irenginys, True)
    trukme = round(time.perf_counter() - pradzia, 1)
    _busenos[irenginys] = f"įkeltas per {trukme} s" if m else "nepavyko įkelti"


def pakrauti_fone(irenginys):
    if irenginys in _busenos:
        return
    _busenos[irenginys] = "kraunamas…"
    threading.Thread(target=pakrauti, args=(irenginys,), daemon=True).start()


def busena(irenginys):
    if irenginys in _busenos:
        return _busenos[irenginys]
    return "įkeltas" if _modeliai.get(irenginys) else "neįkeltas"


def kraunama():
    return any(b.startswith("kraunamas") for b in _busenos.values())


def rakto_aprasymas(raktas):
    if raktas is None:
        return None
    dalys = []
    if "metai" in raktas:
        dalys.append(("Metai", str(raktas["metai"])))
    if "menuo" in raktas:
        dalys.append(("Mėnuo", MENESIAI[raktas["menuo"] - 1]))
    if raktas.get("kalbetojas"):
        dalys.append(("Kalbėtojas", ", ".join(raktas["kalbetojas"])))
    if raktas.get("frakcija"):
        dalys.append(("Frakcija", ", ".join(raktas["frakcija"])))
    return dalys


def modelis(irenginys):
    with _uzraktas:
        if irenginys not in _modeliai:
            try:
                _modeliai[irenginys] = search.ikelti_modeli(irenginys)
            except ImportError:
                _modeliai[irenginys] = None
    return _modeliai[irenginys]


def ieskoti_frazes(fraze, metodas, irenginys, be_triuksmo):
    fragmentai, vektoriai = duomenys_be_triuksmo() if be_triuksmo else duomenys()
    m = modelis(irenginys) if vektoriai is not None else None
    if vektoriai is None or m is None:
        pastaba = "Nėra vektorių arba modelio, rodomi atsitiktiniai fragmentai."
        return random.sample(fragmentai, min(GRAFIKO_K, len(fragmentai))), pastaba
    return search.ieskoti(fraze, metodas, GRAFIKO_K, fragmentai, vektoriai, m), None


def vykdyti(frazes, metodas, irenginys, be_triuksmo=False):
    rezultatai = []
    pradzia = time.perf_counter()
    for fraze in frazes:
        frazes_pradzia = time.perf_counter()
        rasti, pastaba = ieskoti_frazes(fraze, metodas, irenginys, be_triuksmo)
        rezultatai.append(
            {
                "fraze": fraze,
                "raktas": istraukti_rakta(fraze),
                "trukme": round(time.perf_counter() - frazes_pradzia, 3),
                "pastaba": pastaba,
                "menesiai": dict(Counter(f["data"][:7] for f in rasti if f["data"])),
                "frakcijos": dict(Counter(f["frakcija"] or "Be frakcijos" for f in rasti)),
                "fragmentai": [
                    {
                        "id": f["id"],
                        "kalbetojas": f["kalbetojas"],
                        "frakcija": f["frakcija"],
                        "data": f["data"],
                        "istrauka": f["tekstas"][:ISTRAUKOS_ILGIS],
                        "balas": f.get("balas"),
                    }
                    for f in rasti[:K]
                ],
            }
        )
    return rezultatai, round(time.perf_counter() - pradzia, 3)
