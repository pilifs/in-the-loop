"""The XXH32 stripe-stream correspondence on its collected records: what binds, and what each changed premise is told.

The records are the registered jobs' own, read through their collectors. The release archives are not
read here: the test of `stripe_classes` builds its own archive, and the other tests take a record's
classes as verified.
"""
import contextlib
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import project_lean

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/python"))
import lean_application as app  # noqa: E402

CASES = {"codec": "stripe-boundary-codec", "lz4": "stripe-boundary-lz4-warm"}


def archive(path, sha256):
    """The release archive by its registered name. No test here opens it."""
    return Path(Path(path).name)


def registration(family):
    case, = ROOT.glob(f"verification/projects/*/*/releases/*/assessments/{CASES[family]}")
    return case, project_lean.load(case / "plan.json")["route"]["lean"]


class StripeStream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sides = {}
        for family in CASES:
            _, reg = registration(family)
            cls.recipe = project_lean.load(ROOT / reg["recipe"])
            for side in reg["sides"].values():
                cls.sides[side["binding"]] = side
        cls.registered = project_lean.load(ROOT / app.STRIPE / "stripe.json")

    def records(self, side):
        return {arm: app.stripe_arm(ROOT, self.registered, side, arm) for arm in side["receipts"]}

    def bind(self, side, records=None):
        """The binder on a side. A record's archive classes are taken as verified: `stripe_classes` has its own test."""
        def classes(jar, bound, found):
            return {name: row["sha256"] for record in found for name, row in record["classes"].items()
                    if row["origin"].endswith(".jar")}
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(app, "resolve_jar", side_effect=archive))
            stack.enter_context(patch.object(app, "stripe_classes", side_effect=classes))
            if records is not None:
                stack.enter_context(patch.object(app, "stripe_arm", side_effect=lambda root, reg, s, arm: records[arm]))
            return app.stripe_stream_binding(ROOT, side, self.recipe)

    def test_each_release_binds_to_the_collected_record_of_every_registered_arm(self):
        expected = {"codec-1.13": ({"1": 196608, "-3": 65536}, 32768, "lengthValue"),
                    "codec-1.14": ({"1": 262144}, None, "laneValue"),
                    "lz4-1.7.1": ({"1": 262144}, None, "totalValue"),
                    "lz4-1.8.0": ({"1": 262144}, None, "totalValue")}
        self.assertEqual(set(self.sides), set(expected))
        for name, (results, first, read) in expected.items():
            side = self.sides[name]
            evidence = self.bind(side)
            self.assertEqual((evidence["results"], (evidence["firstRefutation"] or {}).get("selector"), evidence["read"]),
                             (results, first, read), name)
            self.assertEqual((evidence["jarSha256"], evidence["member"], evidence["domain"]),
                             (side["jarSha256"], side["member"], side["domain"]))
            self.assertEqual(evidence["originalJvm"]["failures"], 262144 - results["1"])
            self.assertNotIn("correspondenceBlocker", evidence)
            self.assertLessEqual({"StripeWords." + r for r in evidence["rewrites"]},
                                 {d["name"] for d in self.recipe["declarations"]})
            if name.startswith("lz4"):
                warm = evidence["warmPremise"]
                self.assertEqual([p["outcome"] for p in warm["paths"]], ["returns"])
                self.assertEqual(warm["coldUnderEnvironment"]["results"], {"1": 262144})
                self.assertIn("throwing-self-check", evidence["controls"])
            else:
                self.assertIsNone(evidence["warmPremise"])
                self.assertIn("signed-widening", evidence["controls"])

    def test_a_changed_premise_is_refused_and_says_which(self):
        def moved(records, side):
            results = records["transition"]["cover"]["results"]
            results["1"] -= 1
            results["-3"] = results.get("-3", 0) + 1

        changes = {
            "another revision": (lambda r, s: s.update(revision="0" * 40), "differs from its registered binding"),
            "another read": (lambda r, s: s.update(read="value"), "differs from its registered binding"),
            "another archive": (lambda r, s: s.update(jarSha256="0" * 64), "release, archive or caller differs"),
            "another caller": (lambda r, s: [x["bound"]["caller"].update({"streams/Partitions.class": "0" * 64})
                                             for x in r.values()], "release, archive or caller differs"),
            "a relation that stopped": (lambda r, s: r["transition"]["relation"].update(
                status="open", firstBlocker="update(live 1, length 15, offset 0)"), r"update\(live 1, length 15"),
            "one selector with another result": (moved, "selector cover differs from the registered prediction"),
            "a guard that let a selector in": (lambda r, s: r["transition"]["outsideGuard"].update({"-1": 1}),
                                               "guard or the false statement"),
            "a false statement that held": (lambda r, s: r["transition"]["falseAssertion"].update(status="established"),
                                            "guard or the false statement"),
            "a rewrite the model does not state": (lambda r, s: r["transition"]["cover"]["rewrites"].update(made_up=1),
                                                   "not a proposition of the model"),
            "a control that passed unnoticed": (lambda r, s: r["controls"]["controls"]["stale-reset"].update(noticed=False),
                                                "control not noticed: stale-reset"),
            "a changed copy the receipt would cover": (
                lambda r, s: r["controls"]["controls"]["swapped-helper"].update(bindingRefused=False), "control not noticed"),
            "a JVM that counted otherwise": (lambda r, s: r["controls"]["controls"]["released"]["jvm"].update(failures=7),
                                             "control not noticed: the released archive"),
            "an arm left out": (lambda r, s: s["receipts"].pop("controls"), "name the collected record of each"),
        }
        only = {
            "lz4": {
                "a first call that threw": (lambda r, s: r["transition"]["cover"]["premise"].update(
                    paths=[{"outcome": "throws", "class": "java/lang/AssertionError", "site": None}]),
                    "warm premise was not derived as registered"),
                "another environment": (lambda r, s: r["transition"]["cover"]["premise"]["environment"].pop(),
                                        "warm premise was not derived as registered"),
                "a JVM whose classes differ": (lambda r, s: r["prologue"]["applicationLoader"].update(
                    mismatch="receiver: the JVM holds another class"), "differs from the derived premise"),
                "another loader not told apart": (lambda r, s: r["prologue"]["otherLoader"].update(mismatch=None),
                                                  "differs from the derived premise"),
                "a stale release record not told apart": (lambda r, s: r["prologue"]["staleRecord"].update(mismatch=None),
                                                          "differs from the derived premise"),
                "a prologue observation that stayed open": (lambda r, s: r["prologue"]["observation"].update(status="open"),
                                                            "differs from the derived premise"),
            },
            "codec": {
                "another JVM witness": (lambda r, s: s["witness"].update(sha256="0" * 64), "witness.json"),
                "a boundary value the claim does not state": (
                    lambda r, s: s.update(boundary={"32768": ["f4379fd5", "00000000"]}), "selector"),
            },
        }
        for name in ("codec-1.13", "lz4-1.8.0"):
            side = self.sides[name]
            records = self.records(side)
            self.bind(side, copy.deepcopy(records))
            for label, (change, reason) in {**changes, **only[name.split("-")[0]]}.items():
                changed, other = copy.deepcopy(records), copy.deepcopy(side)
                change(changed, other)
                with self.subTest(binding=name, change=label), self.assertRaisesRegex((ValueError, KeyError), reason):
                    self.bind(other, changed)

    def test_a_collected_record_is_held_to_its_job_digests_registration_and_envelope(self):
        side = self.sides["codec-1.14"]
        record = app.stripe_arm(ROOT, self.registered, side, "transition")
        self.assertEqual((record["binding"], record["arm"], record["job"]),
                         ("codec-1.14", "transition", side["receipts"]["transition"]["job"]))
        for key in ("receiptSha256", "attemptSha256"):
            other = copy.deepcopy(side)
            other["receipts"]["transition"][key] = "0" * 64
            with self.assertRaisesRegex(ValueError, "recover the passed offline collector"):
                app.stripe_arm(ROOT, self.registered, other, "transition")
        for key in ("registrationSha256", "workerSha256"):
            with self.assertRaisesRegex(ValueError, "another registration, worker or job"):
                app.stripe_arm(ROOT, self.registered, {**side, key: "0" * 64}, "transition")

        def collector(change):
            """A stand-in collector whose record is the real one, changed, with digests that agree."""
            changed = copy.deepcopy(record)
            change(changed)
            raw = json.dumps(changed).encode()
            real = app.JobOutput(ROOT, record["job"])
            reader = type("Reader", (), {"raw": real.raw, "receipt": real.receipt, "output": lambda self, name: raw})()
            ref = {**side["receipts"]["transition"], "attemptSha256": hashlib.sha256(raw).hexdigest()}
            return reader, {**side, "receipts": {**side["receipts"], "transition": ref}}

        for label, change, reason in (
                ("over the time", lambda r: r["cost"].update(elapsedSeconds=600.5), "left the registered envelope"),
                ("over the memory", lambda r: r["cost"].update(peakRssBytes=4 * 2 ** 30 + 1), "left the registered envelope"),
                ("on two CPUs", lambda r: r["envelope"].update(pinnedCpus=2), "left the registered envelope"),
                ("an error the worker kept", lambda r: r.update(error="ValueError: stale setup"), "another registration"),
                ("another worker", lambda r: r.update(armSha256="0" * 64), "another registration")):
            reader, other = collector(change)
            with self.subTest(change=label), patch.object(app, "JobOutput", return_value=reader), \
                    self.assertRaisesRegex(ValueError, reason):
                app.stripe_arm(ROOT, self.registered, other, "transition")
        reader, other = collector(lambda r: None)
        with patch.object(app, "JobOutput", return_value=reader):
            self.assertEqual(app.stripe_arm(ROOT, self.registered, other, "transition"), record)

    def test_each_class_a_record_read_is_held_to_the_archive_or_the_registered_caller(self):
        body, other = b"\xca\xfe\xba\xbe released", b"\xca\xfe\xba\xbe changed"
        sha = lambda data: hashlib.sha256(data).hexdigest()
        bound = {"binding": "codec-1.14", "caller": {"streams/Partitions.class": "c" * 64}}
        record = {"classes": {"org/example/Stream": {"sha256": sha(body), "origin": "release.jar"},
                              "streams/Partitions": {"sha256": "c" * 64, "origin": "caller"},
                              "java/lang/Object": {"sha256": "d" * 64, "origin": "jdk:java.base"}}}
        with tempfile.TemporaryDirectory() as temp:
            jar = Path(temp) / "release.jar"
            with zipfile.ZipFile(jar, "w") as z:
                z.writestr("org/example/Stream.class", body)
            self.assertEqual(app.stripe_classes(jar, bound, [record]), {"org/example/Stream": sha(body)})
            for label, change, reason in (
                    ("other bytes under the name", lambda r: r["classes"]["org/example/Stream"].update(sha256=sha(other)),
                     "changed original class org/example/Stream"),
                    ("a class from another archive", lambda r: r["classes"]["org/example/Stream"].update(origin="other.jar"),
                     "changed original class org/example/Stream"),
                    ("another caller class", lambda r: r["classes"]["streams/Partitions"].update(sha256="e" * 64),
                     "another caller class")):
                changed = copy.deepcopy(record)
                change(changed)
                with self.subTest(change=label), self.assertRaisesRegex(ValueError, reason):
                    app.stripe_classes(jar, bound, [changed])

    def test_a_side_is_qualified_only_when_the_kernel_checked_every_registered_proposition(self):
        side = self.sides["codec-1.14"]
        checked = {"modelId": "m" * 64, "run": "completed", "firstBlocker": None,
                   "control": {"status": "false proposition rejected"},
                   "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}}
                                    for d in self.recipe["declarations"]]}

        def applied(model, other=side):
            with patch.object(app, "resolve_jar", side_effect=archive), \
                    patch.object(app, "stripe_classes", return_value={side["member"].split("#")[0]: "0" * 64}):
                return app.apply(ROOT, self.recipe, model, other)

        fact = applied(checked)
        self.assertEqual((fact["status"], fact["firstBlocker"], fact["correspondence"]),
                         ("qualified", None, "stripe-stream-transitions/v1"))
        self.assertEqual(fact["applicationId"], app.application_key(fact))
        native = copy.deepcopy(checked)
        native["declarations"][3].update(status="additional dependency", dependencies={"Lean.ofReduceBool": "native"})
        fact = applied(native)
        self.assertEqual(fact["status"], "open")
        self.assertIn(native["declarations"][3]["name"] + ": additional dependency", fact["firstBlocker"])
        fact = applied({**checked, "control": {"status": "accepted"}})
        self.assertEqual(fact["status"], "open")
        fact = applied(checked, {**side, "algorithm": "murmur3-x86-32"})
        self.assertEqual(fact["status"], "inapplicable")
        fact = applied(checked, {**side, "required": side["required"][:-1]})
        self.assertEqual((fact["status"], "required export set" in fact["firstBlocker"]), ("open", True))


