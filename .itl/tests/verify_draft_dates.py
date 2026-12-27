"""Exercise the local exhibition reader with exact sets of possible draft dates."""
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parents[1] / "examples/exhibition"
sys.path.insert(0, str(BASE))
import draft_dates as dates


def run(*args, error=None):
    result = subprocess.run([sys.executable, "-I", "-S", "-B", str(BASE / "draft_dates.py"), *args],
                            text=True, capture_output=True)
    if error:
        assert result.returncode == 2 and error in result.stderr and not result.stdout, result
    else:
        assert result.returncode == 0 and not result.stderr, result
    return result.stdout


def decisions(data, drafts):
    tracks = dates.history(data, drafts)
    return {d["id"]: dates.decision(d, tracks[d["work"], d["rule"]]) for d in drafts}


def check_folder(data, drafts):
    result = decisions(data, drafts)
    assert {k: v[:3] for k, v in result.items()} == {
        "Early": ("Yes", "No", "Yes"), "Late": ("Yes", "Yes", "Yes"),
        "E": ("Yes", "Unknown", "Yes"), "F": ("Unknown", "Unknown", "Yes"),
        "Conflict": ("No", "No", "Yes"), "Border": ("Unknown", "No", "Yes"),
        "Inventory": ("Yes", "Yes", "Yes"), "Press": ("Unknown", "Unknown", "Yes"),
        "Smudge": ("No", "No", "No"), "Missing": ("No", "No", "No"),
    }
    assert result["E"][3] == {3: [4, 5, 6], 7: []}
    assert result["F"][3] == {3: [4, 5, 6], 4: [4, 5, 6], 5: [5, 6], 6: [6], 7: []}
    assert result["Press"][3] == {5: [5], 6: []}
    assert result["Inventory"][3] == {5: [], 6: []}
    text = run()
    for fragment in (dates.EDITION, "Events 1–4 reconstructed", "Saved snapshots at 5–7",
                     "3 · 1905 · b1 (maker-index) 1905", "4–6 · conflicting observations",
                     "b2 (museum-ledger) 1906", "7 · 1905 · b1 (maker-index) 1905 · b3 (museum-ledger) 1905 replaces b2",
                     "a2 copies a1 and adds no origin", "a1 (museum-ledger) 1912 · a3 (maker-index) 1912",
                     "c1 (archive-register) year illegible", "drift · catalog\n  1–7 · no observations"):
        assert fragment in text, fragment

    changed = {d["id"]: deepcopy(d) for d in drafts}
    e, f = changed["E"], changed["F"]
    e["cutoffs"], f["cutoffs"] = f["cutoffs"], e["cutoffs"]
    assert decisions(data, list(changed.values())) == dict(result, E=result["F"], F=result["E"])
    changed_text = "\n".join(dates.report(data, list(changed.values()), dates.EDITION, "changed"))
    for output, sparse, full in ((text, "E", "F"), (changed_text, "F", "E")):
        blocks = {block.split(" · ")[0]: block for block in output.split("\n\n")}
        assert "Recover the date for continuity only" in blocks[sparse]
        assert "Recover the date for both" in blocks[full]
        assert "original claim only" in blocks["Border"]
        assert "Correction" in blocks["Conflict"] and "Recover" not in blocks["Conflict"]


def check_subsets(data):
    # An independent list of qualifying cutoffs for this one year and rule.
    all_dates = range(1, 8)
    good = {3, 7}
    sets = [s for size in all_dates for s in combinations(all_dates, size)]
    drafts = [dict(id=str(i), work="bell", rule="catalog", year=1905, cutoffs=list(reversed(s)))
              for i, s in enumerate(sets)]
    result = decisions(data, drafts)
    assert len(result) == 127
    for i, subset in enumerate(sets):
        written = "Yes" if good.issuperset(subset) else "No" if good.isdisjoint(subset) else "Unknown"
        continuous = "Yes" if subset == (7,) else "Unknown" if 7 in subset else "No"
        lost = {start: sorted(set(range(start, 8)) - good) for start in subset}
        assert result[str(i)] == (written, continuous, "Yes", lost)
        assert ("Recover" in dates.advice(written, continuous)) == ("Unknown" in (written, continuous))


def check_ledger(folder):
    ledger, drafts = folder / "reed.json", folder / "drafts.json"
    events = [dict(seq=1, id="r1", work="reed", source="index", year=1898),
              dict(seq=2, id="r2", work="reed", source="register", year=1899)]
    data = dict(works=["reed"], events=events)
    draft = dict(id="R", work="reed", year=1898, rule="catalog", cutoffs=[1, 2])
    ledger.write_text(json.dumps(data))
    drafts.write_text(json.dumps([draft]))
    report = run(drafts, "--ledger", ledger)
    assert "Invented ledger" in report and "Saved snapshots" not in report
    assert "When written Unknown · Continuous No · Now No" in report
    assert "2 · conflicting observations · r1 (index) 1898 · r2 (register) 1899" in report
    assert decisions(data, [draft])["R"][3] == {1: [2], 2: [2]}

    events[1].update(source="index", year=1898)
    events.append(dict(seq=3, id="r3", work="reed", source="notes", year=None, gap="faded"))
    assert decisions(data, [draft])["R"][:3] == ("Yes", "Yes", "Yes")
    assert decisions(data, [dict(draft, rule="print")])["R"][:3] == ("No", "No", "No")
    assert decisions(data, [dict(draft, year=1899)])["R"][:3] == ("No", "No", "No")

    invalid_drafts = [dict(work="fern"), dict(rule="sale"), dict(year=True)]
    invalid_drafts.extend(dict(cutoffs=c) for c in ([], [0], [4], [1, 1], [True], [1.0], "1-2"))
    for change in invalid_drafts:
        try:
            dates.history(data, [draft, dict(draft, id="X", **change)])
        except ValueError as exc:
            assert "X" in str(exc), exc
        else:
            raise AssertionError(change)
    for bad in (dict(seq=1), dict(id="r1"), dict(supersedes="absent"), dict(source=""),
                dict(year=None), dict(copy_of="r1", supersedes="r1")):
        invalid = dict(data, events=[events[0], dict(events[1], **bad)])
        try:
            dates.history(invalid, [draft])
        except ValueError as exc:
            assert "event 2" in str(exc), exc
        else:
            raise AssertionError(bad)
    # An invalid last event also invalidates drafts that could only predate it.
    events[1]["supersedes"] = "r1"
    events[2]["supersedes"] = "r1"
    ledger.write_text(json.dumps(data))
    run(drafts, "--ledger", ledger, error="inactive reference 'r1' at event 3")
    drafts.write_text(json.dumps([draft, draft]))
    run(drafts, "--ledger", ledger, error="duplicate draft ID")
    drafts.write_text('[{"id":"one","id":"two"}]')
    run(drafts, "--ledger", ledger, error="duplicate JSON field")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    data, edition = dates.read(BASE / "labels.json")
    assert edition == dates.EDITION
    check_folder(data, dates.read(BASE / "dates.json")[0])
    check_subsets(data)
    with TemporaryDirectory() as tmp:
        check_ledger(Path(tmp))
    print("Checked ten drafts, exchanged E and F, all 127 Bell sets, a shorter ledger and invalid inputs.")
