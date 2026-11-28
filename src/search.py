import random
import numpy as np
from duomenys import BGE_M3

METODAI = ["bge", "raktas_bge"]


def ikelti_modeli(irenginys="cpu"):
    """Įkelia BGE-M3 iš models/bge-m3. irenginys: "cpu" arba "cuda"."""
    from FlagEmbedding import BGEM3FlagModel

    fp16 = irenginys == "cuda"
    try:
        return BGEM3FlagModel(str(BGE_M3), use_fp16=fp16, devices=irenginys)
    except TypeError:  
        return BGEM3FlagModel(str(BGE_M3), use_fp16=fp16, device=irenginys)


def skaiciuoti_vektorius(tekstai, modelis):
    # BGE-M3 kiekvieną tekstą paverčia vektoriumi; ilgesni nei 512 teksto vienetų tekstai apkarpomi
    vektoriai = modelis.encode(tekstai, batch_size=16, max_length=512)["dense_vecs"]
    return np.asarray(vektoriai, dtype="float32")


def filtruoti(fragmentai, raktas, be_triuksmo=True):
    """Grąžina fragmentų indeksus (ne pačius fragmentus), atitinkančius raktą.
    Rakto pvz. pagal enrinch.py metodų logiką: {"kalbetojas": ["D. Žebelienė"], "frakcija": ["NAF"], "metai": 2025, "menuo": 11}
    Naudojami tik tie rakto laukai, kurie yra: tuščias raktas nefiltruoja nieko (išskyrus triukšmą, jei be_triuksmo=True). 
    Indeksai reikalingi tam, kad iš visų vektorių galėtume paimti tik tuos, kurie liko po filtro.
    """
    # .get grąžina None, jei rakte lauko nėra: tada to lauko nefiltruojame
    kalbetojai = raktas.get("kalbetojas")  # sąrašas pilnų vardų, pvz. ["D. Žebelienė"]
    frakcijos = raktas.get("frakcija")  # sąrašas kodų/frakcijų, pvz. ["NAF"]
    metai = raktas.get("metai")  # skaičius, pvz. 2025
    menuo = raktas.get("menuo")  # skaičius 1-12

    indeksai = []
    for i, f in enumerate(fragmentai):
        # NOISE: triukšmo žymę (f["triuksmas"]) nustato noise.pazymeti(). Kol ji nepaleista
        # ir duomenys neišsaugoti, visur yra False ir šis filtras nieko neišmeta.
        if be_triuksmo and f.get("triuksmas"):
            continue
        # kalbėtojo vardas fragmente turi tiksliai sutapti su vienu iš rastų vardų
        if kalbetojai and f.get("kalbetojas") not in kalbetojai:
            continue
        # fragmentai be frakcijos (None) atkrenta, kai frazėje paminėta frakcija
        if frakcijos and f.get("frakcija") not in frakcijos:
            continue
        # data saugoma kaip tekstas "2025-11-20" (metai-mėnuo-diena); jei datos nėra, imame ""
        data = f.get("data") or ""
        # metai: data turi prasidėti "2025-" (:04d = 4 skaitmenys, pvz. 2025)
        if metai and not data.startswith(f"{metai:04d}-"):
            continue
        # mėnuo: datos simboliai su indeksais 5 ir 6 (skaičiuojant nuo 0) yra mėnuo
        if menuo and data[5:7] != f"{menuo:02d}":
            continue
        indeksai.append(i)
    return indeksai


def _normalizuoti(m):
    """Normalizuojame, kad skaliarinė sandauga būtų kosinuso panašumas."""
    m = np.asarray(m, dtype="float32")
    # kiekvieną vektorių padalijame iš jo ilgio, tada visų ilgis lygus 1
    # clip(min=1e-12) apsaugo nuo dalybos iš nulio, jei vektorius būtų nulinis
    return m / np.linalg.norm(m, axis=-1, keepdims=True).clip(min=1e-12)


def atrinkti_fragmentus(fraze, metodas, fragmentai, be_triuksmo=None):
    """Nusprendžia, tarp kurių fragmentų bus ieškoma.

    be_triuksmo: ar išmesti triukšmo fragmentus.
      None - numatytoji reikšmė pagal metodą: bge = False (be jokio filtro),
              raktas_bge = True.
      True/False - priverstinai įjungti ar išjungti. Taip vertinime galima gauti
              visus 4 variantus: bge ir raktas_bge, su triukšmo filtru ir be jo.
    """
    visi = list(range(len(fragmentai)))
    if be_triuksmo is None:
        be_triuksmo = metodas == "raktas_bge"

    if metodas == "bge":
        # paprasta paieška: rakto nėra, todėl filtruoti galima tik triukšmą
        raktas = {}
        if not be_triuksmo:
            return visi, raktas, False
    else:
        # metodas == "raktas_bge"
        from enrich import istraukti_rakta

        # iš frazės ištraukiame raktą (kalbėtojas, frakcija, metai, mėnuo); jis gali būti tuščias
        raktas = istraukti_rakta(fraze)

    # paliekame tik fragmentus, atitinkančius raktą (ir ne triukšmą, jei be_triuksmo)
    atrinkti = filtruoti(fragmentai, raktas, be_triuksmo)
    # jei po filtro nieko nebeliko, ieškome tarp visų
    if not atrinkti:
        return visi, raktas, False
    return atrinkti, raktas, len(atrinkti) < len(visi)


def _vektorine_paieska(fraze, k, fragmentai, vektoriai, modelis, indeksai):
    """Vektorinė paieška tik tarp fragmentų su nurodytais indeksais."""
    # frazę paverčiame vektoriumi tuo pačiu modeliu kaip ir fragmentus
    q = _normalizuoti(skaiciuoti_vektorius([fraze], modelis))[0]
    # gauname panašumo balą kiekvienam atrinktam fragmentui
    balai = _normalizuoti(vektoriai[indeksai]) @ q
    # rikiuojame nuo didžiausio balo ir paimame k geriausių
    top = np.argsort(-balai)[:k]
    # vietas paverčiame atgal į tikrus fragmentų indeksus ir grąžiname fragmentus kartu su balu
    return [{**fragmentai[indeksai[j]], "balas": float(balai[j])} for j in top]
    

def ieskoti(fraze, metodas, k, fragmentai, vektoriai=None, modelis=None, be_triuksmo=None):
    if metodas not in METODAI:
        raise ValueError(metodas)
    if vektoriai is None or modelis is None:
        raise ValueError("Reikia nurodyti vektorius ir modelį")
    # vektoriai.npy eilutės turi atitikti fragmentai.jsonl eilutes. Jei parse.py pakeičia
    # fragmentavimą, vektorius reikia perskaičiuoti (žr. README)
    if len(vektoriai) != len(fragmentai):
        raise ValueError(
            f"Vektorių ({len(vektoriai)}) ir fragmentų ({len(fragmentai)}) skaičius nesutampa"
        )
    # pasirenkame, tarp kurių fragmentų ieškosime (bge: tarp visų, raktas_bge: po filtro)
    indeksai, _, _ = atrinkti_fragmentus(fraze, metodas, fragmentai, be_triuksmo)
    # ta pati vektorinė paieška abiem metodams: skiriasi tik fragmentų aibė
    return _vektorine_paieska(fraze, k, fragmentai, vektoriai, modelis, indeksai)
