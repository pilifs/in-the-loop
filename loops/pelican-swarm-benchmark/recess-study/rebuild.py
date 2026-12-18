"""Rebuild the public export, check its small reader and answer two pinned questions offline."""
from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter

import check
import review
from itl_inference import encode


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,help="new output folder")
    args = parser.parse_args()
    t = perf_counter()
    h,data = review.load()
    print("Inventory",h.revision,len(h),"observations · seconds",round(perf_counter()-t,3),flush=True)
    review.counts(h,data)
    discussion = review.discussion(h)
    for r in discussion["reviews"]:
        print(r["reviewer"],r["sha256"])
    review.export(args.folder,h,data,discussion)
    check.compact(h,data)
    check.incremental(h,data)
    with (args.folder/"questions.jsonl").open("xb") as stream:
        for name in ("question","replay"):
            raw = (review.HERE/(name+".json")).read_bytes()
            stream.write(encode(review.questions.answer(h,data,raw))+b"\n")
    print("Checked in",round(perf_counter()-t,3),"seconds")


if __name__=="__main__":
    main()
