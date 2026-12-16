"""Rebuild runner identities from local Git objects, independently of the collector checkout."""
import hashlib
import unittest
from unittest import mock

from loop_review import admission_capture, audit_capture, capacity_versions, digest, runner_inventory, worker_version

FIRST, SECOND, THIRD = ("1" * 40, "2" * 40, "3" * 40)
RUNNER = {"jobs/pipeline.py": b"caller", "jobs/scheduling.py": b"scheduler",
          "jobs/runner_time.py": b"edit", "jobs/timeout_policy.py": b"rule",
          "jobs/workloads/verify.py": b"work", "jobs/worker_slots.py": b"slots",
          "jobs/runner_capacity.py": b"capacity", "llm-dlc/tools/writer_reviews.py": b"extra",
          "verification/pipeline.py": b"caller"}


def _code(files):
    return digest(b"".join(f"{p}\0{len(files[p])}\0".encode() + files[p] for p in sorted(files)))


class Tree:
    """Record requests and allow corruption of each independent Git response."""
    sha = THIRD

    def __init__(self, commits):
        self.blobs, self.listings, self.fetches, self.lookups = {}, {}, [], []
        for commit, files in commits.items():
            entries = []
            for path, data in files.items():
                header = b"blob " + str(len(data)).encode()
                key = hashlib.sha1(header + b"\0" + data, usedforsecurity=False).hexdigest().encode()
                self.blobs[key] = key + b" " + header + b"\n" + data + b"\n"
                entries.append(b"100644 blob " + key + b" " + str(len(data)).encode() + b"\t" + path.encode() + b"\0")
            self.listings[commit] = b"".join(entries)

    def _git_bytes(self, *args, input_bytes=None):
        if args[0] == "ls-tree":
            self.lookups.append(args[2])
            return self.listings[args[2]]
        if args[0] == "cat-file" and args[1].startswith("--batch-check"):
            return b"".join(k + (b" commit\n" if k.decode() in self.listings else b" missing\n")
                            for k in input_bytes.splitlines())
        if args == ("cat-file", "--batch"):
            self.fetches.append(input_bytes.splitlines())
            return b"".join(self.blobs[k] for k in self.fetches[-1])
        raise AssertionError(args)


