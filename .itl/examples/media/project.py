"""Compare exact registry declarations, without reading user files or resolving a MIME type."""
from hashlib import sha256
import json
import mimetypes
from pathlib import Path
import sys

SAMPLE = [".apk", ".jpg", ".mid", ".midi", ".rtf", ".txt"]
PINS = {
    "media-types": "fafe925e793113aff60a22955ace0e8ddc4c3b068117f71b97d1897a58983317",
    "types_map": "32e6130b80d1379b08fa390f21b380792e5f2020b7c9fe4fb8a40cf55dc989cd",
    "common_types": "10c71cf6c7ddaad18144d2e4d077b76b588c74c7158490df4086dfa128ffcd27",
}


def read_tables(path):
    if mimetypes.inited:
        raise ValueError("start with an uninitialized mimetypes module")
    raw = {"media-types": path.read_bytes()}
    for table in ("types_map", "common_types"):
        raw[table] = json.dumps(getattr(mimetypes, table), sort_keys=True, separators=(",", ":")).encode()
    for name, contents in raw.items():
        if sha256(contents).hexdigest() != PINS[name]:
            raise ValueError(f"{name} differs from the study pin")
    return raw["media-types"].decode().splitlines()


def project(lines, include_common, sample):
    from itl_support import Projection

    p = Projection()
    roster = SAMPLE if sample else sorted(mimetypes.types_map.keys() | mimetypes.common_types.keys())
    cases = {key: [] for key in roster}
    for n, line in enumerate(lines, 1):
        fields = line.partition("#")[0].split()
        for suffix in fields[1:]:
            key = "." + suffix
            if key in cases:
                cases[key].append(p.evidence(f"media/{n}/{key}", f"mime.types#L{n}", fields[0],
                                             origin="media-types"))
    for key, ids in cases.items():
        for table in (("types_map", "common_types") if include_common else ("types_map",)):
            value = getattr(mimetypes, table).get(key)
            if value:
                ids.append(p.evidence(table + "/" + key, "mimetypes." + table + "#" + key, value,
                                      origin="Python"))
        p.case(key, "mimetypes extension roster#" + key, {"labels": ids})
    return p.ledger


if __name__ == "__main__":
    modules, source, output = map(Path, sys.argv[1:])
    lines = read_tables(source)
    sys.path.insert(0, str(modules.resolve()))
    for name in ("standard", "extended"):
        for sample in (True, False):
            ledger = project(lines, name == "extended", sample)
            filename = ("sample-" if sample else "") + name + ".jsonl"
            with (output / filename).open("xb") as stream:
                ledger.write(stream)
            print(filename, len(ledger), ledger.revision)
