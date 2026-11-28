from duomenys import EVAL, nuskaityti_jsonl
from search import METODAI, ieskoti
from enrich import istraukti_rakta

FRAZES = EVAL / "frazes.jsonl"
TEISINGI = EVAL / "teisingi.jsonl"


def nuskaityti_frazes(kelias=FRAZES):
    return nuskaityti_jsonl(kelias)


def nuskaityti_teisingus(kelias=TEISINGI):
    return {
        irasas["frazes_id"]: set(irasas["fragmentai"])
        for irasas in nuskaityti_jsonl(kelias)
    }


def precision_at_k(rezultatu_id, teisingi_id, k=5):
    if k <= 0:
        return 0.0

    teisingu = sum(
        1 for fragmento_id in rezultatu_id[:k]
        if fragmento_id in teisingi_id
    )

    return teisingu / k


def rakto_tikslumas(frazes):
    laukai = ["kalbetojas", "frakcija", "metai", "menuo"]
    teisingi = 0
    is_viso = 0

    for irasas in frazes:
        fraze = irasas["fraze"]
        tikras_raktas = irasas.get("raktas")

        if tikras_raktas is None:
            continue

        istrauktas_raktas = istraukti_rakta(fraze)

        for laukas in laukai:
            if laukas in tikras_raktas:
                is_viso += 1

                if istrauktas_raktas.get(laukas) == tikras_raktas[laukas]:
                    teisingi += 1

    if is_viso == 0:
        return 0.0

    return teisingi / is_viso


def ivertinti(fragmentai, vektoriai=None, modelis=None, k=5):
    frazes = nuskaityti_frazes()
    teisingi = nuskaityti_teisingus()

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
                fragmentas["id"] for fragmentas in rasti_fragmentai
            ]

            tikslumas = precision_at_k(
                rezultatu_id,
                teisingi.get(frazes_id, set()),
                k,
            )

            tikslumai.append(tikslumas)

        rezultatai[metodas] = (
            sum(tikslumai) / len(tikslumai)
            if tikslumai else 0.0
        )

    rezultatai["rakto_tikslumas"] = rakto_tikslumas(frazes)

    return rezultatai
