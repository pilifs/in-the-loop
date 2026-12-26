"""The only successful responses allowed by the pinned, synthetic pairs exchange."""
from copy import deepcopy
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT
from factory.operational import pairs_wire as wire


CONTRACT = ROOT / "factory/contracts/pairs_board_v2"


# The SHA256SUMS digest at reviewed revision 0948b716276f9ee8b0726e6a333c5346e9c7d2b3.
# Independent of both the release pin and the provider. Never refresh it from the candidate.
APPROVED = "a27aba7275fe8183cd031159e1414c2f829cd587b0c9d2fc3df6ad3cd9477690"


def check_bundle(folder=CONTRACT):
    pin = folder.with_suffix(".sha256")
    manifest = folder / "SHA256SUMS"
    if any(path.is_symlink() for path in (folder, pin, manifest)) or not pin.is_file() or not manifest.is_file():
        raise ValueError("missing Pairs v2 release")
    raw = manifest.read_bytes()
    if (pin.read_bytes() != f"{APPROVED}  factory/contracts/pairs_board_v2/SHA256SUMS\n".encode()
            or wire.CONTRACT != APPROVED or sha256(raw).hexdigest() != APPROVED):
        raise ValueError("unapproved Pairs v2 release")
    entries = {name: digest for digest, name in
               (line.split("  ") for line in raw.decode("ascii").splitlines())}
    expected = {*entries, "examples", "SHA256SUMS"}
    for path in folder.rglob("*"):
        name = path.relative_to(folder).as_posix()
        # Import checks may leave Python's local bytecode beside the frozen source.
        if path.is_symlink():
            raise ValueError(name)
        if (name == "__pycache__" and path.is_dir()) or (
                re.fullmatch(r"__pycache__/check[.][\w.-]+[.]pyc", name) and path.is_file()):
            continue
        if name not in expected or not (path.is_dir() if name == "examples" else path.is_file()):
            raise ValueError(name)
        expected.remove(name)
        if name in entries and sha256(path.read_bytes()).hexdigest() != entries[name]:
            raise ValueError(name)
    if expected:
        raise ValueError(sorted(expected))


@cache
def reference():
    check_bundle()
    return runpy.run_path(str(CONTRACT / "check.py"))


def response(raw):
    """A v2 consumer checks HTTP independently of the producer and the JSON Schema."""
    head, _, body = raw.partition(b"\r\n\r\n")
    board = reference()["validate"](body)
    status = {"withheld": "403 Forbidden", "unavailable": "503 Service Unavailable"}.get(board["state"], "200 OK")
    if status.startswith("503") and b"Pairs-Progress: reading\r\n" in head:
        status += "\r\nPairs-Progress: reading"
    if head != (f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}"
                "\r\nCache-Control: no-store\r\nConnection: close").encode():
        raise ValueError("response disagrees with v2")
    return board


def example(name):
    return json.loads((CONTRACT / "examples" / (name + ".json")).read_bytes())


