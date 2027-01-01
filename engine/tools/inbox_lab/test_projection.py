"""File-backed tests. Run python3 -B -m unittest discover -s engine/tools/inbox_lab.

Optional synthetic timing: python3 -B engine/tools/inbox_lab/test_projection.py --benchmark
"""

from contextlib import closing
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import projection as p
CHECKOUT = Path(__file__).resolve().parents[3]
if CHECKOUT.name == "core" and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path.append(str(CHECKOUT / "lib/tools"))
from cost_tier import cost  # noqa: E402


def head(n):
    return p.Head("checkout/abc", n, f"{n:064x}")


def item(i):
    return dict(id=f"{i:064x}", session=f"{i % 4:032x}", at_ms=i,
                client="codex", kind="ToolStarted")


def export(n):
    def lines():
        yield dict(format="itl-shadow/v1", **vars(head(n)))
        yield from (item(i) for i in range(n))
    return BytesIO(b"".join(json.dumps(line).encode() + b"\n" for line in lines()))


def page(start, end, **changes):
    header = dict(format="itl-shadow-page/v1", **vars(head(end)),
                  after=dict(next=start, sha256=head(start).sha256))
    header.update(changes)
    return BytesIO(json.dumps(header).encode() + b"\n" + b"".join(
        json.dumps(item(i)).encode() + b"\n" for i in range(start, end)))


