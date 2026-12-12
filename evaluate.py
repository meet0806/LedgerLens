"""Evaluate routing on the fixture. Use --live to also inspect actual model responses."""
import argparse
import time
from matching import batch
from retrieval import retrieve
from workflow import workflow

EXPECTED = {"1001":["AP-04"],"1002":["AP-05"],"1005":["AP-03"],
            "1007":["AP-04","AP-05"],"1013":["AP-01"],"1014":["AP-02"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Call local Ollama on each flagged invoice")
    args = parser.parse_args()
    rows = batch()
    hits = count = live = flagged = 0
    for r in rows:
        expected = EXPECTED.get(r["id"], [])
        flags = r["flags"]
        if not flags and not expected:
            continue
        flagged += bool(flags)
        found = [p["id"] for f in flags for p in retrieve([f])]
        hits += sum(a == b for a,b in zip(found, expected))
        count += max(len(expected),len(flags))
        print(r["invoice"], found, "OK" if found == expected else f"expected {expected}",flush=True)
        if args.live and flags:
            start = time.perf_counter()
            d = workflow.invoke(r)
            live += d["source"] != "Policy fallback"
            print(f'{d["source"]} ({time.perf_counter()-start:.1f}s): {d["message"]}',flush=True)
    print(f"{flagged}/{len(rows)} invoices flagged. Correct first policy: {hits}/{count} findings.")
    if args.live:
        print(f"{live}/{flagged} drafts passed automatic checks. Review text manually.")


if __name__ == "__main__":
    main()
