#!/usr/bin/env python3
"""A long list of an archive's entries as a record of its own, and a receipt that names it (VF-103).

XTable #906's resolution kept a bundled jar of 582,962 entries a side, and its receipt listed each: 196 MB, which
no commit took. Here on made-up receipts and lists: a long list is kept by its digest and named by the receipt, a
reader gets the same entries either way, a list that is not on the machine says so and is never an empty one, a
receipt of the earlier form is brought to this one without losing what it says, and the form it is brought to is
the same wherever that is done.

    python3 jobs/test_entry_lists.py
"""
import contextlib
import gzip
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent / "lib/tools"))
import archives  # noqa: E402
import readiness  # noqa: E402
import setup  # noqa: E402
from cost_tier import cost  # noqa: E402


INLINE = getattr(archives, "INLINE_ENTRIES", 2000)     # read so, the tests fail one by one on code that has no such bound


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def entries(count: int, salt: str = "") -> dict:
    """A made-up list of entries: names as a bundle has them, each with the digest of made-up bytes."""
    return {f"org/example/shaded/p{n % 97}/C{n}.class": sha(f"{salt}{n}".encode()) for n in range(count)}


def row(name: str, listed: dict) -> dict:
    return {"name": name, "sha256": sha(name.encode()), "entries": archives.entries_of(listed), "members": listed}


def receipt(key: str = "k" * 64, many: int = INLINE + 500, salt: str = "") -> dict:
    """A ready receipt as a resolution wrote it before 2026-12-04: two sides, each with a module's jar of a few
    entries and a bundle of many, every entry listed."""
    outputs = []
    for side in ("fix", "parent"):
        outputs.append({"path": f"tests-{side}.json", "sha256": sha(side.encode())})
        outputs.append({"path": f"artifacts-{side}.json", "sha256": sha(f"inventory {side}".encode()),
                        "runtime": {"util": {"own": ["util.jar"], "entries": []}},
                        "archives": [row("util-bundled.jar", entries(many, salt + side)), row("util.jar", entries(12, salt + side))]})
    return {"schema": readiness.RECEIPT, "key": key, "operation": {"schema": readiness.OPERATION}, "level": "builds", "state": "ready",
            "stage": None, "outcome": "ready", "why": None, "bundle": {"digest": "0" * 64, "files": []},
            "offline": {"round": 1, "outputs": outputs}, "rounds": [{"result": "passed"}], "at": "2026-12-03T18:30:00+00:00"}


def as_file(document: dict) -> bytes:
    return (json.dumps(document, indent=2) + "\n").encode()


def what_a_reader_reads(document: dict, folders) -> list:
    """Everything a reader of a receipt's inventories can read, in one comparable value: each archive's digest, its
    entries digest as said, and every entry with its digest, read whichever way the receipt holds the list."""
    read = []
    for output in document["offline"]["outputs"]:
        for archive in output.get("archives") or []:
            read.append([output["path"], archive["name"], archive["sha256"], archive["entries"], sorted(archives.listed(archive, folders).items())])
    return read


