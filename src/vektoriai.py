import argparse
import time

import search
from duomenys import FRAGMENTAI, FRAGMENTAI_SAMPLE, VEKTORIAI, VEKTORIAI_SAMPLE, issaugoti_vektorius, nuskaityti_jsonl

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--irenginys", choices=["cpu", "cuda"], default="cpu")
    args = parser.parse_args()
    fragmentu_kelias, vektoriu_kelias = (FRAGMENTAI_SAMPLE, VEKTORIAI_SAMPLE) if args.sample else (FRAGMENTAI, VEKTORIAI)
    pradzia = time.perf_counter()
    fragmentai = nuskaityti_jsonl(fragmentu_kelias)
    modelis = search.ikelti_modeli(args.irenginys)
    vektoriai = search.skaiciuoti_vektorius([f["tekstas"] for f in fragmentai], modelis)
    issaugoti_vektorius(vektoriai, vektoriu_kelias)
    print(len(fragmentai), vektoriai.shape, round(time.perf_counter() - pradzia), "s")