class CollectedApplications(unittest.TestCase):
    """What the two kernel jobs wrote, as their collectors applied it beside each plan."""

    def test_both_kernel_jobs_qualified_both_sides_against_one_model(self):
        models = set()
        for family in CASES:
            case, reg = registration(family)
            recipe = project_lean.load(ROOT / reg["recipe"])
            batch = project_lean.load(ROOT / "verification/batches" / (CASES[family] + ".json"))
            job = batch["rows"]["first"]["history"][-1]["job"]
            model = project_lean.load(case / "runs" / job / "model.json")
            both = project_lean.load(case / "runs" / job / "applications.json")
            self.assertEqual((model["run"], model["control"]["status"], model["job"], both["job"]),
                             ("completed", "false proposition rejected", job, job))
            self.assertEqual([d["status"] for d in model["declarations"]], ["checked"] * 61)
            self.assertLessEqual({kind for d in model["declarations"] for kind in d["dependencies"].values()},
                                 {"foundational"})
            self.assertEqual(set(both["sides"]), {"parent", "fix"})
            for name, fact in both["sides"].items():
                side = reg["sides"][name]
                self.assertEqual((fact["status"], fact["firstBlocker"], fact["claim"]), ("qualified", None, side["claim"]))
                self.assertEqual(fact["applicationId"], app.application_key(fact))
                self.assertEqual(fact["modelId"], model["modelId"])
                project_lean.validate_qualification(fact, side, recipe, model)
            models.add(model["modelId"])
        self.assertEqual(len(models), 1, "both projects are bound to one model identity")

    def test_a_qualified_side_loses_its_qualification_with_any_premise_the_publisher_holds(self):
        case, reg = registration("codec")
        recipe = project_lean.load(ROOT / reg["recipe"])
        job = project_lean.load(ROOT / "verification/batches" / (CASES["codec"] + ".json"))["rows"]["first"]["history"][-1]["job"]
        model = project_lean.load(case / "runs" / job / "model.json")
        fact = project_lean.load(case / "runs" / job / "applications.json")["sides"]["fix"]
        side = reg["sides"]["fix"]
        for label, change in (
                ("another archive", lambda f, m: f["evidence"].update(jarSha256="0" * 64)),
                ("another member", lambda f, m: f["evidence"].update(member="XXHash32#update(I)V")),
                ("another domain", lambda f, m: f["evidence"].update(domain="every selector")),
                ("an open correspondence", lambda f, m: f["evidence"].update(correspondenceBlocker="open")),
                ("a proposition with another dependency", lambda f, m: m["declarations"][0].update(status="additional dependency")),
                ("a control that was accepted", lambda f, m: m["control"].update(status="accepted"))):
            changed, other = copy.deepcopy(fact), copy.deepcopy(model)
            change(changed, other)
            with self.subTest(change=label), self.assertRaisesRegex(project_lean.Problem, "qualification lost a premise"):
                project_lean.validate_qualification(changed, side, recipe, other)


if __name__ == "__main__":
    unittest.main()
