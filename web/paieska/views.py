from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from duomenys import EVAL, nuskaityti_jsonl

from . import grafikai, paslauga
from .models import METODAI, Fraze, Rinkinys, Tyrimas

FRAZES_FAILAS = EVAL / "frazes.jsonl"
NUMATYTAS_RINKINYS = "Testinės frazės"


def ikelti_numatytas_frazes():
    if not FRAZES_FAILAS.exists() or Rinkinys.objects.filter(pavadinimas=NUMATYTAS_RINKINYS).exists():
        return
    tekstai = [i.get("fraze") or i.get("tekstas") for i in nuskaityti_jsonl(FRAZES_FAILAS)]
    tekstai = [t for t in tekstai if t]
    if not tekstai:
        return
    rinkinys = Rinkinys.objects.create(pavadinimas=NUMATYTAS_RINKINYS)
    rinkinys.frazes.add(*[Fraze.objects.get_or_create(tekstas=t)[0] for t in tekstai])


def pasirinktas_rinkinys(reiksme):
    if reiksme and str(reiksme).isdigit():
        return Rinkinys.objects.filter(id=reiksme).first()
    return None


def i_frazes(rinkinys):
    if rinkinys:
        return redirect(f"{reverse('frazes')}?rinkinys={rinkinys.id}")
    return redirect("frazes")


def frazes(request):
    ikelti_numatytas_frazes()
    rinkinys = pasirinktas_rinkinys(request.GET.get("rinkinys"))
    klaida = None
    if request.method == "POST":
        veiksmas = request.POST.get("veiksmas")
        pazymetos = Fraze.objects.filter(id__in=request.POST.getlist("frazes"))
        tikslas = pasirinktas_rinkinys(request.POST.get("tikslas"))
        if veiksmas == "prideti":
            tekstas = request.POST.get("tekstas", "").strip()
            if tekstas:
                fraze = Fraze.objects.get_or_create(tekstas=tekstas)[0]
                if rinkinys:
                    rinkinys.frazes.add(fraze)
                return i_frazes(rinkinys)
            klaida = "Įrašyk frazę."
        elif veiksmas == "naujas_rinkinys":
            pavadinimas = request.POST.get("pavadinimas", "").strip()
            if pavadinimas:
                return i_frazes(Rinkinys.objects.get_or_create(pavadinimas=pavadinimas)[0])
            klaida = "Įrašyk rinkinio pavadinimą."
        elif veiksmas == "trinti_rinkini" and rinkinys:
            rinkinys.delete()
            return redirect("frazes")
        elif not pazymetos:
            klaida = "Pažymėk bent vieną frazę."
        elif veiksmas == "trinti":
            pazymetos.delete()
            return i_frazes(rinkinys)
        elif veiksmas == "i_rinkini" and tikslas:
            tikslas.frazes.add(*pazymetos)
            return i_frazes(rinkinys)
        elif veiksmas == "is_rinkinio" and rinkinys:
            rinkinys.frazes.remove(*pazymetos)
            return i_frazes(rinkinys)
    rodomos = rinkinys.frazes.all() if rinkinys else Fraze.objects.all()
    return render(
        request,
        "paieska/frazes.html",
        {
            "frazes": rodomos.prefetch_related("rinkiniai"),
            "rinkiniai": Rinkinys.objects.all(),
            "rinkinys": rinkinys,
            "visu_kiekis": Fraze.objects.count(),
            "klaida": klaida,
        },
    )


def tyrimas(request):
    irenginiai = [("cpu", "CPU")]
    if paslauga.gpu_yra():
        irenginiai.insert(0, ("cuda", "GPU"))
    rinkinys = pasirinktas_rinkinys(request.GET.get("rinkinys"))
    klaida = None
    if request.method == "POST" and request.POST.get("veiksmas") == "ikelti":
        if request.POST.get("irenginys") in dict(irenginiai):
            paslauga.pakrauti_fone(request.POST["irenginys"])
        return redirect(request.get_full_path())
    if request.method == "POST":
        pasirinktos = list(Fraze.objects.filter(id__in=request.POST.getlist("frazes")))
        metodas = request.POST.get("metodas")
        irenginys = request.POST.get("irenginys")
        be_triuksmo = request.POST.get("be_triuksmo") == "on"
        if not pasirinktos:
            klaida = "Pažymėk bent vieną frazę."
        elif metodas not in dict(METODAI) or irenginys not in dict(irenginiai):
            klaida = "Neteisingas metodas arba įrenginys."
        else:
            rezultatai, trukme = paslauga.vykdyti(
                [f.tekstas for f in pasirinktos], metodas, irenginys, be_triuksmo
            )
            naujas = Tyrimas.objects.create(
                metodas=metodas,
                irenginys=irenginys,
                be_triuksmo=be_triuksmo,
                rezultatai=rezultatai,
                trukme=trukme,
            )
            naujas.frazes.set(pasirinktos)
            return redirect("rezultatai", tyrimo_id=naujas.id)
    return render(
        request,
        "paieska/tyrimas.html",
        {
            "frazes": rinkinys.frazes.all() if rinkinys else Fraze.objects.all(),
            "rinkiniai": Rinkinys.objects.all(),
            "rinkinys": rinkinys,
            "metodai": METODAI,
            "irenginiai": irenginiai,
            "modeliai": [(r, p, paslauga.busena(r)) for r, p in irenginiai],
            "kraunama": paslauga.kraunama(),
            "klaida": klaida,
        },
    )


def rezultatai_sarasas(request):
    return render(request, "paieska/rezultatai_sarasas.html", {"tyrimai": Tyrimas.objects.all()})


def rezultatai(request, tyrimo_id):
    tyrimas = get_object_or_404(Tyrimas, id=tyrimo_id)
    frazes_rezultatai = [
        {**r, "grafikai": grafikai.grafikai(r), "rakto_dalys": paslauga.rakto_aprasymas(r.get("raktas"))}
        for r in tyrimas.rezultatai
    ]
    return render(request, "paieska/rezultatai.html", {"tyrimas": tyrimas, "frazes_rezultatai": frazes_rezultatai})
