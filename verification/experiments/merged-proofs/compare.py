#!/usr/bin/env python3
"""Compare registered questions on one merged checker. Read committed evidence only.

The plan pins the source, previous results, batch rows and the separate stored result.
Reports can contain private evidence. The terminal receives counts only.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shlex
import sys

import proof_evidence as evidence
from proof_evidence import ERRORS, PARTS, Git, Job, decode, observations, registry, require

# Priority is independent of the new counters. Losing a proof must not hide the original exposure.
PRIORITY = {"A4.8", "A4.9", "A4.10"}
CYCLES = PRIORITY | {"A5.6", "A5.7", "A5.14", "A5.15", "A5.16", "A5.17"}
SUMS = {"A4.6", "A4.7", "A5.8", "A5.9", "A5.11"}
SHORTCUTS = ("quotients", "cycles", "parts", "inputs_tried", "calls_tried", "calls_drawn", "calls_mended",
             "common_divisors", "odd_parts", "reciprocals", "reciprocals_proved", "read_backs", "read_backs_proved")
SUMMARIES = ("loops", "relations", "large_arrays")


def counters(source):
    """A zero is normally omitted from JSON. A missing counter in the build is a different matter."""
    require("pub struct Stats {" in source, "no Stats declaration")
    stats = source.split("pub struct Stats {", 1)[1].split("\n}", 1)[0]
    names = set(re.findall(r"\bpub (\w+):", stats))
    require(set((*SHORTCUTS, *SUMMARIES, "arithmetic_answers", "step_checks")) <= names, "review the merged statistics fields")


def exposed(key):
    # Two of these claims were refuted on the parent. Only their fixes were proofs.
    return key[0] == "01" and key[2] in CYCLES | SUMS and (key[2] not in ("A5.6", "A5.7") or key[3] == "fix")


def combined(native):
    if not any(native.get(k) for k in SHORTCUTS):
        return []
    flags = []
    if any(native.get(k) for k in (*SUMMARIES, "fills")):
        flags.append("arithmetic and loop or array summary")
    if native.get("arithmetic_answers"):
        flags.append("arithmetic shortcut and linear solver")
    return flags


def second_look(key, check, answer):
    native = answer.get("native", {})
    flags = combined(native)
    if key[0] == "01":
        if native.get("cycles"):
            flags.append("cycles")
        if key[2] in SUMS or re.search(r"\blong\b", check.get("entry", "") + " " + check.get("domain", "")):
            flags.append("possible long sum")
        if exposed(key):
            flags.append("prior review")
    return flags


def transition(key, check, old, new, *, earlier=None):
    """Keep the full matrix, even if the new run silently omitted a whole table."""
    row = {"key": key, "stored": old, "new": new}
    if earlier:
        row["previousFullPass"] = earlier
    for answer in (old, new):
        if answer and answer.get("stop"):
            row["stop"] = answer["stop"]
        if answer and (answer["state"] == "proof" or answer.get("rawVerdict") == "verified") and not answer.get("native"):
            row["error"] = "missing native statistics"
    if new and new["state"] == "proof" and any(a and a["state"] == "refuted" for a in (old, earlier)):
        row["stop"] = "proof contradicts a JVM refutation"
    if new and (new["state"] == "proof" or new.get("rawVerdict") == "verified"):
        row["secondLook"] = second_look(key, check, new)
    if old is None or new is None:
        row.update(change="missing", error="missing " + ("stored and new" if old is new else "stored" if old is None else "new"))
        return row
    before, after = old["state"], new["state"]
    row["change"] = f"{before} -> {after}"
    if old.get("deployment") != new.get("deployment"):
        row["error"] = "different class path"
    if old.get("sweep") != new.get("sweep"):
        row["error"] = "different JVM sweep"
    if any(a["state"] == "refuted" and not a.get("reproduced") for a in (old, new)):
        row["error"] = "unconfirmed JVM replay"
    if before == "proof" and after == "refuted":
        row["review"] = "stored proof contradicted, check sensitivity first"
    elif before != after and "stop" not in row:
        row["review"] = {"proof": "new proof", "open": f"lost {before}", "refuted": "new refutation"}[after]
    if new.get("issue") or old.get("issue"):
        row["issue"] = new.get("issue") or old["issue"]
    return row


def index(rows, expected, errors=None):
    """Do not silently pick one of two answers, even if the verdicts agree."""
    answers, seen = {}, set()
    for key, answer in rows:
        if key not in expected or key in seen:
            reason = "duplicate answer" if key in seen else "unexpected check or side"
            if errors is None:
                raise ValueError(reason)
            errors.append({"at": key, "reason": reason})
            answers.pop(key, None)
            continue
        seen.add(key)
        answers[key] = answer
    return answers


def priority(key):
    name = key[2]
    return (0 if name in PRIORITY else 1 if exposed(key) else 2, key)


def compare_table(expected, stored, new, earlier, steps=None):
    result = []
    for key in sorted(expected, key=priority):
        question = expected[key]["check"]
        row = transition(key, question, stored.get(key), new.get(key), earlier=earlier.get(key))
        row["registration"] = expected[key].get("file", "registration.json")
        if steps is not None:
            old_steps, new_steps = steps
            twin = transition(key, question, old_steps.get(key), new_steps.get(key))
            row["stepChecks"] = twin
            if any(a.get(key) and b.get(key) and a[key]["state"] != b[key]["state"]
                   for a, b in ((stored, old_steps), (new, new_steps))):
                row["issue"] = "with and without step checks disagree"
                if {new.get(key, {}).get("state"), new_steps.get(key, {}).get("state")} == {"proof", "refuted"}:
                    row["stop"] = "one pass proves what the other refutes"
            for flag in ("stop", "error", "issue", "review"):
                if flag in twin:
                    row.setdefault(flag, "step checks: " + twin[flag])
        result.append(row)
    return result


def compare_random(old, new):
    require(old and old.keys() == new.keys(), "random profile or seed missing")
    changes = []
    for key in sorted(old):
        a, b = old[key], new[key]
        require(all(a[k] == b[k] for k in ("questions", "methods", "leftOut")), "random scope differs")
        if a["answers"] != b["answers"]:
            changes.append({"sample": key, "stored": a["answers"], "new": b["answers"]})
    return changes


def report(rows, errors, random, aliases):
    rows.sort(key=lambda row: priority(row["key"]))
    proof = [row for row in rows if exposed(row["key"])]
    review = [row["key"] for row in rows if row.get("secondLook") or row.get("stepChecks", {}).get("secondLook")]
    problems = [r["key"] for r in rows if any(k in r for k in ("error", "stop", "issue", "review"))]
    counts = Counter(r["change"] for r in rows if not r.get("error"))
    steps = Counter(r["stepChecks"]["change"] for r in rows if "stepChecks" in r and not r["stepChecks"].get("error"))
    failed = len(errors) + sum("error" in r for r in rows)
    stop = any("stop" in r for r in rows) or any(e.get("stop") for e in errors)
    status = "stop" if stop else "incomplete" if failed else "review" if problems or review or random.get("changes") else "compared"
    return {"schema": "merged-proof-comparison/v1", "status": status, "counts": counts, "stepCounts": steps,
            "sides": len(rows), "errorCount": failed, "errors": errors, "prioritySides": [r["key"] for r in proof],
            "secondLook": review, "attention": problems, "aliases": aliases, "random": random, "rows": rows,
            "limits": "Plain sums and known equalities can leave no counter. Unflagged proofs still need review."}


def random_scope(read, rev):
    """The template gives the expected samples even when a whole job has no receipt."""
    source = decode(read(rev, evidence.AR + "/checked.manifest.json"))
    wanted = {}
    for row in source["rows"]:
        if not row["row"].startswith("random-"):
            continue
        args = shlex.split(row["override"]["steps"][0]["run"])
        low, high = map(int, args[args.index("--seeds") + 1].split("-"))
        suffix = " pairs" if "--pairs" in args else ""
        profiles = [args[i + 1] + suffix for i, arg in enumerate(args) if arg == "--profile"]
        wanted[row["row"]] = {(profile, seed) for profile in profiles for seed in range(low, high + 1)}
    require(sum(len({s for _, s in group}) for group in wanted.values()) == 231
            and sum(map(len, wanted.values())) == 304, "random template coverage differs")
    return wanted


def held_report(out, hold, absent, total):
    """An allow-list for both output paths. Never serialize a roster, partial totals or expected changes."""
    status = "stop" if out["status"] == "stop" else "incomplete" if absent != 1 or out["errorCount"] else "review"
    safe = {"schema": "merged-proof-review/v1", "onHold": [hold], "status": status}
    if absent != 1:
        safe["absentReceipts"] = absent
    if status == "incomplete":
        return safe
    if absent == 1 and not out["errorCount"]:
        safe["rowsCompared"] = total - 1
    exceptions = [{"row": err["at"], "stop": err["stop"]} for err in out["errors"] if err.get("stop")]
    mixes = []
    for row in out["rows"]:
        for field, entry in (("plain", row), ("steps", row.get("stepChecks"))):
            if not entry:
                continue
            expected = entry.get("previousFullPass") or entry.get("stored")
            new = entry.get("new")
            # Never reproduce a predictable checklist during a hold. Only new combinations need triage here.
            if new and new.get("native") and (new["state"] == "proof" or new.get("rawVerdict") == "verified"):
                flags = set(combined(new["native"])) - set(combined((expected or {}).get("native", {})))
                if flags:
                    mixes.append({"key": entry["key"], "pass": field, "rules": sorted(flags), "native": new["native"]})
            different = expected and new and expected["state"] != new["state"]
            if not (entry.get("stop") or entry.get("issue") or different):
                continue
            item = {"key": entry["key"], "pass": field}
            if expected and new:
                item.update(expected=expected["state"], observed=new["state"])
            if entry.get("stop"):
                item["stop"] = entry["stop"]
                if expected and expected.get("reproduced"):
                    item["witness"] = expected.get("witness")
                if new and new.get("native"):
                    item["native"] = new["native"]
            if entry.get("issue"):
                item["issue"] = entry["issue"]
            exceptions.append(item)
    safe["exceptions"] = exceptions
    if mixes:
        safe["combined"] = mixes
    if out["random"].get("changes"):
        safe["randomReview"] = True
    return safe


def compare(read, plan, results, parts, *, on_hold=None):
    """Read the expected universe first. Scope a partial comparison only by explicit whole batches."""
    require(plan["schema"] == "merged-proofs/v1" and set(plan["parts"]) == PARTS.keys(), "wrong plan")
    require(set(parts) <= PARTS.keys() and len(parts) == len(set(parts)) and parts, "invalid scope")
    if on_hold is not None:
        require(re.fullmatch(r"H[1-9][0-9]*", on_hold) and set(parts) == PARTS.keys(), "hold requires the full plan")
    rev = plan["source"]
    require(evidence.HEX.fullmatch(rev) and evidence.HEX.fullmatch(results), "use full Git IDs")
    label = plan["label"]
    require(re.fullmatch("merged(-[a-z0-9]+)*", label) and not label.endswith("-steps"), "invalid label")
    counters(read(rev, "lib/src/bmc/mod.rs").decode())
    tables, frozen, aliases = registry(read, rev)
    errors, rows, random = [], [], {"changes": []}
    checkers, ids = set(), set()
    absent = withheld_priority = 0
    missing = object()
    samples_by_row = random_scope(read, rev) if on_hold and "random" in parts else {}

    def attempt(what, action, fallback=None, *, current_receipt=False):
        try:
            return action()
        except evidence.MissingReceipt:
            if on_hold and current_receipt:
                return missing
            errors.append({"at": what, "reason": "no collected receipt"})
            return fallback
        except evidence.Alarm as exc:
            errors.append({"at": what, "stop": str(exc)})
            return fallback
        except ERRORS as exc:
            # Never send a Git payload, witness or unreleased registration row to stdout.
            errors.append({"at": what, "reason": str(exc) if type(exc) is ValueError else type(exc).__name__})
            return fallback

    def fetch(at, job, **kwargs):
        item = Job(read, at, job, **kwargs)
        if item.receipt["status"] != "passed":
            errors.append({"at": job, "reason": "job did not pass"})
        return item

    for part in parts:
        batch = plan["parts"][part]
        planned = batch["rows"]
        expected = {name for group, name in tables if group == part}
        if on_hold and part == "random":
            expected = set(samples_by_row)
        require(len(planned) == PARTS[part] and (not expected or expected == planned.keys()), "incomplete batch plan")
        batch_id = batch["batch"]
        document = attempt(batch_id, lambda: decode(read(results, f"verification/batches/{batch_id}.json")))
        if document is not None and set(document.get("rows", {})) != planned.keys():
            errors.append({"at": batch_id, "reason": "batch membership differs"})
        seeds = samples = 0
        expected_seeds, expected_samples = 231, 304
        for name, binding in planned.items():
            require(binding["job"] not in ids, "repeated job ID")
            ids.add(binding["job"])
            def latest():
                job = evidence.current_job(document, batch_id, name, binding)
                return fetch(results, job, source=rev, expected=binding, batch=batch_id, row=name)

            current = attempt(binding["job"], latest, current_receipt=True) if document is not None else None
            if current is missing:
                absent += 1
                if part == "random":
                    expected_seeds -= len({s for _, s in samples_by_row[name]})
                    expected_samples -= len(samples_by_row[name])
                elif part == "tables":
                    withheld_priority += sum(exposed(k) for k in tables[part, name])
                continue
            old = binding["old"]
            at = old.get("stored", plan["stored"])
            previous = attempt(old["job"], lambda: fetch(at, old["job"]))
            if part == "random":
                def arithmetic():
                    after, checker = evidence.random_set(current, label, name)
                    before, _ = evidence.random_set(previous, old["label"], name)
                    if on_hold:
                        require(before.keys() == samples_by_row[name], "random registration differs")
                    checkers.add(checker)
                    return len(set(seed for _, seed in before)), len(before), compare_random(before, after)
                n, m, changes = attempt(name, arithmetic, (0, 0, []))
                seeds += n
                samples += m
                random["changes"].extend(dict(change, table=name) for change in changes)
                continue
            if part == "programs":
                def programs():
                    after = evidence.program_tests(current)
                    before = evidence.program_tests(previous)
                    require(previous.receipt["job"]["spec"]["steps"] == current.receipt["job"]["spec"]["steps"],
                            "program test suite changed")
                    require(all(b >= a for a, b in zip(before, after)), "fewer program tests ran")
                    return {"stored": before, "new": after}
                random["programs"] = attempt(name, programs)
                continue

            wanted = tables[part, name]
            def measured(job, run):
                if job is None:
                    return {}
                records = observations(job, part, name, run, wanted, frozen, errors=errors)
                answers = attempt([run, name], lambda: index(records, wanted, errors), {})
                if job is current:
                    checkers.update(a["checker"] for a in answers.values())
                return answers

            before = measured(previous, old["label"])
            after = measured(current, label)
            earlier, twins = {}, None
            if part == "tables":
                twins = measured(previous, "checked-steps"), measured(current, label + "-steps")
            if part == "io" and name == plan["review"]["case"]:
                # A later non-quarantined partial pass supersedes only these sides.
                overlay = plan["review"]
                job = attempt(overlay["job"], lambda: fetch(plan["stored"], overlay["job"]))
                newer = measured(job, overlay["label"])
                reviewed = {tuple(k) for k in overlay["sides"]}
                earlier = {k: before.pop(k) for k in reviewed if k in before}
                if (len(reviewed) != 10 or newer.keys() != reviewed or earlier.keys() != reviewed
                        or any(a["state"] != "open" for a in newer.values())
                        or Counter(a["state"] for a in earlier.values()) != {"proof": 5, "refuted": 5}):
                    errors.append({"at": name, "reason": "incomplete historical review"})
                before.update({k: v for k, v in newer.items() if k in reviewed})
            rows.extend(compare_table(wanted, before, after, earlier, twins))
        if part == "random":
            random.update(seeds=seeds, samples=samples)
            if (seeds, samples) != (expected_seeds, expected_samples):
                errors.append({"at": part, "reason": "random set coverage differs"})
    if len(checkers) > 1:
        errors.append({"at": "merged", "reason": "different checker binaries"})
    if "tables" in parts and sum(exposed(r["key"]) for r in rows) + withheld_priority != 26:
        errors.append({"at": "tables", "reason": "prior review coverage differs"})
    out = report(rows, errors, random, aliases if "tables" in parts else [])
    if on_hold:
        return held_report(out, on_hold, absent, len(ids))
    out.update(source=rev, results=results, parts=parts, checker=sorted(checkers))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True, help="private plan generated with the manifests")
    parser.add_argument("--results", required=True, help="full Git commit containing the collected results")
    parser.add_argument("--parts", nargs="+", choices=tuple(PARTS), default=list(PARTS))
    parser.add_argument("--on-hold", metavar="HNUMBER", help="only after the operator confirms the sole absent receipt is held")
    parser.add_argument("--out", type=Path, required=True, help="new private JSON file outside the checkout")
    a = parser.parse_args()
    stopped = False
    try:
        require(not a.out.resolve().is_relative_to(evidence.ROOT), "report must be private")
        with Git() as git:
            out = compare(git.read, decode(a.plan.read_bytes()), a.results, a.parts, on_hold=a.on_hold)
        stopped = out["status"] == "stop"
        if stopped:
            print("STOP. Notify the user and the merge pair immediately. Keep evidence private.", file=sys.stderr)
        with os.fdopen(os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
            json.dump(out, stream, indent=2)
            stream.write("\n")
    except ERRORS:
        print("Comparison incomplete. Check plan, inputs and output path.", file=sys.stderr)
        return 3 if stopped else 2
    if a.on_hold:
        print(json.dumps({k: out[k] for k in ("status", "onHold", "absentReceipts") if k in out}))
    else:
        print(json.dumps({**{k: out[k] for k in ("status", "counts", "stepCounts", "sides", "errorCount")},
                          "reviewSides": len(out["secondLook"]), "attention": len(out["attention"])}))
    return {"stop": 3, "incomplete": 2, "review": 1, "compared": 0}[out["status"]]


if __name__ == "__main__":
    sys.exit(main())
