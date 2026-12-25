"""The only successful responses allowed by the pinned, synthetic pairs exchange."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT
from factory.operational import pairs_wire as wire


CONTRACT = ROOT / "factory/contracts/pairs_board_v2"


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
        manifest = (CONTRACT / "SHA256SUMS").read_bytes()
        self.assertEqual(sha256(manifest).hexdigest(), wire.CONTRACT)
        for line in manifest.decode("ascii").splitlines():
            digest, name = line.split("  ")
            self.assertEqual(sha256((CONTRACT / name).read_bytes()).hexdigest(), digest)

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
