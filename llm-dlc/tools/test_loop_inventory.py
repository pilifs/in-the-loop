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
    def test_clock_and_reservation_contracts_share_scope_and_keep_exact_identities(self):
        from loop_review import ROOT, rules
        import pipeline

        files = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in pipeline.code_files(ROOT)}
        source = files["jobs/pipeline.py"]
        changed = source.replace(b"if self.decision or self.policy.truncated:", b"if self.decision:")
        self.assertNotEqual(changed, source)
        submission = source.replace(b"operations.setdefault(key, operation)", b"operations.clear()")
        self.assertNotEqual(submission, source)
        tree = Tree({FIRST: files, SECOND: dict(files, **{"jobs/pipeline.py": changed}),
                     THIRD: dict(files, **{"jobs/pipeline.py": submission})})
        time = audit_capture.runner_versions(tree, [FIRST, SECOND, THIRD])
        capacity = capacity_versions.read(tree, [FIRST, SECOND, THIRD])
        self.assertNotIn("contractSha256", time[THIRD])
        self.assertIsNone(capacity[THIRD]["gate"])
        self.assertEqual(time[FIRST]["contractSha256"], rules.CLOCK_CONTRACT)
        self.assertEqual(capacity[FIRST]["contractSha256"], rules.CLOCK_CONTRACT)
        self.assertEqual(time[FIRST]["caller"], digest(source))
        self.assertEqual(time[FIRST]["digest"], pipeline.code_digest(ROOT))
        self.assertNotIn("contractSha256", time[SECOND])
        self.assertIsNone(capacity[SECOND]["gate"])
        self.assertNotEqual(time[FIRST]["digest"], time[SECOND]["digest"])

    def test_attribution_does_not_hide_admission_changes_or_executable_defaults(self):
        import ast

        def scope(source):
            return capacity_versions._program(source, ast.parse(source), exclude_submission=True)

        caller = b"""def cmd_collect(args): pass
def write_index(): pass
def cmd_resolve(args): pass
def collect_locked(args): pass

def submitted_by(args, at, before=None):
    return None

def admit(job):
    return job.cost < 2

def main():
    p = sub.add_parser("submit")
    p.add_argument("--session", help="label")
"""
        helper = b"def submission_turn(scope, marker): return True\n"
        next_caller = helper + caller.replace(b"return None", b"return 2").replace(b'"label"', b'"help"')
        expected = scope(caller)
        self.assertIsNotNone(expected)
        self.assertEqual(scope(next_caller), expected)
        for old, new in ((b"before=None", b"before=run()"), (b"marker)", b"marker: run())"),
                         (b"def submitted_by", b"@run\ndef submitted_by"),
                         (b"def submission_turn", b"@run\ndef submission_turn"),
                         (b"job.cost < 2", b"job.cost <= 2"), (b'"help"', b'f"{run()}"'),
                         (b"help=", b"default="), (b"--session", b"--workers")):
            self.assertNotEqual(scope(next_caller.replace(old, new)), expected)
        self.assertIsNone(scope(helper + next_caller))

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

    def test_a_new_collector_can_share_a_capacity_contract_but_never_a_runner_digest(self):
        from loop_review import capacity

        caller = b"""def cmd_collect(args):
    pass

def write_index():
    pass

def cmd_resolve(args):
    pass

def collect_locked(args, config):
    pass

def plan(request):
    return request

class Runner:
    def fits(self, cost):
        return cost < 2

def main():
    p = sub.add_parser("collect")
    p = sub.add_parser("run")
"""
        option = b'    p.add_argument("--keeper", action="store_true")\n'
        new = caller.replace(b"    pass", b"    return None", 1).replace(
            b'    p = sub.add_parser("run")', option + b'    p = sub.add_parser("run")')
        old = {**RUNNER, "jobs/pipeline.py": caller}
        later = {**old, "jobs/pipeline.py": new}
        pin = capacity_versions._contract(old)
        self.assertTrue(pin)
        with mock.patch.object(capacity_versions, "_CONTRACTS", {pin: "recorded"}):
            tree = Tree({FIRST: old, SECOND: later})
            index = capacity_versions.read(tree, [FIRST, SECOND])
        self.assertEqual(len(tree.fetches), 2)
        self.assertEqual(len(tree.fetches[1]), 1)
        for key, sources in ((FIRST, old), (SECOND, later)):
            self.assertEqual(index[key], dict(contract="itl-local-admission/v1", contractSha256=pin,
                                              gate="recorded", digests=[_code(sources)]))
        actual = dict(runnerCommit=SECOND, runnerDigest=_code(later))
        self.assertEqual(capacity._source(actual, {"capacity": {}}, index), "matched")
        self.assertEqual(capacity._source(dict(actual, runnerDigest=_code(old)), {"capacity": {}}, index), "mismatch")
        self.assertEqual(capacity._source(actual, {}, index), "unrecognized")
        for altered in (new.replace(b"cost < 2", b"cost <= 2"),
                        new.replace(b"return request", b"return request + 1"),
                        new.replace(b"def cmd_collect", b"@register\ndef cmd_collect"),
                        new.replace(b"cmd_collect(args)", b"cmd_collect(args=register())"),
                        new.replace(b"cmd_collect(args)", b"cmd_collect(args, args)"),
                        new.replace(b'action="store_true"', b'action="unsupported"'),
                        new.replace(b'action="store_true"', b'metavar="DIGEST"'),
                        new.replace(b"def write_index", b"register()\ndef write_index"),
                        new.replace(b"def write_index", b"def cmd_collect(x): pass\ndef write_index"),
                        new + b'bad syntax!',
                        new.replace(b'action="store_true"', b'action=register()'),
                        new.replace(option, b"") + option):
            with self.subTest(sha=digest(altered)):
                self.assertNotEqual(capacity_versions._contract({**old, "jobs/pipeline.py": altered}), pin)
        for path in ("jobs/worker_slots.py", "jobs/runner_capacity.py", "jobs/workloads/verify.py"):
            self.assertNotEqual(capacity_versions._contract({**old, path: b"changed"}), pin)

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
            return dict(revision=THIRD, jobs=[dict(id="test", admittedAt="at", runnerCommit=FIRST),
                              dict(id="build", admittedAt="at", runnerCommit=SECOND)])

        with (mock.patch.object(admission_capture.capture, "LocalTree", return_value=tree),
              mock.patch.object(admission_capture.capture, "capture", capture)):
            data = admission_capture.at(THIRD, include_capacity=True)
        self.assertEqual(tree.lookups, [FIRST, SECOND])
        self.assertEqual(data["versions"], {FIRST: worker_version.read(tree, FIRST)})
        self.assertEqual(data["capacityVersions"], capacity_versions.read(tree, [FIRST, SECOND]))

    def test_absent_runners_use_only_pinned_equal_ancestors_and_keep_their_names(self):
        from loop_review import files, runner_map

        class Source(Tree):
            def _git_bytes(self, *args, **kw):
                if args[0] in ("rev-list", "log"):
                    return (SECOND + "\n").encode()
                return super()._git_bytes(*args, **kw)

        def capture(source, *, observe):
            observe(dict(id="j", needs=[dict(job="build")]), None)
            observe(dict(id="build"), None)
            return dict(revision=THIRD, jobs=[dict(id="j", admittedAt="at", runnerCommit=FIRST),
                                              dict(id="build", admittedAt="at", runnerCommit=SECOND)])

        def read(commits, **kw):
            with (mock.patch.object(admission_capture.capture, "LocalTree", return_value=Source(commits)),
                  mock.patch.object(admission_capture.capture, "capture", capture)):
                return admission_capture.capacity_at(THIRD, **kw)

        all_sources = {FIRST: RUNNER, SECOND: RUNNER}
        archived = {SECOND: RUNNER}
        data, direct, mapping = read(all_sources, record=True)
        self.assertEqual(direct["revisions"][FIRST]["basis"], "direct")
        self.assertEqual(mapping["groups"][SECOND]["originals"], [FIRST])
        raw = files.Embedded(runner_map.render(mapping))
        self.assertEqual(runner_map.load(raw, direct["mapSha256"]), mapping)
        with self.assertRaisesRegex(ValueError, "supplied pin"):
            runner_map.load(raw, digest(b"another"))
        self.assertEqual(read(all_sources, mapping=mapping)[1], direct)
        partial, missing, _ = read(archived)
        self.assertEqual(missing["revisions"][FIRST]["basis"], "unavailable")
        self.assertFalse(partial["capacityVersions"][FIRST]["digests"])
        restored, evidence, _ = read(archived, mapping=mapping)
        self.assertEqual(restored, data)
        self.assertEqual(evidence["historySha256"], direct["historySha256"])
        self.assertEqual(evidence["revisions"][FIRST]["basis"], "attested")
        self.assertEqual(evidence["revisions"][FIRST]["ancestor"], SECOND)
        self.assertEqual(evidence["revisions"][SECOND]["basis"], "direct")
        self.assertEqual(evidence["revisions"][FIRST]["jobs"], 1)

        changed = {**RUNNER, "llm-dlc/tools/writer_reviews.py": b"different"}
        with self.assertRaisesRegex(ValueError, "original runner differs"):
            read({FIRST: changed, SECOND: RUNNER}, mapping=mapping)
        with self.assertRaisesRegex(ValueError, "present but unreadable"):
            read({FIRST: {"jobs/incomplete.py": b"bad"}, SECOND: RUNNER}, mapping=mapping)
        with self.assertRaisesRegex(ValueError, "missing or different"):
            read({SECOND: changed}, mapping=mapping)
        with self.assertRaisesRegex(ValueError, "missing or different"):
            read({}, mapping=mapping)
        group = mapping["groups"][SECOND]
        for other in (dict(mapping, revision=SECOND), dict(mapping, historySha256=digest(b"another")),
                      dict(mapping, groups={}), dict(mapping, groups={FIRST: group}),
                      dict(mapping, groups={SECOND: dict(group, originals=[FIRST, FIRST])})):
            with self.assertRaises(ValueError):
                read(archived, mapping=other)
        with self.assertRaisesRegex(ValueError, "every original"):
            read(archived, record=True)

    def test_missing_inputs_affect_only_their_own_projection(self):
        only = {"jobs/pipeline.py": b"caller", "jobs/runner_time.py": b"edit"}
        tree = Tree({FIRST: only, SECOND: RUNNER})
        self.assertIsNone(audit_capture.runner_versions(tree, [FIRST])[FIRST])
        self.assertEqual(worker_version.read(tree, FIRST), dict(scheduler=None, digests=[]))
        # A loadable test_* adapter is outside the runner's code digest.
        # Never substitute the clean tree's cached inventory at that revision.
        unbound = Tree({FIRST: RUNNER, SECOND: {**RUNNER, "jobs/workloads/test_trial.py": b"unbound"}})
        invalid = capacity_versions.read(unbound, [FIRST, SECOND])
        self.assertTrue(invalid[FIRST]["digests"])
        self.assertEqual(invalid[SECOND], dict(digests=[], gate=None))
        self.assertEqual(worker_version.read(unbound, SECOND), dict(scheduler=None, digests=[]))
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


