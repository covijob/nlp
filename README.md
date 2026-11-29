# Seimo stenogramų paieškos ir analizės sistema

Seimo stenogramos suskaidomos į fragmentus (kalbėtojas, frakcija, data), o paieška atliekama BGE-M3 vektoriais su raktų filtru arba be jo.

## 1. Nusikopijuoti repozitoriją

Repozitorija viešai prieinama, prisijungti prie jos nereikia:

```
git clone https://github.com/covijob/nlp.git
cd nlp
git checkout savo_branchas
```

Darbo su branchais taisyklės parašytos faile `notes/work_ethic.md` (yra `dev` branche).

## 2. Python aplinka

Reikia Python 3.10+ (rekomenduojama virtuali aplinka).

```
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS
pip install -r requirements.txt
python -m spacy download lt_core_news_md
```

`lt_core_news_md` yra lietuvių kalbos spaCy modelis, jo reikia `enrich.py` (lemos, raktas). Patikrinti: `python -c "import spacy; spacy.load('lt_core_news_md')"`.

### GPU (NVIDIA)

`pip install torch` Windows'e įdiegia tik CPU versiją. Jei kompiuteris turi NVIDIA vaizdo plokštę, CPU versiją reikia pakeisti CUDA versija:

```
nvidia-smi
pip install --force-reinstall --no-deps torch --index-url https://download.pytorch.org/whl/cu132
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

`nvidia-smi` viršuje rodo „CUDA Version“. Pagal ją pasirenkamas adresas (`cu132` = CUDA 13.2, `cu130`, `cu128` ir t. t., sąrašas: https://pytorch.org/get-started/locally/). Paskutinė komanda turi parodyti `True`. Su GPU vektoriai visiems fragmentams suskaičiuojami per ~1,5 min., su CPU per ~1 val.

## 3. BGE-M3 modelis (~2,2 GB)

Modelis į git nededamas, jį reikia atsisiųsti į `models/bge-m3`:

```
hf download BAAI/bge-m3 --local-dir models/bge-m3 --exclude "onnx/*" "imgs/*" "long.jpg"
```

(`hf` įdiegiamas kartu su `huggingface_hub`. Senesnėse versijose komanda vadinasi `huggingface-cli download`.)

## 4. Duomenys

Stenogramos (PDF) ir iš jų sugeneruoti failai (`fragmentai.jsonl`, `vektoriai.npy`) į git nededami.

Stenogramas atsisiųsk rankiniu būdu iš Seimo svetainės: https://www.lrs.lt/sip/portal.show?p_r=40552&p_k=1

Reikalingi tik du leidiniai: **Nr. 7** ir **Nr. 8**. Kitų nenaudojame. Atsisiųstus PDF padėk į `data/` aplanką.

### Sugeneruoti failai (`fragmentai.jsonl`, `vektoriai.npy`)

Jie sugeneruojami iš PDF paleidus kodą, todėl **kiekvienas gali juos pasidaryti pats**. Bet vektorių skaičiavimas užtrunka (ypač be GPU), todėl dalinamės taip:

1. Vieną kartą juos sugeneruoja vienas žmogus (kurio kompiuteryje greičiausia). Kadangi generavimas dar nepradėtas, vektorius galima suskaičiuoti ir debesyje (pvz. Google Colab su nemokamu GPU), o gautus failus parsisiųsti ir išdalinti kitiems.
2. Jis supakuoja `fragmentai.jsonl` ir `vektoriai.npy` į vieną `.zip` ir atsiunčia grupėje (Teams / Messenger).
3. Visi kiti išpakuoja į `data/`.

Svarbu: `vektoriai.npy` eilučių tvarka turi sutapti su `fragmentai.jsonl`. Jei kas nors pakeičia fragmentavimą (`parse.py`), vektorius reikia perskaičiuoti ir pranešti kitiems, kad atsisiųstų naujus.

### Duomenų paruošimas pačiam

Paleidžiama iš `src` aplanko, būtent tokia tvarka:

```
cd src
python parse.py
python praturtinti.py
python vektoriai.py --irenginys cuda
```

| Žingsnis | Ką daro | Rezultatas |
|---|---|---|
| `parse.py` | PDF skaido į fragmentus (kalbėtojas, frakcija, data, posėdis), ilgus kerpa po ~300 žodžių | `data/fragmentai.jsonl` |
| `praturtinti.py` | užpildo `tekstas_lema`, `esybes` (`enrich.py`) ir `triuksmas` (`noise.py`) | tas pats `data/fragmentai.jsonl` |
| `vektoriai.py` | BGE-M3 vektorius kiekvienam fragmentui (be GPU: `--irenginys cpu`) | `data/vektoriai.npy` |

Su `--sample` kiekvienas žingsnis dirba su mažu `fragmentai_sample.jsonl` (ir `vektoriai_sample.npy`). `praturtinti.py` fragmentų tvarkos nekeičia, todėl po jo vektorių perskaičiuoti nereikia. Po `parse.py` reikia.

## 5. Svetainė

```
cd web
python manage.py migrate
python manage.py runserver
```

Atsidaryk http://127.0.0.1:8000. Po kodo atnaujinimo vėl paleisk `migrate`.

- **Frazės**: frazių pridėjimas, trynimas ir rinkiniai.
- **Tyrimas**: pasirenkamas rinkinys ir frazės, metodas (`bge`, `raktas_bge` – raktas taisyklėmis, `spacy_bge` – raktas spaCy NER), CPU/GPU, triukšmo filtras. Mygtukas **Įkelti** iš anksto įkelia modelį (~40 s), tada kiekviena frazė ieškoma per ~0,2 s.
- **Rezultatai**: raktas, tarp kiek fragmentų ieškota, du grafikai ir 5 geriausi fragmentai.

Paieškai reikia pilnų `fragmentai.jsonl` ir `vektoriai.npy` (arba `vektoriai_sample.npy`), BGE-M3 modelio ir įdiegtų `torch` bei `FlagEmbedding`. Jei jų nėra, rodomi atsitiktiniai fragmentai.

## 6. Vertinimas

```
python src/vektoriai.py --sample --irenginys cuda
python src/evaluate.py --irenginys cuda --detaliai
```

`eval/frazes.jsonl` turi 30 frazių (13 be rakto, 17 su raktu), `eval/teisingi.jsonl` – teisingų fragmentų id iš `fragmentai_sample.jsonl`, todėl vertinama ant sample. Spausdinama P@5, hit@5 (ar bent vienas teisingas top-5), MRR ir laikas frazei trims metodams `bge`, `raktas_bge` ir `spacy_bge`, visi be triukšmo. Pabaigoje – rakto ištraukimo tikslumas taisyklėmis ir spaCy NER (visas raktas, precision ir recall pagal laukus). Be GPU naudok `--irenginys cpu`.

## Aplankai

```
data/      # duomenys (nėra gite)
models/    # modeliai (nėra gite)
src/       # kodas
web/       # Django svetainė
eval/      # testinės frazės ir teisingi atsakymai
```
