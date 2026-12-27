"""Archive cache selection and remembered refusals, entirely in a disposable home."""
import builtins
import contextlib
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock


class Cache(unittest.TestCase):
    def setUp(self):
        root = self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        env = {name: str(root / name) for name in (
            "HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME",
            "ITL_TRANSFERS_HOME", "ITL_JOURNAL", "ITL_ORIGINALS_HOME")}
        self.assertTrue(all(Path(p).resolve().is_relative_to(root) for p in env.values()))
        env.update(ITL_ORIGINALS_STORE=f"dir:{root / 'store'}", ITL_ORIGINALS_UPLOAD="manual", ITL_UNDER_TEST="1")
        self.enterContext(mock.patch.dict(os.environ, env, clear=True))
        import artifacts
        self.a = artifacts
        self.archive = artifacts.home()
        self.ordinary = Path.home() / ".cache/in-the-loop/originals-cache"
        self.store = artifacts.DirStore(root / "store", artifacts.BUCKETS["ordinary"], readonly=True)
        # The store's reader and filesystem are real. No network or transfer budget is needed here.
        self.enterContext(mock.patch.object(artifacts, "store_for", return_value=self.store))
        for path in (self.archive, artifacts.machines_own(), artifacts.cache_home(), artifacts.transfer_budget.home(), self.store.root):
            self.assertTrue(path.resolve().is_relative_to(root))
        self.occ = "20261226T101010Z-000000aaaaaaaaaa"
        self.suffix = f"{artifacts.id_date(self.occ)}/{self.occ}.json"
        self.key = "occurrences/" + self.suffix
        self.receipt = dict(schema=artifacts.OCCURRENCE_SCHEMA, id=self.occ, kind="job-outputs", access="ordinary",
                            status="complete", logical="outputs", custody={"state": "remote_verified"})
        self.content = b"made-up trace\n"
        self.sha = hashlib.sha256(self.content).hexdigest()
        self.closure = f"closures/{self.sha}.gzip/1.json"
        self.mark = dict(id=self.occ, state="closed", cause="withdrawn", digest=self.sha, encoding="gzip")

    def put(self, base, name, data):
        path = base / name
        self.assertTrue(path.resolve().is_relative_to(self.root))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else self.a.canonical(data))

    def protect_ordinary(self):
        """An empty result would not catch reading the wrong cache and then filtering its rows."""
        def guard(real):
            def call(path, *args, **kwargs):
                if isinstance(path, (str, os.PathLike)) and Path(path).is_relative_to(self.ordinary):
                    self.fail(f"{real.__name__} touched the ordinary cache")
                return real(path, *args, **kwargs)
            return call
        for module, name in ((os, "mkdir"), (os, "scandir"), (os, "listdir"), (os, "open"), (builtins, "open"), (io, "open")):
            self.enterContext(mock.patch.object(module, name, guard(getattr(module, name))))

    def listing(self, offline=True):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.a.main(["list", "--json"] + (["--offline"] if offline else []))
        self.assertEqual(code, 0, err.getvalue())
        return json.loads(out.getvalue()), err.getvalue()

    def test_only_the_ordinary_archive_reads_its_cache_including_by_an_equivalent_name(self):
        self.put(self.ordinary / "catalog/ordinary", self.key, self.receipt)
        own = self.a.machines_own()
        own.mkdir(parents=True)
        alias = self.root / "alias"
        alias.symlink_to(own)
        for name in ("", str(own), str(alias)):
            with mock.patch.dict(os.environ, ITL_ORIGINALS_HOME=name):
                self.assertEqual(self.listing(), ([self.receipt], ""))
        self.protect_ordinary()
        for override in ({}, {"ITL_ORIGINALS_CACHE": ""}):
            with mock.patch.dict(os.environ, override):
                self.assertEqual(self.listing(), ([], ""))
                with mock.patch.object(self.a.DirStore, "list", side_effect=self.a.StoreError("made up")):
                    rows, warning = self.listing(offline=False)
                self.assertEqual(rows, [])
                self.assertIn("warn: the store was not read", warning)
        with mock.patch.dict(os.environ, ITL_ORIGINALS_CACHE=str(self.root / "explicit")):
            with self.assertRaises(self.a.Unavailable):
                self.a.Reader(cache=self.ordinary)

    def test_two_archives_restart_separately_and_explicit_choices_still_win(self):
        self.protect_ordinary()
        self.put(self.store.root, self.key, self.receipt)
        self.assertEqual(self.listing(offline=False), ([self.receipt], ""))
        cache = self.a.cache_home()
        self.assertEqual(cache.stat().st_mode & 0o777, 0o700)
        with mock.patch.object(self.a.DirStore, "list", side_effect=self.a.StoreError("made up")):
            self.assertEqual(self.listing(offline=False)[0], [self.receipt])
        with mock.patch.dict(os.environ, ITL_ORIGINALS_HOME=str(self.root / "second")):
            self.assertEqual(self.listing(), ([], ""))
            self.assertNotEqual(self.a.cache_home(), cache)
        self.assertEqual(self.listing(), ([self.receipt], ""))
        with mock.patch.dict(os.environ, ITL_ORIGINALS_CACHE=str(self.root / "explicit")):
            self.assertEqual(self.a.Reader().cache, self.root / "explicit")
            self.assertEqual(self.a.Reader(cache=self.root / "chosen").cache, self.root / "chosen")
        self.assertFalse(self.ordinary.exists())

    def test_an_unusable_or_shared_cache_has_no_fallback(self):
        cache = self.a.cache_home()
        cache.parent.mkdir(parents=True, exist_ok=True)
        self.protect_ordinary()
        for name in ("ITL_ORIGINALS_CACHE", "ITL_ORIGINALS_HOME"):
            with mock.patch.dict(os.environ, {name: "  "}), self.assertRaises(self.a.Unavailable):
                self.a.Reader()
        with self.assertRaises(self.a.Unavailable):
            self.a.Reader(cache=Path("  "))
        cache.write_text("not a folder")
        with self.assertRaises(self.a.Unavailable):
            self.a.Reader()
        cache.unlink()
        cache.symlink_to(self.ordinary)
        with self.assertRaises(self.a.Unavailable):
            self.a.Reader()
        with self.assertRaises(self.a.Unavailable):
            self.a.Reader(cache=self.ordinary)
        with mock.patch.dict(os.environ, ITL_ORIGINALS_CACHE=str(self.ordinary)), self.assertRaises(self.a.Unavailable):
            self.a.TraceClosures().closed(self.sha)
        cache.unlink()
        for folder in ("catalog", "catalog/ordinary/withdrawn", "catalog/ordinary/closures", "objects/ordinary"):
            path = cache / folder
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(self.ordinary / folder)
            with self.assertRaises(self.a.Unavailable):
                self.a.Reader()
            path.unlink()
        self.assertFalse(self.ordinary.exists())

    def test_another_name_for_the_ordinary_cache_is_still_reserved(self):
        target = self.root / "existing"
        target.mkdir()
        self.ordinary.parent.mkdir(parents=True)
        self.ordinary.symlink_to(target)
        self.ordinary = target
        self.protect_ordinary()
        with self.assertRaises(self.a.Unavailable):
            self.a.Reader(cache=target)
        with mock.patch.dict(os.environ, ITL_ORIGINALS_HOME=str(target / "alternate")), self.assertRaises(self.a.Unavailable):
            self.a.Reader()

    def test_a_denial_known_only_in_the_former_cache_never_becomes_permission(self):
        former = self.ordinary / "catalog/ordinary"
        self.put(former, self.closure, self.mark)
        self.put(former, "withdrawn/" + self.suffix, {"id": self.occ})
        with mock.patch.dict(os.environ, ITL_ORIGINALS_HOME=""):
            self.assertTrue(self.a.TraceClosures().closed(self.sha))
            self.assertIsNotNone(self.a.Reader(offline=True).withdrawal(self.occ))
        self.protect_ordinary()
        local = mock.Mock()
        local.rows.return_value = [self.receipt]
        dest = self.root / "out"
        for digest, encoding in (("short", "gzip"), (self.sha, "unknown")):
            with self.assertRaises(self.a.Unavailable):
                self.a.Reader().closed(digest, encoding)
        for path in self.a.ordinary_log_paths(self.sha):
            self.put(path.parent, path.name, gzip.compress(self.content))
        for offline in (True, False):
            reader = self.a.Reader(offline=offline, journal=local)
            self.assertEqual(reader.find(), [])
            with self.assertRaises(self.a.Unavailable):
                reader.withdrawal(self.occ)
            with self.assertRaises(self.a.Unavailable):
                reader.fetch(self.occ, dest)
            with self.assertRaises(self.a.Unavailable):
                reader.closed(self.sha)
            self.assertTrue(self.a.TraceClosures().closed(self.sha, refresh=not offline))
            with self.assertRaises(self.a.Unavailable):
                self.a.TraceClosures().closed(self.sha, refresh=not offline, strict=True)
            self.assertIsNone(self.a.log_from_archive(self.sha, dest, remote=not offline))
            self.assertFalse(dest.exists())

    def test_listing_is_not_a_read_check_and_later_refusals_win_even_offline(self):
        self.protect_ordinary()
        self.put(self.store.root, self.key, self.receipt)
        self.put(self.store.root, self.a.object_key(self.sha, "gzip"), gzip.compress(self.content))
        self.assertEqual(self.listing(offline=False), ([self.receipt], ""))
        with self.assertRaises(self.a.Unavailable):
            self.a.Reader(offline=True).receipt(self.occ)
        self.assertTrue(self.a.TraceClosures().closed(self.sha))
        with mock.patch.object(self.store, "size", side_effect=self.a.StoreError("unavailable")):
            self.assertTrue(self.a.TraceClosures().closed(self.sha, refresh=True))
            with self.assertRaises(self.a.StoreError):
                self.a.Reader().receipt(self.occ)
        self.assertTrue(self.a.TraceClosures().closed(self.sha))
        for offline in (False, True):
            self.assertEqual(self.a.Reader(offline=offline).receipt(self.occ), self.receipt)
            self.assertFalse(self.a.TraceClosures().closed(self.sha, refresh=not offline))
        with mock.patch.dict(os.environ, ITL_ORIGINALS_STORE=f"dir:{self.root / 'different'}"):
            with self.assertRaises(self.a.Unavailable):
                self.a.Reader(offline=True).receipt(self.occ)
            self.assertTrue(self.a.TraceClosures().closed(self.sha))
        self.put(self.store.root, "withdrawn/" + self.suffix, {"id": self.occ})
        self.put(self.store.root, self.closure, self.mark)
        for offline in (False, True):
            self.assertEqual(self.listing(offline), ([], ""))
            with self.assertRaisesRegex(self.a.Unavailable, "withdrawn"):
                self.a.Reader(offline=offline).receipt(self.occ)
            self.assertTrue(self.a.TraceClosures().closed(self.sha, refresh=not offline))
