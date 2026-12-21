"""Host-side Pilot 0.1 issuance, read-only evidence and deterministic cache."""
from contextlib import closing
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sqlite3
from zipfile import ZipFile

import issue

# Return small, ordered slices. No generated SQL or shell commands.
QUERIES = [
    ("SELECT id,english_name,trait,mean_mm,n FROM measurements WHERE english_name=? ORDER BY id",
     ["Brown pelican"], "AVONET measurements in mm. Means from samples, not limits."),
    ("SELECT id,country_code,records FROM occurrences WHERE species=? ORDER BY records DESC,id LIMIT 4",
     ["Pelecanus occidentalis"], "GBIF observations, not abundance."),
    ("SELECT id,period,age,cycle_pct,walk_pct FROM school_travel WHERE age=? ORDER BY id DESC LIMIT 3",
     ["5 to 10"], "England school travel percentages, not preferences."),
    ("SELECT id,interval_start,redemptions FROM ferry WHERE redemptions>0 ORDER BY id LIMIT 3",
     [], "Toronto Island ferry quarter hours, not distinct readers."),
    ("SELECT month,SUM(loans) AS loans FROM seattle GROUP BY month ORDER BY month DESC LIMIT 4",
     [], "Seattle picture book checkouts, no stock or reader ages."),
]


def pin(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def slices(packet, database, cache):
    cache.mkdir(mode=0o700, exist_ok=True)
    result = []
    with closing(sqlite3.connect((packet / "data.sqlite").as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for sql, params, note in QUERIES:
            key = sha256(json.dumps([database, sql, params]).encode()).hexdigest()
            target = cache / key
            hit = target.exists()
            if hit:
                data = target.read_bytes()
                if sha256(data).hexdigest() != target.with_suffix(".sha256").read_text():
                    raise ValueError("damaged evidence cache")
            else:
                data = json.dumps([dict(row) for row in db.execute(sql, params)]).encode()
                target.write_bytes(data)
                target.with_suffix(".sha256").write_text(sha256(data).hexdigest())
            result.append(dict(sql=sql, params=params, note=note, rows=json.loads(data), database=database,
                               bytes=len(data), hit=hit, sha256=sha256(data).hexdigest()))
    return result


def prepare(kit: Path, directory: Path, run: dict):
    fields = dict(vehicle=run["vehicle"], cost_cap=f'{run["credits"]} credits',
                  rate_card="practice v1, one credit per CLI invocation including retries and selection",
                  deadline=f'{run["deadline"]} seconds',
                  tool_manifest="supplied offline extracts and house SVG renderer, no browsing or tools",
                  submission_contract="Pelican v1, host packages JSON scenes as PDF, sources, credits and manifest")
    shared = directory.parent / "pilot-0.1"
    packet = shared / "packet"
    if not shared.exists():
        issue.issue(kit, shared, fields)
        for name in issue.PACKET:
            (packet / name).chmod(0o400)
    if pin(kit) != issue.KIT:
        raise ValueError("expected the original Pilot 0.1 ZIP")
    with ZipFile(kit) as archive:
        card = issue.assignment(archive.read("organizer/round.md").decode(), fields)
        sums = archive.read("packet/SHA256SUMS")
    if (packet / "SHA256SUMS").read_bytes() != sums:
        raise ValueError("packet inventory mismatch")
    hashes = {}
    for line in sums.decode().splitlines():
        digest, name = line.split("  ")
        if pin(packet / name) != digest:
            raise ValueError(f"packet mismatch in {name}")
        hashes[name] = digest
    database = hashes["data.sqlite"]
    (directory / "assignment.md").write_bytes(card)
    evidence = slices(packet, database, shared / "cache") if run["research"] else []
    dump(directory / "evidence.json", evidence)
    run["inputs"] = dict(assignment=sha256(card).hexdigest(), kit=issue.KIT, database=database,
                         packet=sha256(sums).hexdigest(), sources=hashes["SOURCES.md"])
    return card.decode(), evidence
