"""Small, tracked accounts of defects found after handoff. No local history is needed to read them."""
from collections import Counter, defaultdict
import json
from pathlib import Path

from factory.briefs.regression_record import FOLDER, GROUPS, ID, valid

PIN = "esc-9248288247824aef8feceefd20471776"


def records(root):
    """Read each file once. A bad record makes the view incomplete, never an empty history."""
    found = []
    folder = root / FOLDER
    if folder.resolve() != root.resolve() / FOLDER or (folder.exists() and not folder.is_dir()):
        raise ValueError("expected a tracked directory at " + FOLDER)
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink() or not ID.fullmatch(path.stem):
            raise ValueError("expected esc- followed by 32 lowercase hex digits in " + FOLDER)
        try:
            record = json.loads(path.read_bytes())
        except (OSError, ValueError) as error:
            raise ValueError(f"cannot read {FOLDER}/{path.name}") from error
        if not valid(record, path.stem):
            raise ValueError(f"check the ID and fields in {FOLDER}/{path.name}")
        found.append(record)
    return found


def selectors(record):
    return [guard["selector"] for guard in record.get("guards", [])]


def paths(record):
    """Guard changes deserve the lesson too, including a change to a test's file or replay adapter."""
    result = {*record["paths"], f"{FOLDER}/{record['id']}.json"}
    for ref in selectors(record) + record.get("symbols", []):
        file = ref.partition("::")[0]
        result.add(file)
        if file.startswith("replays/") and file.endswith(".json"):
            result.add(str(Path(file).with_name("component.py")))
    return result


def lookup(root, query=None, *, files=None, search=None):
    rows = records(root)
    if files is not None:
        changed = set(files)
        affected = changed | {str(parent) for file in changed for parent in Path(file).parents}
        rows = [r for r in rows if affected & paths(r)]
        # Newly captured or amended records come before older lessons.
        rows.sort(key=lambda r: f"{FOLDER}/{r['id']}.json" not in changed)
    if query is not None:
        query = query.removeprefix("./").rstrip("/")
        if not query.strip():
            raise ValueError("give a path, ID, VF or exact selector")
        numbers = {}
        if query.startswith("VF-"):
            from factory.landing import finding_numbers
            numbers = finding_numbers.read_map(root)
        rows = [r for r in rows if query in (r["id"], *selectors(r), *r.get("symbols", []))
                or ("::" not in query and any(p == query or p.startswith(query + "/") or query.startswith(p + "/")
                                              for p in paths(r)))
                or numbers.get(query, query) == numbers.get(r.get("vf"), r.get("vf"))]
    if search is not None:
        if not search.strip():
            raise ValueError("give search text")
        rows = [r for r in rows if any(search.casefold() in text.casefold()
                for text in (*r["paths"], *r.get("symbols", []), r.get("component", ""),
                             r["symptom"], r.get("invariant", ""), r.get("lesson", "")))]
    return rows


def summary(rows, files=()):
    changed = set(files)
    lines = [f"Related records  {len(rows)} · guard health not checked"]
    for r in rows:
        updated = "changed record · " if f"{FOLDER}/{r['id']}.json" in changed else ""
        lines += [f"{updated}{r['id']}  {r.get('vf', '')}  {r.get('classification', 'unknown')} during {r['stage']}",
                  f"  {r.get('lesson') or r['symptom']}",
                  *[f"  {guard}" for guard in selectors(r) or ["No guard recorded"]],
                  f"  Next  {r['next']}"]
    return lines


def patterns(rows):
    """Count once per independent defect. Sightings are additional reports of the same fault."""
    groups = {key: defaultdict(list) for key in GROUPS}
    counts = Counter(r.get("classification", "unknown") for r in rows)
    sightings = 0
    for r in rows:
        if r.get("classification") == "escape":
            sightings += len(r.get("sightings", []))
            for key in GROUPS:
                groups[key][r.get(key, "unknown")].append(r)
    report = {}
    lines = [f"Independent escapes  {counts['escape']} · additional sightings  {sightings} · guard health not checked"]
    for key, buckets in groups.items():
        report[key] = {}
        for name, members in sorted(buckets.items(), key=lambda item: (-len(item[1]), item[0])):
            total = sum(len(r.get("sightings", [])) for r in members)
            ids = [r["id"] for r in members]
            report[key][name] = {"defects": len(ids), "sightings": total, "ids": ids}
            examples = ", ".join(ids[:2]) + (" …" if len(ids) > 2 else "")
            lines.append(f"{key}  {name}  · defects {len(ids)} · sightings {total} · {examples}")
    for r in rows:
        lines += [f"{r['id']}  {r.get('classification', 'unknown')}  {r['evidence']}",
                  f"  {r.get('owner', 'Unassigned')}  {r['next']}"]
    return lines, {"counts": dict(counts), "sightings": sightings, "patterns": report}


def check_pin(record):
    """Preserve the named VF-150 check. Other views report recorded facts only."""
    import replay

    try:
        setups, = replay.components(["setups"])
        if setups.broken:
            return "unverified", setups.broken
        case = json.loads((replay.ROOT / "replays/setups/made-up-vf-150.json").read_bytes())
        expected = record["differential"]
        if case["id"] != "made-up/vf-150" or replay.right(case) != expected["fixed"]:
            return "unverified", "the saved case or its expected answer changed"
        answer = replay.ask(setups, case["input"])
    except (SystemExit, OSError, KeyError, TypeError, ValueError, replay.Refused) as error:
        return "unverified", str(error)
    if answer == expected["fixed"]:
        return "matched", answer
    if answer == expected["failure"]:
        return "reproduced", answer
    return "unverified", answer


def outcomes(answer):
    if isinstance(answer, dict) and set(answer) == {"unshallowed", "held", "other"}:
        return ", ".join(f"{how} " + ("rejected at " + ", ".join(errors) if errors else "accepted")
                         for how, errors in answer.items())
    if isinstance(answer, dict) and "raises" in answer:
        return f"{answer['raises']} {answer.get('says', '')}"
    return str(answer)


def view(root, query=None, *, files=None, grouped=False, search=None):
    rows = lookup(root, query, files=files, search=search)
    data = {"records": rows, "guardHealth": "not checked"}
    if grouped:
        lines, groups = patterns(rows)
        return lines, {**data, **groups}
    lines = summary(rows, files or ())
    if query in ("VF-150", PIN) and files is None:
        pin = next((r for r in rows if r["id"] == PIN), None)
        if pin:
            status, answer = check_pin(pin)
            data.update(status=status, current=answer)
            lines = [f"VF-150  verification/findings.md#vf-150  {pin['id']}", pin["symptom"], pin["evidence"],
                     "Reader  jobs/setup.py::lock_problems with jobs/schema/input-lock.schema.json",
                     "Replay  python3 lib/tools/replay.py run setups", *selectors(pin),
                     f"{pin['head'][:12]}  {outcomes(pin['differential']['failure'])}",
                     f"{pin['fix'][:12]}  {outcomes(pin['differential']['fixed'])}",
                     f"Current replay  {status}  {outcomes(answer)}", pin["lesson"], f"Still to confirm  {pin['settledBy']}"]
            if len(rows) > 1:
                lines += summary([r for r in rows if r is not pin])
    return lines, data
