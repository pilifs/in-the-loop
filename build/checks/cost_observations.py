"""Immutable test timing evidence and the input to the inventory writer."""
from __future__ import annotations

import gzip
import json
import math
import os
import re
import sys
import tomllib
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
from factory.base import person
import immutable

FOLDER = Path("verification/test-costs")
BASELINE = FOLDER / "baseline.json.gz"
KINDS = ("run alone", "at most", "over 60 s", "unknown")


def observation(root, *, attempt, tree, profile, language, file, name, scope, seconds, outcome, producer):
    """A job attempt can name a test once in each profile. A retry names a different attempt."""
    if not all(isinstance(s, str) and s for s in (attempt, tree, profile, file, name, producer)):
        raise ValueError("a timing needs an attempt, tested tree, profile, test and producer")
    if not re.fullmatch(r"[0-9a-f]{40,64}", tree) or Path(file).is_absolute() or ".." in Path(file).parts:
        raise ValueError("a timing needs an immutable tree and repository-relative test")
    if language not in ("rust", "python") or scope not in KINDS or outcome not in ("passed", "failed", "skipped"):
        raise ValueError("unknown test language, measurement scope or outcome")
    if (scope == "unknown") != (seconds is None) or (seconds is not None and
            (type(seconds) not in (float, int) or not math.isfinite(seconds) or seconds < 0)):
        raise ValueError("invalid duration in seconds")
    identity = dict(attempt=attempt, tree=tree, profile=profile, language=language, file=file, name=name)
    key = immutable.digest(immutable.encoded(identity))
    record = dict(schema="test-cost-observation/v1", identity=identity, producer=producer, scope=scope,
                  value=seconds, unit="seconds", outcome=outcome)
    record["sha256"] = immutable.digest(immutable.encoded(record))
    path = root / FOLDER / "observations" / key[:2] / (key + ".json")
    immutable.publish(path, immutable.encoded(record))
    return path


def baseline(root):
    with gzip.open(root / BASELINE, "rt") as stream:
        return json.load(stream)


def decisions(root, frozen):
    out = {lang: list(rows) for lang, rows in frozen["exceptions"].items()}
    for path in sorted((root / FOLDER / "decisions").glob("*.json")):
        decision = json.loads(path.read_text())
        if decision["schema"] != "test-cost-decision/v1" or path.stem != immutable.digest(immutable.encoded(decision)):
            raise ValueError(f"invalid tier decision at {path}")
        out[decision["language"]].append(decision["row"])
    return out


def authorize(root, doc, listed):
    if not person.at_terminal() or os.environ.get("VERIFY_JOB_ID"):
        raise ValueError("adding a tier exception requires a person's estimate --list")
    for language in ("rust", "python"):
        for row in doc[language]:
            if row["file"] + "::" + row["name"] not in listed:
                continue
            accepted = {k: row[k] for k in ("file", "name", "retier", "ignored") if k in row}
            if row.get("retier") != "pending" and "proxy: none yet" not in (row.get("ignored") or ""):
                continue
            doc_ = dict(schema="test-cost-decision/v1", language=language, row=accepted,
                        sourceSha256=immutable.digest((root / row["file"]).read_bytes()), authority="estimate --list")
            data = immutable.encoded(doc_)
            immutable.publish(root / FOLDER / "decisions" / (immutable.digest(data) + ".json"), data)


def events(root, paths=None):
    if paths is None:
        paths = sorted((root / FOLDER / "observations").glob("*/*.json"))
    for path in paths:
        record = json.loads(path.read_bytes())
        checksum = record.pop("sha256")
        identity = record["identity"]
        if (checksum != immutable.digest(immutable.encoded(record)) or
                path.stem != immutable.digest(immutable.encoded(identity)) or
                record["schema"] != "test-cost-observation/v1" or record["unit"] != "seconds"):
            raise ValueError(f"invalid timing identity or units at {path}")
        yield record, "timing:" + path.stem