class PairsWire(unittest.TestCase):
    def test_v1_and_contradictory_v2_evidence_are_refused(self):
        old = CONTRACT.with_name("pairs_board_v1") / "examples/01-open.json"
        self.assertRaises(ValueError, wire.decode, old.read_bytes())
        for name, mutate in (
            ("11-no-change", lambda r: r.update(admitted=r["incoming"])),
            ("11-no-change", lambda r: r.update(incoming=None)),
            ("11-no-change", lambda r: r["actions"][0].update(reason="verify")),
            ("12-replaced-base", lambda r: r.update(baseReplaced=1)),
            ("12-replaced-base", lambda r: r.update(baseReplaced=False)),
            ("12-replaced-base", lambda r: r["actions"][0].update(reason="check-move")),
            ("12-replaced-base", lambda r: r["actions"][0].update(seat=r["seats"][1]["id"])),
            ("13-uncertain-base", lambda r: r["seats"][0].update(cleanup="due")),
            ("13-uncertain-base", lambda r: r.update(baseReplaced=False)),
            ("14-two-gaps", lambda r: r.update(gaps=["writer-base-unknown"])),
            ("15-closed-conflict", lambda r: r.update(baseReplaced=False)),
            ("16-no-change-offline", lambda r: r.update(integration="outside")),
        ):
            board = example(name)
            mutate(board["rounds"][0])
            with self.subTest(name=name):
                self.assertRaises(ValueError, wire.decode, json.dumps(board).encode())

    def test_pin_covers_schema_checker_readme_and_every_example(self):
        self.assertEqual((wire.SCHEMA, wire.POLICY, wire.MAX_BYTES), ("pairs.board/2", "pairs-desk/2", 262_144))
        check_bundle()

    def test_a_candidate_cannot_approve_its_own_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / CONTRACT.name
            shutil.copytree(CONTRACT, folder, ignore=shutil.ignore_patterns("__pycache__"))
            pin = folder.with_suffix(".sha256")
            shutil.copyfile(CONTRACT.with_suffix(".sha256"), pin)
            check_bundle(folder)
            extra = folder / "examples/new.json"
            extra.write_bytes(b"{}")
            self.assertRaises(ValueError, check_bundle, folder)
            extra.unlink()
            for name in ("board.schema.json", "check.py"):
                path = folder / name
                path.write_bytes(path.read_bytes() + b" ")
            manifest = folder / "SHA256SUMS"
            names = [line.split("  ")[1] for line in manifest.read_text().splitlines()]
            manifest.write_text("".join(f"{sha256((folder / name).read_bytes()).hexdigest()}  {name}\n" for name in names))
            proposed = sha256(manifest.read_bytes()).hexdigest()
            pin.write_text(pin.read_text().replace(APPROVED, proposed))
            with patch.object(wire, "CONTRACT", proposed):
                self.assertRaisesRegex(ValueError, "unapproved", check_bundle, folder)

    def test_reference_examples_and_incompatible_responses(self):
        checker = reference()
        checker["self_test"]()
        self.assertRaises(ValidationError, checker["validate"], json.dumps(dict(example("06-empty"), extra=1)).encode())
        for state, wrong in (("withheld", "503 Service Unavailable"), ("unavailable", "403 Forbidden")):
            body = json.dumps(example("07-" + state)).encode()
            head = (f"HTTP/1.1 {wrong}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}"
                    "\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n").encode()
            self.assertRaisesRegex(ValueError, "response disagrees", response, head + body)

    def test_examples_round_trip_and_refusals_never_become_boards(self):
        files = sorted((CONTRACT / "examples").glob("*.json"))
        self.assertGreaterEqual(len(files), 16)
        for path in files:
            payload = path.read_bytes()
            board = json.loads(payload)
            with self.subTest(path=path.name):
                if board["state"] in ("withheld", "unavailable"):
                    self.assertRaises(ValueError, wire.decode, payload)
                    self.assertRaises(ValueError, wire.encode, board)
                else:
                    self.assertEqual(wire.decode(payload), board)
                    self.assertEqual(wire.decode(wire.encode(board)), board)

    def test_strict_bytes_without_echoing_the_input(self):
        raw = wire.encode(example("06-empty"))
        full = raw.ljust(262_144)
        self.assertEqual(wire.decode(full), wire.decode(raw))
        for bad in (full + b" ", b"\xef\xbb\xbf" + raw, b"\xff", b"[" * 10_000,
                    raw.replace(b'"version":6', b'"version":6,"ver\\u0073ion":6'),
                    *(raw.replace(b'"version":6', b'"version":' + n)
                      for n in (b"6.0", b"6e0", b"true", b"NaN", b"Infinity", b"0", b"9007199254740992"))):
            with self.assertRaisesRegex(ValueError, "^invalid pairs board$"):
                wire.decode(bad)

    def test_closed_objects_typed_counts_and_safe_display_fields(self):
        for name, value in (("label", "x\n"), ("label", "x" * 33), ("phase", "é"),
                            ("phase", "x/y"), ("role", "other"), ("revision", "A" * 12),
                            ("inbox", True), ("inbox", 1_000_000), ("held", None),
                            ("private", "extra"), ("cleanup", "due")):
            board = example("01-open")
            board["rounds"][0]["seats"][0][name] = value
            with self.subTest(field=name):
                self.assertRaises(ValueError, wire.encode, board)
                self.assertRaises(ValueError, wire.decode, json.dumps(board).encode())
        board = example("01-open")
        hand = board["rounds"][0]["seats"][0]["held"]
        hand["stop"] = 999_999
        wire.encode(board)
        hand["stop"] += 1
        self.assertRaises(ValueError, wire.encode, board)

    def test_every_dependency_of_a_positive_conclusion_is_checked(self):
        for change in (
            lambda b, r: b.update(expiresAtMs=b["checkedAtMs"] + 60_001),
            lambda b, r: b.update(expiresAtMs=b["checkedAtMs"]),
            lambda b, r: b.update(writerPin=None),
            lambda b, r: b.update(state="partial"),
            lambda b, r: b["limits"].update(approval="granted"),
            lambda b, r: r.update(gaps=["binding"]),
            lambda b, r: r.update(closed=True),
            lambda b, r: r.update(integration="unknown"),
            lambda b, r: r.update(integration="conflict"),
            lambda b, r: r.update(admitted=r["incoming"]),
            lambda b, r: r["actions"][0].update(id=r["id"]),
            lambda b, r: r["actions"][0].update(reason="cleanup"),
            lambda b, r: r["actions"][0].update(seat=b["rounds"][0]["seats"][0]["id"]),
            lambda b, r: r["seats"][1].update(phase="other"),
            lambda b, r: r["seats"][1].update(progress="testing"),
            lambda b, r: r["seats"][1].update(revision=None),
        ):
            board = example("01-open")
            change(board, board["rounds"][1])
            self.assertRaises(ValueError, wire.encode, board)

    def test_seat_and_action_limits_apply_to_each_round(self):
        from factory.operational.test_pairs_board import show

        board = show()
        row, = board["rounds"]
        seats, actions = row["seats"], row["actions"]
        for i in range(len(seats), 12):
            seats.append(dict(seats[0], id=f"{i:032x}", label=f"helper-{i}", role="advisor",
                              progress="assigned", phase=None, revision=None))
        for i in range(len(actions), 48):
            actions.append(dict(actions[0], id=f"{100+i:032x}", reason="observe", seat=seats[i % 12]["id"]))
        self.assertEqual(wire.decode(wire.encode(board)), board)
        for field in ("seats", "actions"):
            with self.subTest(field=field):
                larger = deepcopy(board)
                larger["rounds"][0][field].append(dict(row[field][-1], id="f"*32))
                self.assertRaises(ValueError, wire.encode, larger)
                self.assertRaises(ValueError, wire.decode, json.dumps(larger).encode())

    def test_open_before_closed_and_no_truncation_on_overflow(self):
        board = example("01-open")
        closed = example("04-closed")["rounds"][0]
        for index, item in enumerate([closed, *closed["seats"]]):
            item["id"] = f"{index:032x}"
        board["rounds"].append(closed)
        wire.encode(board)
        board["rounds"].reverse()
        self.assertRaises(ValueError, wire.encode, board)
        for name, maximum in (("04-closed", 8), ("01-open", 64)):
            board = example(name)
            row = board["rounds"][0]
            board["rounds"] = []
            ids = iter(range(10_000))
            for _ in range(maximum + 1):
                copy = deepcopy(row)
                copy["actions"] = []
                for item in (copy, *copy["seats"]):
                    item["id"] = f"{next(ids):032x}"
                board["rounds"].append(copy)
            self.assertRaises(ValueError, wire.encode, board)
            board["rounds"].pop()
            wire.encode(board)
