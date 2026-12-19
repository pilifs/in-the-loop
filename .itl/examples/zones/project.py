"""Project a fixed tzdb picker index. No time conversion or system database lookup."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    "iso3166.tab": "837c80785080c8433fd9d4ea87e78f161ac7a40389301c5153d4f90198baeb2a",
    "zone1970.tab": "5f23781702bf51408ff1581daa109ab3b9257fb433b1554e579d92172892c0cf",
}


def rows(table):
    from itl_inference import pin, require

    raw = (HERE / "sources" / table).read_bytes()
    require(pin(raw) == PINS[table], "different table or line numbers in " + table)
    for number, line in enumerate(raw.decode().splitlines(), 1):
        if line and not line.startswith("#"):
            yield number, line.split("\t")


def project():
    from itl_inference import require
    from itl_support import Projection

    p = Projection()
    codes = {}
    for number, (code, name) in rows("iso3166.tab"):
        require(code not in codes, "duplicate country code")
        codes[code] = (number, name, [])
    for number, (members, _, zone, *_) in rows("zone1970.tab"):
        area, sep, place = zone.partition("/")
        require(area and sep and place, "missing area or location")
        # The ID must not give the area away when the record is withheld.
        key = p.evidence(f"row/{number}", f"zone1970.tab:{number} {zone}", area, origin=area)
        for member in members.split(","):
            codes[member][2].append(key)
    for code, (number, name, ids) in codes.items():
        p.case(code, f"iso3166.tab:{number} {name}", {"locations": ids})
    return p.ledger


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    h = project()
    with Path(sys.argv[2]).open("xb") as stream:
        h.write(stream)
    print(len(h), h.revision)