class TheList(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="entry-lists-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))

    def test_a_list_is_kept_by_the_entries_digest_and_read_back_the_same(self):
        listed = entries(300)
        kept = archives.keep_list(self.tmp / "entries", listed)
        self.assertEqual(kept["sha256"], archives.entries_of(listed)["sha256"])      # the address is the digest a row already carries
        self.assertEqual(kept["count"], 300)
        path = self.tmp / "entries" / f"{kept['sha256']}.json.gz"
        self.assertEqual(sha(gzip.decompress(path.read_bytes())), kept["sha256"])
        self.assertEqual(archives.read_list([self.tmp / "nowhere", self.tmp / "entries"], kept["sha256"], 300), listed)
        before = path.stat().st_mtime_ns
        self.assertEqual(archives.keep_list(self.tmp / "entries", listed), kept)        # kept once
        self.assertEqual(path.stat().st_mtime_ns, before)

    def test_a_list_that_is_not_here_is_unavailable_and_never_empty(self):
        short, moved = archives.by_reference(row("bundle.jar", entries(INLINE + 1)), None)
        self.assertIsNotNone(moved)
        self.assertNotIn("members", short)
        with self.assertRaises(archives.Unavailable) as caught:
            archives.listed(short, [self.tmp / "entries"])
        self.assertIn("bundle.jar", str(caught.exception))
        self.assertIn("readiness.py entries", str(caught.exception))                   # and says how it is taken back
        self.assertIsNone(archives.listed({"name": "x.jar", "sha256": "0" * 64}, []))  # a record that never listed its entries has none

    def test_a_record_that_is_not_the_list_its_name_says_is_refused(self):
        listed = entries(50)
        kept = archives.keep_list(self.tmp / "entries", listed)
        path = self.tmp / "entries" / f"{kept['sha256']}.json.gz"
        path.write_bytes(gzip.compress(archives.list_bytes({**listed, "added/One.class": "0" * 64})))
        with self.assertRaises(ValueError) as caught:
            archives.read_list([self.tmp / "entries"], kept["sha256"])
        self.assertIn("another digest", str(caught.exception))
        self.assertEqual(archives.keep_list(self.tmp / "entries", listed), kept)        # keeping it again puts the right one there
        self.assertEqual(archives.read_list([self.tmp / "entries"], kept["sha256"]), listed)

    def test_a_short_list_stays_in_its_record(self):
        small = row("util.jar", entries(INLINE))
        same, moved = archives.by_reference(small, self.tmp / "entries")
        self.assertIs(same, small)
        self.assertIsNone(moved)
        self.assertFalse((self.tmp / "entries").exists())

    def test_two_builds_that_differ_are_told_apart_by_name_from_their_lists(self):
        first, second = entries(INLINE + 10), entries(INLINE + 10)
        second["org/example/shaded/p3/C3.class"] = "f" * 64
        a, _ = archives.by_reference(row("bundle.jar", first), self.tmp / "entries")
        b = {**row("bundle.jar", second), "sha256": "1" * 64}
        bound = archives.bind({"bundle.jar": a}, {"bundle.jar": b}, records=[self.tmp / "entries"])
        self.assertFalse(bound["bound"])
        self.assertEqual(bound["unbound"][0]["differences"]["changed"], ["org/example/shaded/p3/C3.class"])
        # Without the list the two are still not bound, and the reason says what is missing: not that nothing differs.
        nowhere = archives.bind({"bundle.jar": a}, {"bundle.jar": b}, records=[self.tmp / "nowhere"])
        self.assertFalse(nowhere["bound"])
        self.assertIn("is not on this machine", nowhere["unbound"][0]["why"])
        self.assertNotIn("differences", nowhere["unbound"][0])


class TheReceipt(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="entry-lists-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.store = readiness.Store(self.tmp / "store")

    def test_a_resolution_s_receipt_names_a_long_list_and_stays_small(self):
        """VF-103's test on a jar of many entries: what the store writes for a bundle of 60,000 entries is a file a
        commit takes, and a reader of it reads every entry the resolution recorded."""
        whole = receipt(many=60_000)
        self.assertGreater(len(as_file(whole)), 8 << 20)                                # as written before: 14 MB
        written = self.store.write_receipt(whole)
        path = self.store.receipt_path(whole["key"])
        self.assertLess(path.stat().st_size, 64 << 10)
        on_file = json.loads(path.read_text())
        self.assertEqual(on_file, written)
        bundle = on_file["offline"]["outputs"][1]["archives"][0]
        self.assertNotIn("members", bundle)
        self.assertEqual(bundle["membersRecord"]["sha256"], bundle["entries"]["sha256"])
        self.assertEqual(bundle["membersRecord"]["count"], 60_000)
        self.assertIn("members", on_file["offline"]["outputs"][1]["archives"][1])       # the module's own jar is listed as before
        self.assertEqual(on_file["offline"]["outputs"][1]["runtime"], whole["offline"]["outputs"][1]["runtime"])
        self.assertEqual(what_a_reader_reads(on_file, [self.store.entries]), what_a_reader_reads(whole, []))
        self.assertEqual(self.store.receipt(whole["key"]), on_file)                     # and it is the key's receipt as before

    def test_slimming_is_the_same_wherever_it_is_done_and_done_once(self):
        raw = as_file(receipt())
        first, moved = readiness.slim_bytes(raw, None)
        second, _ = readiness.slim_bytes(raw, self.tmp / "elsewhere")
        self.assertEqual(first, second)
        self.assertEqual(len(moved), 2)
        self.assertEqual(json.loads(first)["slimmedFrom"], {"sha256": sha(raw), "bytes": len(raw)})
        self.assertEqual(readiness.slim_bytes(first, None), (None, []))                 # a receipt in the form is left as it is

    def test_slim_dry_run_changes_nothing_and_apply_keeps_the_original_first(self):
        checkout = self.tmp / "checkout" / readiness.FOLDER / "receipts"
        checkout.mkdir(parents=True)
        whole = receipt()
        path = checkout / f"{whole['key']}.json"
        raw = as_file(whole)
        path.write_bytes(raw)
        dry = readiness.slim_file(path, self.store, apply=False)
        self.assertEqual(dry["state"], "would be slimmed")
        self.assertEqual(path.read_bytes(), raw)
        self.assertFalse(self.store.root.exists())
        done = readiness.slim_file(path, self.store, apply=True)
        self.assertEqual(done["state"], "slimmed")
        self.assertEqual(done["original"], {"sha256": sha(raw), "bytes": len(raw)})
        self.assertLess(path.stat().st_size, len(raw) // 10)
        # The original is in the store by its digest, byte for byte, with the form it was brought to beside it.
        self.assertEqual(self.store.original(sha(raw)), raw)
        self.assertEqual(self.store.slim_of(sha(raw)), sha(path.read_bytes()))
        slim = json.loads(path.read_text())
        self.assertEqual(what_a_reader_reads(slim, [self.store.entries]), what_a_reader_reads(whole, []))
        self.assertEqual({k: v for k, v in slim.items() if k not in ("offline", "slimmedFrom")}, {k: v for k, v in whole.items() if k != "offline"})
        again = readiness.slim_file(path, self.store, apply=True)
        self.assertEqual(again["state"], "in the form")
        self.assertEqual(json.loads(path.read_text()), slim)

    def test_the_command_takes_only_receipts_no_commit_takes_unless_named(self):
        root = self.tmp / "checkout"
        folder = root / readiness.FOLDER / "receipts"
        folder.mkdir(parents=True)
        small, large = receipt("a" * 64), receipt("b" * 64, many=30_000)
        (folder / f"{small['key']}.json").write_bytes(as_file(small))
        (folder / f"{large['key']}.json").write_bytes(as_file(large))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = readiness.main(["slim", "--root", str(root), "--store", str(self.store.root), "--over", str(1 << 20), "--json"])
        rows = {Path(r["path"]).stem[:1]: r for r in json.loads(out.getvalue())["receipts"]}
        self.assertEqual(code, 1)                                                        # something is to be done, and nothing was
        self.assertEqual(set(rows), {"b"})
        self.assertEqual(rows["b"]["state"], "would be slimmed")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(readiness.main(["slim", "--root", str(root), "--store", str(self.store.root), "--over", str(1 << 20), "--apply"]), 0)
        self.assertEqual((folder / f"{small['key']}.json").read_bytes(), as_file(small))  # one a commit takes stays as its job wrote it
        self.assertIn("slimmedFrom", json.loads((folder / f"{large['key']}.json").read_text()))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(readiness.main(["slim", "--root", str(root), "--store", str(self.store.root), "--over", str(1 << 20)]), 0)

    def test_entries_checks_every_list_and_takes_a_missing_one_back_from_a_file_that_has_it(self):
        whole = receipt()
        path = self.tmp / "receipt.json"
        original = self.tmp / "original.json"
        original.write_bytes(as_file(whole))
        slim, _ = readiness.slim_bytes(as_file(whole), None)                             # nothing kept: the lists are nowhere
        path.write_bytes(slim)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = readiness.main(["entries", str(path), "--store", str(self.store.root), "--json"])
        said = json.loads(out.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(len(said["missing"]), 2)
        self.assertIsNone(said["read"])                                                   # no digest of what could not all be read
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = readiness.main(["entries", str(path), "--store", str(self.store.root), "--from", str(original), "--json"])
        back = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(back["missing"], [])
        self.assertEqual(back["restored"], 2)
        # What is read from the slim receipt is what is read from the original: the same digest over all of it.
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(readiness.main(["entries", str(original), "--store", str(self.store.root), "--json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["read"], back["read"])
        self.assertEqual(back["read"]["archives"], 4)

    def test_a_slim_receipt_is_held_to_what_its_job_wrote(self):
        """`setup.py` reads a job's output held to the digest the job's result recorded. A receipt brought to the new
        form is another file: it is taken when the store vouches that it is the form of exactly that original, and
        refused when it was edited since, or when nothing here knows the original."""
        whole = receipt()
        raw = as_file(whole)
        path = self.tmp / "receipt.json"
        path.write_bytes(raw)
        readiness.slim_file(path, self.store, apply=True)
        slim = path.read_bytes()
        result = json.dumps({"outputs": [{"path": "verification/readiness/receipts/k.json", "sha256": sha(raw)}]}).encode()
        with unittest.mock.patch.dict("os.environ", {"ITL_READINESS_STORE": str(self.store.root)}):
            self.assertEqual(setup.as_written("job-1", "verification/readiness/receipts/k.json", slim, result), slim)
            edited = slim.replace(b'"state": "ready"', b'"state": "ready" ')
            with self.assertRaises(setup.Problem) as caught:
                setup.as_written("job-1", "verification/readiness/receipts/k.json", edited, result)
            self.assertIn("is not what the job job-1 wrote", str(caught.exception))
        with unittest.mock.patch.dict("os.environ", {"ITL_READINESS_STORE": str(self.tmp / "another-machine")}):
            with self.assertRaises(setup.Problem) as caught:
                setup.as_written("job-1", "verification/readiness/receipts/k.json", slim, result)
            self.assertIn("original", str(caught.exception))
        # A file that only claims to come from that original, with nothing of the form about it, is refused as before.
        with unittest.mock.patch.dict("os.environ", {"ITL_READINESS_STORE": str(self.store.root)}):
            with self.assertRaises(setup.Problem):
                setup.as_written("job-1", "verification/readiness/receipts/k.json", raw + b"\n", result)


J = "jj"


def jj(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([J, *args], cwd=cwd, capture_output=True, text=True)


class TheStrayFile(unittest.TestCase):
    """The default checkout holds XTable's receipt as its job wrote it, untracked: jj takes no new file that large.
    A line that tracks the receipt in its new form then lands there. On a made-up repository, with a receipt over
    jj's limit for a new file (1 MiB): what jj does when nothing is done first, and after `slim --apply`."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="entry-lists-jj-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.store = readiness.Store(self.tmp / "store")
        self.assertEqual(jj(self.repo, "git", "init").returncode, 0)
        (self.repo / "base.txt").write_text("base\n")
        jj(self.repo, "describe", "-m", "base")
        self.base = jj(self.repo, "log", "--no-graph", "-r", "@", "-T", "change_id").stdout.strip()
        jj(self.repo, "new", "-m", "the checkout's own work")
        self.checkout = jj(self.repo, "log", "--no-graph", "-r", "@", "-T", "change_id").stdout.strip()
        self.whole = receipt(many=9_000)
        self.raw = as_file(self.whole)
        self.assertGreater(len(self.raw), 1 << 20)
        self.rel = Path(readiness.FOLDER) / "receipts" / f"{self.whole['key']}.json"
        # The run's line: the receipt in its new form, as `slim` gives it of the same bytes in the run's workspace.
        slim, _ = readiness.slim_bytes(self.raw, None)
        jj(self.repo, "new", "-m", "the run's line", self.base)
        (self.repo / self.rel).parent.mkdir(parents=True)
        (self.repo / self.rel).write_bytes(slim)
        self.line = jj(self.repo, "log", "--no-graph", "-r", "@", "-T", "change_id").stdout.strip()
        jj(self.repo, "edit", self.checkout)
        self.assertFalse((self.repo / self.rel).exists())
        (self.repo / self.rel).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / self.rel).write_bytes(self.raw)                                     # the stray file, as the collector applied it
        self.assertIn("Refused to snapshot", jj(self.repo, "status").stderr)

    def land(self) -> str:
        landed = jj(self.repo, "new", self.checkout, self.line, "-m", "land the run's line")
        self.assertEqual(landed.returncode, 0, landed.stderr)
        return landed.stderr

    @cost("tool")
    def test_landed_over_the_stray_file_jj_keeps_it_and_then_records_it_as_a_change(self):
        """The hazard, shown: jj skips the update, and the next snapshot takes the old form as a change to the
        tracked receipt (the limit is for new files). `slim --apply` then brings the file to what the line holds."""
        self.assertIn("skipped because there were conflicting changes", self.land())
        self.assertEqual((self.repo / self.rel).read_bytes(), self.raw)
        self.assertIn(f"M {self.rel}", jj(self.repo, "status").stdout)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(readiness.main(["slim", "--root", str(self.repo), "--store", str(self.store.root), "--over", str(1 << 20), "--apply"]), 0)
        self.assertIn("The working copy has no changes", jj(self.repo, "status").stdout)
        self.assertEqual(self.store.original(sha(self.raw)), self.raw)

    @cost("tool")
    def test_slimmed_first_the_line_lands_with_no_change_and_no_warning(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(readiness.main(["slim", "--root", str(self.repo), "--store", str(self.store.root), "--over", str(1 << 20), "--apply"]), 0)
        self.assertEqual(self.store.original(sha(self.raw)), self.raw)                   # kept before the file was replaced
        said = self.land()
        self.assertNotIn("skipped", said)
        status = jj(self.repo, "status")
        self.assertNotIn("Refused to snapshot", status.stderr)
        self.assertIn("The working copy has no changes", status.stdout)
        self.assertEqual(what_a_reader_reads(json.loads((self.repo / self.rel).read_text()), [self.store.entries]), what_a_reader_reads(self.whole, []))


import unittest.mock  # noqa: E402  (used by TheReceipt)

if __name__ == "__main__":
    unittest.main()