class LaunchInputs(unittest.TestCase):
    def test_exact_path_lookup_pages_past_replacements_and_searches_merged_history(self):
        from loop_review.pinned import LocalTree

        revs = [f"{n:040x}".encode() for n in range(132)]
        path = "phase [x]/handoff.json"
        outputs = {b"current": b"now", b"earlier": b"then", b"merged": b"side"}
        objects, data = {}, {}
        for key, raw in outputs.items():
            oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False)
            objects[key] = oid.hexdigest().encode() + b" blob " + str(len(raw)).encode() + b"\n"
            data[oid.hexdigest().encode()] = objects[key] + raw + b"\n"
        fetches = []

        def read(*args, input_bytes=None):
            if args[0] == "--literal-pathspecs":
                self.assertEqual(args[-3:], (FIRST, "--", path))
                self.assertEqual(args[1], "log")
                return b"\n".join(revs if "--full-history" in args else revs[:-1]) + b"\n"
            if args == ("cat-file", "--batch-check"):
                rows = []
                for name in input_bytes.splitlines():
                    rev, filename = name.split(b":", 1)
                    self.assertEqual(filename.decode(), path)
                    if rev == revs[1]:
                        rows.append(name + b" missing\n")
                    elif rev == revs[-1]:
                        rows.append(objects[b"merged"])
                    else:
                        rows.append(objects[b"earlier" if rev in revs[129:131] else b"current"])
                return b"".join(rows)
            self.assertEqual(args, ("cat-file", "--batch"))
            keys = input_bytes.splitlines()
            fetches.append(len(keys))
            return b"".join(data[k] for k in keys)

        tree = LocalTree.__new__(LocalTree)
        tree.sha, tree._git_bytes = FIRST, read
        self.assertEqual(tree.version(path, digest(b"now"), current=b"now"), (FIRST, b"now"))
        self.assertFalse(fetches)
        self.assertEqual(tree.version(path, digest(b"then")), (revs[129].decode(), b"then"))
        self.assertEqual(fetches, [1, 2])
        self.assertEqual(tree.version(path, digest(b"side")), (revs[-1].decode(), b"side"))
        self.assertIsNone(tree.version(path, digest(b"elsewhere")))
        with self.assertRaises(ValueError):
            tree.version(path + "\nother", digest(b"now"))
        with self.assertRaises(ValueError):
            tree.version(path, "bad pin")
        tree._git_bytes = mock.Mock(side_effect=[revs[0] + b"\n", b""])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            tree.version(path, digest(b"then"))

    def test_missing_study_keeps_frozen_briefs_without_admitting_a_charge(self):
        from loop_review import encode, phase_costs, proof_fork

        generation = digest(b"generation")
        base = f"case/assembly/{generation}"
        launches = []
        for stage in ("generate", "setup"):
            start = digest(encode([stage, stage, "start", None]))
            launches.append(dict(case="case", stage=stage, run=stage, generation=generation,
                                 start=f"{base}/{start}.json", finish=None, gap="no recorded invocation"))
        launches[1].update(brief=f"{base}/brief.md", briefSha256=digest(b"original"))
        tree = mock.Mock()
        for files, status in (({}, "incomplete"), ({phase_costs.ROSTER: b"partial"}, "incomplete"),
                              ({phase_costs.ROSTER: b"other", phase_costs.COSTS: b"other"}, "different")):
            tree.read_many.return_value = files
            costs, pins = phase_costs.read(tree, {})
            self.assertFalse(costs)
            self.assertEqual(pins["costsSha256"], digest(b"other") if phase_costs.COSTS in files else None)
            evidence = dict(schema="factory-proof-inputs/v1", revision=FIRST, historySha256=digest(b"jobs"),
                            questionEvidenceSha256=digest(b"questions"), jobs=[dict(id="j", scope=None, gap=None)],
                            jobsTotal=1, questions=[], questionsTotal=0, launches=launches, **pins)
            result = proof_fork.review(evidence, stage="setup", generation=generation,
                                       replacementBriefSha256=digest(b"edited"))
            self.assertEqual(result["summary"]["counts"], dict(unknown=1, fresh=1))
            self.assertIn(status, result["summary"]["costs"]["gap"])
            self.assertNotIn("reportedCents", result["summary"]["costs"])
            with self.assertRaisesRegex(ValueError, "charge without"):
                proof_fork.review(dict(evidence, launches=[dict(launches[0], cost={}), launches[1]]))
        self.assertIsNone(proof_fork.study_gap(proof_fork.STUDY))
        with self.assertRaisesRegex(ValueError, "missing transfer"):
            proof_fork.study_gap({})
        with self.assertRaises(ValueError):
            proof_fork.study_gap(dict(proof_fork.STUDY, costsSha256=False))
