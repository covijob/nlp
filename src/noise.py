TRUMPAS = 15
VIDUTINIS = 60
DAUG_FRAZIU = 3

PROCEDURINES_FRAZES = (
    "užsiregistravo",
    "kviečiu registruotis",
    "balsavo",
    "balsuojame",
    "kviečiu balsuoti",
    "motyvai išsakyti",
    "motyvai už",
    "darbotvarkės klausimas",
    "posėdį skelbiu",
    "skelbiu pertrauką",
    "šoninį mikrofoną",
    "kviečiu į tribūną",
    "kviečiu pranešėj",
    "klausia",
    "pritarta",
    "nepritarta",
    "nutarimas priimtas",
    "įstatymas priimtas",
    "diskusijoje kalbėti",
    "prieštaraujančių nėra",
    "nėra norinčių",
    "norinčių nėra",
    "dėl motyvų",
)


def yra_triuksmas(tekstas):
    zodziu_kiekis = len(tekstas.split())
    if zodziu_kiekis < TRUMPAS:
        return True

    mazosiomis = tekstas.lower()
    rasta_fraziu = 0
    for fraze in PROCEDURINES_FRAZES:
        if fraze in mazosiomis:
            rasta_fraziu += 1

    if zodziu_kiekis < VIDUTINIS and rasta_fraziu >= 1:
        return True
    if rasta_fraziu >= DAUG_FRAZIU:
        return True

    return False


def pazymeti(fragmentai):
    for fragmentas in fragmentai:
        fragmentas["triuksmas"] = yra_triuksmas(fragmentas["tekstas"])
    return fragmentai
