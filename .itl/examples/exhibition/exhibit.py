"""Check the museum's snapshots and demonstrate reuse with a separate collection."""

import io
import json
import tomllib
from pathlib import Path

from itl_support import Projection, Study

BASE = Path(__file__).resolve().parent
MUSEUM = BASE / "projects/museum"
CATALOG = json.loads((BASE / "questions/catalog.json").read_text())
PRINT = json.loads((MUSEUM / "questions/print.json").read_text())


def project(data, cutoff):
    """Use only active originals. A copy supplies context, never an independent vote."""
    works = data["works"]
    if len(set(works)) != len(works) or not 0 <= cutoff <= len(data["events"]):
        raise ValueError("Invalid roster or cutoff")
    active = {}
    known = {}
    copies = {work: [] for work in works}
    for index, event in enumerate(data["events"][:cutoff], start=1):
        key, work = event["id"], event["work"]
        if key in known or event["seq"] != index or work not in copies:
            raise ValueError(f"Bad ID, sequence or work at event {index}")
        if "copy_of" in event:
            parent = event["copy_of"]
            if known[parent]["work"] != work or "supersedes" in event:
                raise ValueError(f"Invalid copy at event {index}")
            copies[work].append(f"{key} copies {parent}")
        else:
            if "supersedes" in event:
                previous = active.pop(event["supersedes"])
                if previous["work"] != work:
                    raise ValueError(f"Correction crosses works at event {index}")
            active[key] = event
        known[key] = event

    p = Projection()
    years = {work: [] for work in works}
    for key, e in active.items():
        ref = f'labels.json#/events/{e["seq"] - 1}'
        if e["year"] is None:
            p.evidence(key, ref, gap=e["gap"])
        else:
            p.evidence(key, ref, str(e["year"]), origin=e["source"])
        years[e["work"]].append(key)
    for index, work in enumerate(works):
        ref = f"labels.json#/works/{index}"
        if copies[work]:
            ref += " (" + ", ".join(copies[work]) + ")"
        p.case(work, ref, {"year": years[work]})
    return p.ledger


def years(answer):
    return {key: c["value"] for key, c in answer["cases"].items()
            if c["state"] == "determined"}


def book_collection():
    """The same print rule applied directly to two independent publication records."""
    p = Projection()
    p.evidence("press", "press-list#2", "1877", origin="publisher")
    p.evidence("review", "periodical#9", "1877", origin="reviewer")
    p.case("poems", "accessions#4", {"year": ["press", "review"]})
    question = dict(PRINT, examples=["poems"])
    return Study(p.ledger, question).answer()


def retractions(data, question):
    """Which accepted years were later lost? A replacement year is also a loss."""
    prior = {}
    for cutoff in range(len(data["events"]) + 1):
        answer = Study(project(data, cutoff), question).answer()
        current = years(answer)
        for work, year in prior.items():
            if current.get(work) != year:
                case = answer["cases"][work]
                yield dict(work=work, year=year, event=data["events"][cutoff - 1]["id"],
                           reason=case["reason"], evidence=case["visible"])
        prior = current


def check():
    data = json.loads((BASE / "labels.json").read_text())
    manifest = tomllib.loads((BASE / "project.toml").read_text())["projects"]["museum"]
    pins = {5: manifest["inputs"]["five"], 6: manifest["inputs"]["six"], 7: manifest}
    first = {}
    atlas = {"atlas": "1912"}
    final = dict(atlas, bell="1905")
    catalog_by_cutoff = [{}, atlas, atlas, final, atlas, atlas, atlas, final]
    print_by_cutoff = [{}, {}, {}, {}, {}, {}, atlas, final]
    for i in range(8):
        h = project(data, i)
        if i in pins:
            stream = io.BytesIO()
            h.write(stream)
            fixture = MUSEUM / "fixtures" / pins[i]["fixture"]
            assert stream.getvalue() == fixture.read_bytes()
            assert h.revision == pins[i]["sha256"]
        cat, printer = Study(h, CATALOG), Study(h, PRINT)
        ca, pr = cat.answer(), printer.answer()
        assert ca["roster"] == pr["roster"] == ["atlas", "bell", "coda", "drift"]
        assert years(ca) == catalog_by_cutoff[i] and years(pr) == print_by_cutoff[i]
        for work in years(pr):
            first.setdefault(work, i)
        print(f"Event {i}   catalog {years(ca)}   print {years(pr)}")
        if i == 5:
            for answer in (ca, pr):
                cases = answer["cases"]
                assert cases["atlas"]["visible"] == ["a1"]
                assert cases["bell"]["reason"] == "conflicting observations"
                assert cases["coda"]["gaps"] == {"c1": "year illegible"}
                assert cases["drift"]["state"] == "incomplete"
            assert not years(cat.answer(without=["a1"]))
        if i == 7:
            assert pr["cases"]["atlas"]["visible"] == ["a1", "a3"]
            assert pr["cases"]["bell"]["visible"] == ["b1", "b3"]
            hidden = [key for key, cite in pr["citations"].items()
                      if cite["origin"] == "museum-ledger"]
            assert set(hidden) == {"a1", "b3"}
            assert years(cat.answer(without=hidden)) == final
            assert not years(printer.answer(without=hidden))
            assert ca == cat.answer() and pr == printer.answer()
    assert first == {"atlas": 6, "bell": 7}
    print("First printable event", first)
    lost = list(retractions(data, CATALOG))
    assert lost == [dict(work="bell", year="1905", event="b2", reason="conflicting observations",
                         evidence=["b1", "b2"])]
    assert not list(retractions(data, PRINT))
    print("Retracted catalog years", lost)
    books = book_collection()
    assert years(books) == {"poems": "1877"}
    print("Independent book collection", years(books), books["citations"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    check()
