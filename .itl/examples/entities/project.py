"""Project the installed Python standard library's named character reference tables."""
from hashlib import sha256
from html.entities import html5, name2codepoint
import json
from pathlib import Path
import sys

PINS = {
    "legacy": "c74a34b9a7e0395dd82729b1af05adee4397c12d5cfece8db8765e206421bb7b",
    "current": "0b157584163fd30bc1c7b5fda98cd48933abd0db281d38bf7f8e5cb807bb8143",
}


def project(ledger):
    tables = {"legacy": name2codepoint,
              "current": {key: value for key, value in html5.items() if key.endswith(";")}}
    h = ledger()
    for table, rows in tables.items():
        raw = json.dumps(rows, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()
        if sha256(raw).hexdigest() != PINS[table]:
            raise ValueError("installed html.entities " + table + " table differs from pin")
        for key, value in sorted(rows.items()):
            name = key if table == "legacy" else key[:-1]
            value = chr(value) if table == "legacy" else value
            points = " ".join(f"U+{ord(char):04X}" for char in value)
            h.add(table + "/" + name, "entity", "python:html.entities." +
                  ("name2codepoint" if table == "legacy" else "html5") + "#" + key,
                  facts=dict(name=name, table=table, points=points, length=len(value)))
    return h


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from itl_inference import Ledger
    result = project(Ledger)
    with Path(sys.argv[2]).open("xb") as stream:
        result.write(stream)
    print(len(result), result.revision)