def apply(sample, record, source):
    """Return whether the estimator considered this timing for the test."""
    scope, val = record["scope"], record["value"]
    if record["outcome"] == "skipped" or scope == "unknown":
        return False
    if scope == "run alone":
        sample["single"].append((val, source))
    elif scope == "over 60 s":
        sample["over_60"].append(source)
    elif scope == "at most":
        candidate = (val, source)
        if not sample["bound"] or candidate < tuple(sample["bound"]):
            sample["bound"] = candidate
    else:
        raise ValueError(f"unknown measurement scope {scope}")
    return True


def project(root, frozen, tests, aggregate, *, timings=None):
    """Use the existing single/over-60/bound precedence and median for combined evidence."""
    from build.checks.run_evidence import recorded_places
    rows, at_any = {}, {}    # a measurement names a test by its place at that time
    for language, items in tests.items():
        for t in items:
            key = (language, t["file"], t["name"])
            places = recorded_places(t["file"])
            sample = next((found for at in places if (found := frozen["evidence"][language].get(f"{at}::{t['name']}"))), {})
            rows[key] = (sample, [])
            at_any.update({(language, at, t["name"]): rows[key] for at in places})
    for record, source in events(root):
        identity = record["identity"]
        hit = at_any.get(tuple(identity[k] for k in ("language", "file", "name")))
        if hit is not None:
            hit[1].append((record, source))
    result = {}
    for key, (history, new) in rows.items():
        sample = {"single": list(history.get("single", [])), "over_60": list(history.get("over_60", [])),
                  "bound": history.get("bound")}
        for record, source in new:
            if apply(sample, record, source) and timings is not None:
                timings.append((record, source))
        result[key] = aggregate(sample)
    return result


def collect_raw(root, raw, attempt, tree, source, ci):
    """Use actual nextest attempts, including failures before success, and measured unittest cases."""
    from build.checks.run_evidence import engine_prefix
    rust, packages = {}, {}
    for t in ci.rust_tests(root):
        binary = t["binary"]
        name = "jvmcontract"
        if engine_prefix(binary):
            crate = Path(binary).parents[1]
            if crate not in packages:
                packages[crate] = tomllib.loads((root / crate / "Cargo.toml").read_text())["package"]["name"]
            name = packages[crate]
            binary = Path(binary).relative_to(crate).as_posix()
        target = (name + "::" + Path(binary).stem if binary.startswith("tests/") else
                  name + "::bin/" + name if binary == "src/main.rs" else name)
        rust[(target, t["name"])] = t["file"]
    published = []
    for path in sorted((raw / "watch").glob("*.json")):
        row = json.loads(path.read_text())
        key = (row["binary"], row["name"])
        if key not in rust:
            raise ValueError(f"nextest measurement cannot be bound to a source test: {key}")
        published.append(observation(
            root, attempt=f"{attempt}.{row.get('attempt') or 1}", tree=tree,
            profile=row.get("build_profile") or row.get("profile") or "nextest", language="rust",
            file=rust[key], name=key[1], scope="run alone", seconds=row["wall_s"],
            outcome="passed" if row["exit"] == 0 else "failed", producer=source))
    python = raw / "python.jsonl"
    if python.is_file():
        for line in python.read_text().splitlines():
            row = json.loads(line)
            if not row.get("name"):
                if row.get("status") == "failed":
                    identity = {"attempt":attempt,"tree":tree,"file":row["file"],"errorDigest":
                                immutable.digest(str(row.get("error","")).encode())}
                    key = immutable.digest(immutable.encoded(identity))
                    report = {"schema":"test-file-error/v1",**identity,"outcome":"failed","producer":source,
                              "log":"python-"+row["file"].replace("/","-")+".log"}
                    immutable.publish(root/FOLDER/"file-errors"/key[:2]/(key+".json"), immutable.encoded(report))
                continue
            name = ".".join(row["name"].split(".")[-2:])
            published.append(observation(
                root, attempt=attempt, tree=tree, profile="unittest", language="python", file=row["file"],
                name=name, scope="run alone", seconds=row["wall_s"], outcome=row["status"], producer=source))
    if published and os.environ.get("ITL_EVENT_CLI"):
        try:
            from build.checks import cost_events
            cost_events.timings(cost_events.destination(root), events(root, dict.fromkeys(published)))
        except Exception as exc:
            print(f"ITL timing gap ({type(exc).__name__}). The immutable observations remain available.", file=sys.stderr)
    return len(published)
