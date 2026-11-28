import argparse

import enrich
import noise
from duomenys import FRAGMENTAI, FRAGMENTAI_SAMPLE, issaugoti_fragmentus, nuskaityti_jsonl


def praturtinti(kelias):
    fragmentai = nuskaityti_jsonl(kelias)
    enrich.praturtinti(fragmentai)
    noise.pazymeti(fragmentai)
    issaugoti_fragmentus(fragmentai, kelias)
    return fragmentai


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true")
    args = parser.parse_args()
    fragmentai = praturtinti(FRAGMENTAI_SAMPLE if args.sample else FRAGMENTAI)
    print(len(fragmentai), sum(f["triuksmas"] for f in fragmentai))