class RunnerInventory(unittest.TestCase):
    def test_current_checkout_agrees_with_the_live_inventory_contract(self):
        from loop_review import ROOT
        import pipeline

        sources = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in pipeline.code_files(ROOT)}
        inventory = runner_inventory.read(Tree({FIRST: sources}), [FIRST])
        self.assertEqual(inventory[FIRST].expanded, pipeline.code_digest(ROOT))

    def test_original_and_expanded_code_and_both_capacity_signatures(self):
        excluded = {"jobs/test_job.py": b"ignore", "jobs/fixtures/example.json": b"ignore"}
        files = dict(RUNNER, **excluded)
        tree = Tree({FIRST: files, SECOND: dict(reversed(list(files.items())))})
        index = runner_inventory.read(tree, [FIRST, SECOND, FIRST], sources=(worker_version.SCHEDULER,))
        self.assertEqual(tree.lookups, [FIRST, SECOND])
        self.assertEqual(len(tree.fetches), 1)
        self.assertEqual(len(tree.fetches[0]), len(set(RUNNER.values())))
        self.assertEqual(index[FIRST], index[SECOND])
        core = _code({k: v for k, v in RUNNER.items() if not k.startswith("llm-dlc/")})
        current = _code(RUNNER)
        gate = _code({k: RUNNER[k] for k in ("jobs/pipeline.py", "jobs/workloads/verify.py")})
        recorded = _code({k: RUNNER[k] for k in ("jobs/pipeline.py", "jobs/workloads/verify.py",
                                                  "jobs/worker_slots.py", "jobs/runner_capacity.py")})
        versions = sorted((core, current))
        self.assertEqual(worker_version.project(index[FIRST]), dict(scheduler=digest(b"scheduler"), digests=versions))
        self.assertEqual(capacity_versions.project(index[FIRST]), dict(gate=None, digests=versions))
        for kind, name, pin, code in (("legacy", "_LEGACY_CORE", gate, core),
                                      ("legacy", "_LEGACY_EXPANDED", gate, current),
                                      ("recorded", "_RECORDED", recorded, current)):
            with mock.patch.object(capacity_versions, name, {pin}):
                self.assertEqual(capacity_versions.project(index[FIRST]), dict(gate=kind, digests=[code]))

    def test_time_audit_never_reads_collector_or_legacy_blobs(self):
        tree = Tree({FIRST: RUNNER, SECOND: {"jobs/pipeline.py": b"legacy"}})
        versions = audit_capture.runner_versions(tree, [FIRST, SECOND, THIRD])
        self.assertEqual(tree.lookups, [FIRST, SECOND])
        self.assertEqual(len(tree.fetches), 1)
        self.assertEqual(versions, {FIRST: dict(digest=_code(RUNNER), caller=digest(b"caller"),
                                              code=dict(choices=digest(b"edit"), rules=digest(b"rule"))),
                                    SECOND: dict(legacy=True), THIRD: None})

    def test_capacity_observations_require_their_assignment(self):
        runner = dict(backend="local", host="local", pid=7, capacity={})
        with self.assertRaisesRegex(ValueError, "no corresponding worker assignment"):
            admission_capture.project({}, dict(runner=runner, limits={}))

    def test_one_pass_preserves_distinct_admission_and_capacity_cohorts(self):
        tree = Tree({FIRST: RUNNER, SECOND: {"jobs/pipeline.py": b"legacy"}})

        def capture(source, *, observe):
            self.assertIs(source, tree)
            observe(dict(id="test", needs=[dict(job="build")]), None)
            observe(dict(id="build"), None)
            return dict(jobs=[dict(id="test", admittedAt="at", runnerCommit=FIRST),
                              dict(id="build", admittedAt="at", runnerCommit=SECOND)])

        with (mock.patch.object(admission_capture.capture, "LocalTree", return_value=tree),
              mock.patch.object(admission_capture.capture, "capture", capture)):
            data = admission_capture.at(THIRD, include_capacity=True)
        self.assertEqual(tree.lookups, [FIRST, SECOND])
        self.assertEqual(data["versions"], {FIRST: worker_version.read(tree, FIRST)})
        self.assertEqual(data["capacityVersions"], capacity_versions.read(tree, [FIRST, SECOND]))

    def test_missing_inputs_affect_only_their_own_projection(self):
        only = {"jobs/pipeline.py": b"caller", "jobs/runner_time.py": b"edit"}
        tree = Tree({FIRST: only, SECOND: RUNNER})
        self.assertIsNone(audit_capture.runner_versions(tree, [FIRST])[FIRST])
        self.assertEqual(worker_version.read(tree, FIRST), dict(scheduler=None, digests=[]))
        self.assertEqual(capacity_versions.read(tree, [FIRST])[FIRST], dict(gate=None, digests=[_code(only)]))
        versions = worker_version.read_many(tree, [THIRD, "unavailable", None, SECOND])
        self.assertEqual(versions[THIRD], dict(scheduler=None, digests=[]))
        self.assertEqual(versions["unavailable"], versions[THIRD])
        self.assertEqual(versions[SECOND]["scheduler"], digest(b"scheduler"))
        self.assertNotIn("unavailable", tree.lookups)

    def test_invalid_tree_metadata_is_rejected_before_fetch(self):
        tree = Tree({FIRST: RUNNER})
        raw = tree.listings[FIRST]
        for entry in (raw[:-1], raw + raw, raw.replace(b"100644", b"120000"),
                      raw.replace(b"blob ", b"tree "), raw.replace(b"blob ", b"blob x"),
                      raw.replace(b" 6\t", b" -1\t"), raw.replace(b" 6\t", b" 8388609\t")):
            tree.listings[FIRST] = entry
            self.assertEqual(runner_inventory.read(tree, [FIRST]), {})
        self.assertEqual(tree.fetches, [])

    def test_malformed_batches_never_seed_a_valid_layout(self):
        files = {"jobs/pipeline.py": b"caller", "jobs/scheduling.py": b"scheduler"}
        for alter in (lambda b: b[:-1], lambda b: b + b"extra", lambda b: b.replace(b"blob", b"tree"),
                      lambda b: b.replace(b" 9\n", b" 7\n"), lambda b: b.replace(b"scheduler", b"SCHEDULER")):
            tree = Tree({FIRST: files, SECOND: files})
            clean = tree._git_bytes

            def corrupt(*args, **kwargs):
                raw = clean(*args, **kwargs)
                if args == ("cat-file", "--batch") and len(tree.fetches) == 1:
                    return alter(raw)
                return raw

            tree._git_bytes = corrupt
            items = runner_inventory.read(tree, [FIRST, SECOND])
            self.assertEqual(list(items), [SECOND])
            self.assertEqual(tree.fetches[0], tree.fetches[1])
            self.assertEqual(items[SECOND].expanded, _code(files))
