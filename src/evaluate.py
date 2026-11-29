import argparse
import time

import search
from duomenys import EVAL, FRAGMENTAI_SAMPLE, VEKTORIAI_SAMPLE, nuskaityti_jsonl, nuskaityti_vektorius
from enrich import RAKTO_BUDAI, ner_modelis

FRAZES = EVAL / "frazes.jsonl"
TEISINGI = EVAL / "teisingi.jsonl"
RAKTO_LAUKAI = ("kalbetojas", "frakcija", "metai", "menuo")
VARIANTAI = [
    ("bge", "bge", True),
    ("raktas_bge", "raktas_bge", True),
    ("spacy_bge", "spacy_bge", True),
]
RUSYS = ("be_rakto", "su_raktu")


def nuskaityti_frazes(kelias=FRAZES):
    return nuskaityti_jsonl(kelias)


def nuskaityti_teisingus(kelias=TEISINGI):
    return {irasas["frazes_id"]: set(irasas["fragmentai"]) for irasas in nuskaityti_jsonl(kelias)}


def precision_at_k(rezultatu_id, teisingi_id, k=5):
    if k <= 0:
        return 0.0
    return sum(1 for i in rezultatu_id[:k] if i in teisingi_id) / k


def pataikyta(rezultatu_id, teisingi_id, k=5):
    return any(i in teisingi_id for i in rezultatu_id[:k])


def pirma_vieta(rezultatu_id, teisingi_id):
    for vieta, i in enumerate(rezultatu_id, 1):
        if i in teisingi_id:
            return vieta
    return None


def aibe(reiksme):
    if reiksme is None:
        return set()
    if not isinstance(reiksme, (list, tuple, set)):
        reiksme = [reiksme]
    return {str(r).casefold().strip() for r in reiksme}


def rakto_tikslumas(frazes, istraukti):
    teisingu = 0
    klaidos = []
    laukai = {l: {"rasta_teisingu": 0, "rasta": 0, "reikia": 0} for l in RAKTO_LAUKAI}
    for irasas in frazes:
        tikras = irasas.get("raktas") or {}
        gautas = istraukti(irasas["fraze"])
        for l in RAKTO_LAUKAI:
            a, b = aibe(tikras.get(l)), aibe(gautas.get(l))
            laukai[l]["rasta_teisingu"] += len(a & b)
            laukai[l]["rasta"] += len(b)
            laukai[l]["reikia"] += len(a)
        if all(aibe(tikras.get(l)) == aibe(gautas.get(l)) for l in RAKTO_LAUKAI):
            teisingu += 1
        else:
            klaidos.append((irasas["id"], irasas["fraze"], tikras, gautas))
    return teisingu, len(frazes), laukai, klaidos


def spausdinti_rakta(pavadinimas, teisingu, is_viso, laukai, klaidos):
    print(f"Rakto ištraukimas ({pavadinimas}): {teisingu}/{is_viso} frazių teisingai")
    for l, s in laukai.items():
        if s["reikia"]:
            p = f"{s['rasta_teisingu'] / s['rasta']:.2f}" if s["rasta"] else "  – "
            r = s["rasta_teisingu"] / s["reikia"]
            print(f"  {l:10} precision {p}  recall {r:.2f} ({s['rasta_teisingu']}/{s['reikia']})")
    for id, fraze, tikras, gautas in klaidos:
        print(f"  {id:>3} {fraze} | tikėtasi {tikras} | gauta {gautas}")
    print()


def ivertinti(frazes, teisingi, fragmentai, vektoriai, modelis, k=5):
    rezultatai = {}
    for pavadinimas, metodas, be_triuksmo in VARIANTAI:
        eilutes = []
        for irasas in frazes:
            t = time.perf_counter()
            rasti = search.ieskoti(irasas["fraze"], metodas, 50, fragmentai, vektoriai, modelis, be_triuksmo)
            trukme = time.perf_counter() - t
            ids = [r["id"] for r in rasti]
            tikri = teisingi[irasas["id"]]
            eilutes.append({
                "id": irasas["id"],
                "rusis": irasas["rusis"],
                "p": precision_at_k(ids, tikri, k),
                "hit": pataikyta(ids, tikri, k),
                "vieta": pirma_vieta(ids, tikri),
                "trukme": trukme,
            })
        rezultatai[pavadinimas] = eilutes
    return rezultatai


def suvestine(eilutes):
    n = len(eilutes)
    return {
        "n": n,
        "p": sum(e["p"] for e in eilutes) / n,
        "hit": sum(e["hit"] for e in eilutes),
        "mrr": sum(1 / e["vieta"] for e in eilutes if e["vieta"]) / n,
        "trukme": sum(e["trukme"] for e in eilutes) / n,
    }


def spausdinti(rezultatai, k):
    print(f"{'variantas':20} {'frazės':9} {'P@' + str(k):>6} {'hit@' + str(k):>7} {'MRR':>6} {'s/frazei':>9}")
    for pavadinimas, eilutes in rezultatai.items():
        for rusis in RUSYS + ("visos",):
            grupe = [e for e in eilutes if rusis == "visos" or e["rusis"] == rusis]
            s = suvestine(grupe)
            print(f"{pavadinimas:20} {rusis:9} {s['p']:6.3f} {s['hit']:>3}/{s['n']:<3} {s['mrr']:6.3f} {s['trukme']:9.3f}")
        print()


def spausdinti_frazes(frazes, rezultatai):
    vardai = list(rezultatai)
    print("pirmo teisingo fragmento vieta (— nėra top-50): " + " | ".join(vardai))
    for i, irasas in enumerate(frazes):
        vietos = []
        for v in vardai:
            vieta = rezultatai[v][i]["vieta"]
            vietos.append("—" if vieta is None else str(vieta))
        print(f"{irasas['id']:>3} {' | '.join(f'{x:>4}' for x in vietos)}  {irasas['fraze']}")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--irenginys", default="cpu", choices=["cpu", "cuda"])
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--detaliai", action="store_true")
    args = parser.parse_args()

    frazes = nuskaityti_frazes()
    teisingi = nuskaityti_teisingus()
    fragmentai = nuskaityti_jsonl(FRAGMENTAI_SAMPLE)
    vektoriai = nuskaityti_vektorius(VEKTORIAI_SAMPLE)
    t = time.perf_counter()
    modelis = search.ikelti_modeli(args.irenginys)
    ikelimas = time.perf_counter() - t
    t = time.perf_counter()
    ner_modelis()
    for _, metodas, be_triuksmo in VARIANTAI:
        search.ieskoti("Seimo posėdis", metodas, 5, fragmentai, vektoriai, modelis, be_triuksmo)
    apsilimas = time.perf_counter() - t
    print(f"\nModelio įkėlimas {ikelimas:.1f} s, spaCy NER ir apšilimas {apsilimas:.1f} s")

    rezultatai = ivertinti(frazes, teisingi, fragmentai, vektoriai, modelis, args.k)
    print(f"\n{len(frazes)} frazių, {len(fragmentai)} fragmentų (sample), įrenginys {args.irenginys}\n")
    spausdinti(rezultatai, args.k)
    if args.detaliai:
        spausdinti_frazes(frazes, rezultatai)

    for metodas, istraukti in RAKTO_BUDAI.items():
        spausdinti_rakta(metodas, *rakto_tikslumas(frazes, istraukti))