class Projection(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()

    @cost("tool")
    def test_cli_and_warm_advance(self):
        output = subprocess.check_output(
            [sys.executable, "-B", p.__file__, self.directory], input=export(4).getvalue())
        report = json.loads(output)
        path = Path(report.pop("path"))
        self.assertEqual(report, vars(head(4)))
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with p.open_index(path, head(4)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone(), ("wal",))
            self.assertEqual(db.execute("PRAGMA synchronous").fetchone(), (1,))
            p.advance(db, head(4), head(8), (item(i) for i in range(4, 8)))
            p.advance(db, head(8), head(10), [item(8), item(9)])
            with self.assertRaises(p.RebuildRequired):
                p.advance(db, head(4), head(5), [item(4)])
        rebuilt, after = p.rebuild(self.directory, export(10))
        with p.open_index(path, after) as db, p.open_index(rebuilt, after) as fresh:
            self.assertEqual(p.match(db, after), p.match(fresh, after))
            self.assertEqual(list(p.ordered(db)), list(p.ordered(fresh)))
            self.assertEqual(db.execute("SELECT pos FROM by_session WHERE session=? ORDER BY pos",
                                        (bytes(16),)).fetchall(), [(0,), (4,), (8,)])
            self.assertEqual(db.execute("SELECT pos FROM by_delivery WHERE delivery=?",
                                        (bytes.fromhex(item(7)["id"]),)).fetchone(), (7,))

    def test_empty_and_rejected_batches_are_atomic(self):
        path, before = p.rebuild(self.directory, export(0))
        with p.open_index(path, before) as db:
            for rows in ([item(0)], [item(0), item(0)], [item(0), item(1), item(2)],
                         [item(0), dict(item(1), at_ms=True)], [item(0), dict(item(1), data="x")],
                         [item(0), None], [item(0), dict(item(1), kind="TurnFailed")],
                         [item(0), dict(item(1), kind="SessionEnded", client="agy")]):
                with self.assertRaises((ValueError, sqlite3.IntegrityError)):
                    p.advance(db, before, head(2), rows)
                p.match(db, before)
            with self.assertRaises(ValueError):
                p.advance(db, before, head(4097), [])
            p.advance(db, before, head(1), [item(0)])

    def test_catch_up_full_partial_and_empty_pages(self):
        path, before = p.rebuild(self.directory, export(1))
        with p.open_index(path, before) as db:
            full = p.catch_up(db, before, page(1, 4097))
            self.assertEqual(full, head(4097))
            end = p.catch_up(db, full, page(4097, 4099))
            self.assertEqual(end, head(4099))
            writes = db.total_changes
            self.assertEqual(p.catch_up(db, end, page(4099, 4099)), end)
            self.assertEqual(db.total_changes, writes)
            with self.assertRaises(p.RebuildRequired):
                p.catch_up(db, full, page(4097, 4097))
        with p.open_index(path, end) as db:
            self.assertEqual(list(p.ordered(db)), list(p.entries(map(item, range(end.next)), 0, end.next)))

    def test_catch_up_rejects_invalid_or_unrelated_pages_atomically(self):
        path, before = p.rebuild(self.directory, export(1))
        # Fail after a block of 1,024 rows has reached the open transaction.
        valid = page(1, 1026).getvalue()
        with p.open_index(path, before) as db:
            original = list(p.ordered(db))
            for source in (export(2), page(1, 2, format="itl-shadow-page/v2"),
                           page(1, 2, stream="other"), page(0, 2), page(1, 2, after=None),
                           page(1, 2, after=dict(next=1, sha256="f"*64)),
                           page(1, 2, after=dict(next=True, sha256=before.sha256)),
                           page(1, 1, sha256="f"*64), page(1, 0), page(1, 4098),
                           BytesIO(page(1, 1).getvalue() + b"{}\n"),
                           BytesIO(valid[:-1]), BytesIO(valid + b"{}\n")):
                with self.assertRaises(ValueError):
                    p.catch_up(db, before, source)
                p.match(db, before)
                self.assertEqual(list(p.ordered(db)), original)
            self.assertEqual(p.catch_up(db, before, BytesIO(valid)), head(1026))

    def test_incomplete_exports_are_never_published(self):
        path, before = p.rebuild(self.directory, export(0))
        valid = export(2).getvalue()
        for raw in (valid[:-1], valid.splitlines(keepends=True)[0], valid + b"{}\n",
                    valid.replace(b'"next"', b'"next":3,"next"'), b"x"*4097,
                    valid.replace(b"ToolStarted", b"Unknown"), valid.replace(b"codex", b"unknown"),
                    valid.replace(b"itl-shadow/v1", b"itl-shadow/v2")):
            with self.assertRaises(ValueError):
                p.rebuild(self.directory, BytesIO(raw))
        self.assertEqual(list(self.directory.iterdir()), [path])
        with p.open_index(path, before):
            pass

    @cost("tool")
    def test_crash_between_item_insert_and_head_update(self):
        path, before = p.rebuild(self.directory, export(1))
        code = """
import os, sys
from test_projection import p, head, item
def interrupted():
    for i in range(1,1025):
        yield item(i)
    os._exit(91)
with p.open_index(sys.argv[1], head(1)) as db:
    p.advance(db, head(1), head(1026), interrupted())
"""
        result = subprocess.run([sys.executable, "-B", "-c", code, path],
                                cwd=Path(__file__).resolve().parent)
        self.assertEqual(result.returncode, 91)
        with p.open_index(path, before) as db:
            p.advance(db, before, head(3), [item(1), item(2)])

    def test_divergence_hole_corruption_and_loss(self):
        path, before = p.rebuild(self.directory, export(5))
        for pin in (head(4), head(6), p.Head("other", 5, before.sha256),
                    p.Head(before.stream, 5, "f"*64)):
            with self.assertRaises(p.RebuildRequired), p.open_index(path, pin):
                pass
        with p.open_index(path, before) as db, db:
            db.execute("DELETE FROM by_delivery WHERE pos=2")
        with self.assertRaises(p.RebuildRequired), p.open_index(path, before):
            pass
        path.write_bytes(b"damaged")
        with self.assertRaises(sqlite3.DatabaseError), p.open_index(path, before):
            pass
        recovered, _ = p.rebuild(self.directory, export(5))
        self.assertEqual(path.read_bytes(), b"damaged")
        with p.open_index(recovered, before):
            pass
        recovered.unlink()
        with self.assertRaises(p.RebuildRequired), p.open_index(recovered, before):
            pass

    def test_warm_advance_refuses_changes_outside_consumer(self):
        for external in (False, True):
            path, before = p.rebuild(self.directory, export(4))
            with p.open_index(path, before) as db:
                if external:
                    with closing(sqlite3.connect(path)) as other, other:
                        other.execute("DELETE FROM by_session WHERE pos=1")
                else:
                    with db:
                        db.execute("DELETE FROM by_delivery WHERE pos=1")
                with self.assertRaises(p.RebuildRequired):
                    p.advance(db, before, head(5), [item(4)])
                with self.assertRaises(p.RebuildRequired):
                    p.catch_up(db, before, page(4, 4))
                p.match(db, before)
            with self.assertRaises(p.RebuildRequired), p.open_index(path, before):
                pass

    def test_changed_keys_with_complete_offsets_and_matching_head(self):
        for query in ("UPDATE by_session SET session=zeroblob(16) WHERE pos=1",
                      "UPDATE by_delivery SET delivery=X'" + "ff"*32 + "' WHERE pos=1",
                      "PRAGMA user_version=2"):
            path, before = p.rebuild(self.directory, export(3))
            with p.open_index(path, before) as db, db:
                db.execute(query)
                p.match(db, before)
                self.assertEqual(db.execute("PRAGMA quick_check").fetchone(), ("ok",))
            with self.assertRaises(p.RebuildRequired), p.open_index(path, before):
                pass

    def test_private_files(self):
        path, before = p.rebuild(self.directory, export(1))
        link = self.directory / "alias"
        link.symlink_to(self.directory)
        with self.assertRaises(ValueError):
            p.rebuild(link, export(1))
        os.link(path, self.directory / "hard-link")
        with self.assertRaises(ValueError), p.open_index(path, before):
            pass
        (self.directory / "hard-link").unlink()
        Path(str(path) + "-wal").symlink_to(path)
        with self.assertRaises(ValueError), p.open_index(path, before):
            pass
        self.directory.chmod(0o755)
        with self.assertRaises(ValueError):
            p.rebuild(self.directory, export(1))


def benchmark():
    """Time this projection only, with input generation outside both timers."""
    from hashlib import sha256
    from time import perf_counter

    def observation(i):
        row = item(i)
        row["id"] = sha256(i.to_bytes(8, "little")).hexdigest()
        row["session"] = f"{i % 1024:032x}"
        return row

    count, batch = 56_000, 256
    header = dict(format="itl-shadow/v1", **vars(head(count)))
    source = BytesIO(json.dumps(header).encode() + b"\n" + b"".join(
        json.dumps(observation(i), separators=(",", ":")).encode() + b"\n" for i in range(count)))
    more = [observation(i) for i in range(count, 2*count)]
    runs = []
    for _ in range(3):
        with tempfile.TemporaryDirectory() as directory:
            source.seek(0)
            start = perf_counter()
            path, before = p.rebuild(Path(directory).resolve(), source)
            cold = perf_counter() - start
            size = path.stat().st_size
            with p.open_index(path, before) as db:
                start = perf_counter()
                for i in range(0, count, batch):
                    end = min(i + batch, count)
                    p.advance(db, head(count+i), head(count+end), more[i:end])
                warm = perf_counter() - start
            with p.open_index(path, head(2*count)):
                pass
            runs.append(dict(rebuild_seconds=cold, checkpointed_bytes=size, advance_seconds=warm))
    print(json.dumps(dict(python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                          rows_per_phase=count, batch=batch, sessions=1024, runs=runs)))


if __name__ == "__main__":
    if sys.argv[1:] == ["--benchmark"]:
        benchmark()
    else:
        unittest.main()
