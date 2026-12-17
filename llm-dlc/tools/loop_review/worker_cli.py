"""Inspect one ceiling, a job or the range of projected worker limits."""
import json
import sys

from . import digest, encode, files, reservations


def run(args, offline):
    sys.addaudithook(offline)
    data, sha = files.read(args.history)
    if digest(encode(data)) != sha:
        raise ValueError("expected a canonical history")
    comparison = reservations.Review(data, sha, args.allow or [], slots_only=True)
    if comparison.source_gaps:
        print(f"Partial import · {comparison.source_gaps:,} source gaps · comparing only retained jobs", file=sys.stderr)
    report = comparison.view(workers=args.limit)
    result = digest(encode(report))
    if args.expect and args.expect != result:
        raise ValueError("worker review differs from the supplied pin")
    if args.html or getattr(args, "package", None):
        from . import worker_page
        page, views = worker_page.chart(comparison, report)
        if args.html:
            files.put(args.html, page)
        if getattr(args, "package", None):
            from . import portable
            payload = encode(data)
            readme = ["Private worker comparison", "",
                      "Contains the full private admissions history. No signatures or independent authentication.",
                      "Use a trusted reader and independent report pins, or compare against a local Git import.",
                      "Open review.html offline, or reproduce each ceiling from this folder with Python 3.11+.", ""]
            raw = portable.archive({"reader.pyz": portable.reader(), "review.html": page,
                                    "jobs.loop": sha.encode() + b"\n" + payload + b"\n",
                                    "README.txt": "\n".join(readme + [v["command"] for v in views] + [""]).encode()})
            files.put(args.package, raw)
            print("Private package SHA-256", digest(raw), file=sys.stderr)
    s = report["summary"]
    if args.job:
        key = args.job
        rows = {r["id"]: r for r in report["rows"]}
        if key not in rows:
            raise ValueError("job outside this history")
        row = rows[key]
        keys = {key, *row["peers"]}
        tie = next((g for g in report["ties"] if key in g["members"]), None)
        if tie:
            keys.update(tie["members"])
        facts = {r["id"]: r for r in data["history"]["jobs"] if r["id"] in keys}
        evidence = {k: dict(facts[k], worker=data["inputs"].get(k, {}).get("worker")) for k in keys}
        print(json.dumps(dict(row=row, tie=tie, evidence=evidence, reportSha256=result,
                              **({"sourceGaps": comparison.source_gaps} if comparison.source_gaps else {})), indent=2, sort_keys=True))
    elif args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        print(f"{s['total']:,} jobs · {s['exact']} claim snapshots · {s['bounded']:,} clock bounds · "
              f"{s['violations']} violations")
        print(" · ".join(f"{s[k]} {k}" for k in ("preserved", "intended", "unexpected", "unknown")))
        print(f"Worker ceiling {args.limit} · {s['changed']} identified conflicts ({s['passes']} historical passes)")
        print(f"At least {s['minimum']} conflicts including tied starts · at least {s['minimumPasses']} historical passes")
        if s["extraUnexpected"]:
            print(f"Additional out-of-scope changes within ties · at least {s['extraUnexpected']}")
        for reason, count in sorted(s["gaps"].items()):
            print(f"{count} · {reason}")
        if s["first"]:
            print("First identified conflict ·", s["first"])
        if report["ties"]:
            first = report["ties"][0]
            print(f"First unresolved group · {first['at']} · at least {first['extra']} of {len(first['members'])} starts")
        print("Independent decisions at recorded occupancy. Later execution remains open.")
        print("Report SHA-256", result)
    return int(bool(s["violations"] or args.check and (comparison.source_gaps or s["unexpected"] or s["extraUnexpected"])))
