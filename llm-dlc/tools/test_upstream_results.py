"""How far a result is on its way to another project follows from its case. The text of a report comes from there too."""
import hashlib
import io
import json
import shutil
import unittest
from unittest import mock

import held_results
import judged_results as judged
import test_judged_results as sample
import upstream_results as upstream

PROGRAM = b"public class Lost { }"
SHOWN, RIGHT = {"exit": 0, "output": "9007199254740992"}, {"exit": 0, "output": "9007199254740993"}
RECORD = {"action": "draft-issue", "review": "reviewed", "interpretation": "breach", "revisit": "Ask again after the next release."}
ROW = {**sample.ROW, "confirmation": RECORD, "needsReview": False}
SHORT = {**sample.judgment("report", **sample.FULL), "program": "report/Lost.java", "shows": SHOWN["output"]}
EARLY = dict(standing={**sample.release("same")["standing"], "hasChange": False, "claims": {"q6": "as before the change"}})


def release(changes=(), **ran):
    return {**sample.release("same"), "artifact": "org.acme:widgets", "jars": {"org.acme:widgets:7.1.0": "ab", "org.dep:lib:2.0": "cd"}, "programs": {
        "report/Lost.java": {"sha256": hashlib.sha256(PROGRAM).hexdigest(), "release": SHOWN, "merge": SHOWN, **ran}}, **dict(changes)}


class Steps(unittest.TestCase):
    def step(self, row=(), judgment=SHORT, found=None, program=PROGRAM):
        return upstream.step({**ROW, **dict(row)}, judgment, found or release(), program)

    def test_a_result_goes_from_the_newest_release_over_a_judgment_and_a_program_to_the_user(self):
        nobody, unchecked, finished = {"confirmation": None, "needsReview": True}, {"of": "another job"}, {**SHORT, "seen": ROW["observedSha256"][:12]}
        for wanted, given in (("check", dict(row=nobody, judgment=None, found=unchecked)), ("judge", dict(row=nobody, judgment=None)),
                              ("check", dict(row=nobody, found=unchecked)), ("judge", dict(row=nobody, judgment={**SHORT, "outcome": "harmless"}, found=unchecked)),
                              ("land", dict(row=nobody, judgment=finished)), ("land", dict(row={"needsReview": True}, judgment=finished)),
                              ("judge", dict(row=nobody, judgment={**finished, "seen": "0" * 12})),
                              ("judge", dict(row={"needsReview": True})), ("program", dict(program=None)), ("program", dict(program=b"changed since")), ("file", {}),
                              ("told", dict(row={"choice": "reported", "decision": {"choices": [{"issue": "https://example.org/1"}]}})), ("done", dict(row={"choice": "declined"})),
                              ("done", dict(row={"confirmation": {**RECORD, "action": "archive"}})),
                              ("open", dict(row={"confirmation": {**RECORD, "action": "hold"}}, judgment=None))):
            self.assertEqual(self.step(**given)[0], wanted, given)
        self.assertEqual(self.step(found={"of": "another job"}, judgment={**SHORT, "release": "It was never published."})[0], "program", "why no release can say it")
        self.assertNotEqual(self.step(found=release({"of": "another job"}), judgment={**SHORT, "release": "Not available."})[0], "file")
        held = {"confirmation": {**RECORD, "interpretation": "ambiguous", "action": "hold"}}
        question = {**SHORT, "outcome": "ask"}
        self.assertEqual(self.step(row=held, judgment=question, found=unchecked)[0], "check")
        self.assertEqual(self.step(row=held, judgment=question)[0], "judge")
        self.assertEqual(self.step(row=held, judgment=None, found=unchecked)[0], "open")
        self.assertEqual(self.step(row=held, judgment={**question, "sameAs": "q1"}, found=unchecked)[0], "open")
        self.assertEqual(self.step(row={**held, "choice": "declined"}, judgment=question, found=unchecked)[0], "done")

    def test_a_program_has_to_show_it_where_it_happens(self):
        early = release(EARLY, release=RIGHT)
        self.assertEqual(self.step(found=early)[0], "file")
        early["programs"]["report/Lost.java"].pop("merge")
        self.assertEqual(self.step(found=early), ("program", upstream.GONE), "the release alone shows nothing before it has the change")
        self.assertEqual(self.step(found=release(release=RIGHT)), ("program", 'Its program does not print "9007199254740992"'), "the claim happens there")
        self.assertEqual(self.step(found=release({"programs": {}, "problem": "it has no release"}), judgment={**SHORT, "release": "Not published."}),
                         ("program", "The last check stopped: it has no release. Once that is solved: " + upstream.ASK["check"]))
        other = release({"of": "an older job", "problem": "another check"})
        self.assertEqual(self.step(found=other, judgment={**SHORT, "release": "Not published."}), ("program", upstream.ASK["check"]))
        self.assertIn("does not compile", self.step(found=release(release={"problem": "it does not compile: ';' expected"}))[1])
        unclear = release({"standing": {**EARLY["standing"], "comparable": False}})
        self.assertEqual((self.step(found=unclear)[0], judged.newest(ROW, unclear, SHORT)[0], judged.newest(ROW, unclear, {})[0]), ("file", "reproduced", "inconclusive"),
                         "the program can say so where the controls can't")
        for data in (None, b"changed since"):
            self.assertEqual(judged.newest(ROW, judged.current_output(SHORT, unclear, data), SHORT)[0], "inconclusive")
        self.assertEqual(self.step(found=release(release={**SHOWN, "exit": 1}))[0], "file", "an exception can be the defect")
        for broken in (None, [], {"output": SHOWN["output"]}, {**SHOWN, "problem": "no run"}, {**SHOWN, "output": [SHOWN["output"]]}):
            stage, reason = self.step(found=release(release=broken))
            self.assertEqual(stage, "program", broken)
            self.assertNotIn("/run-setup", reason)
        self.assertEqual(self.step(judgment={**SHORT, "shows": ["invalid"]})[0], "judge")


class Reports(unittest.TestCase):
    def written(self, found, **answers):
        return upstream.written(ROW, {**SHORT, **answers}, found, PROGRAM.decode(), "21.0.13.0+9-tem")

    def test_the_text_says_what_happens_where_and_who_promised_otherwise(self):
        text = self.written(release())
        for part in ("Seen with `org.acme:widgets:7.1.0` on JDK 21.0.13. It came with #7.", "```java\npublic class Lost { }\n```", "prints:\n\n```\n9007199254740992\n```",
                     "Expected: Counts every widget ([documentation](https://example.org/docs))."):
            self.assertIn(part, text)
        self.assertNotIn("Nobody has so many.", text, "what speaks against a report is for the user")
        early = self.written(release(EARLY, release=RIGHT), outcome="ask", promise="none: nobody says so")
        for part in ("Seen with a build of #7 (`bbbbbbbbbbbb`)", "does not have the change yet. With `org.acme:widgets:7.1.0` it prints:\n\n```\n9007199254740993", "Is this intended? Nobody has so many."):
            self.assertIn(part, early)
        self.assertNotIn("Expected:", early)
        changed = self.written(release({"standing": {**EARLY["standing"], "hasChange": None}}))
        self.assertNotIn("does not have the change yet", changed)
        self.assertIn("````\n```\n````", "\n".join(upstream.fenced("```")))

    def test_a_release_of_many_jars_is_named_by_the_one_it_is_about(self):
        many = {f"org.acme:{name}:7.1.0": "ab" for name in ("aop", "beans", "widgets", "zoo", "zoo:tests")}
        self.assertIn("Seen with `org.acme:widgets:7.1.0` and 3 more of its JARs on JDK", self.written(release({"jars": many})))
        cause = f"https://github.com/acme/widgets/blob/{'b' * 40}/zoo/src/main/java/Lion.java#L3"
        self.assertIn("Seen with `org.acme:zoo:7.1.0` and 3 more of its JARs on JDK", self.written(release({"jars": many}), cause=cause))
        two = {name: "ab" for name in ("org.acme:widgets:7.1.0", "org.acme:zoo:7.1.0", "org.other:lib:1.0")}
        self.assertIn("Seen with `org.acme:zoo:7.1.0` and `org.acme:widgets:7.1.0` on JDK", self.written(release({"jars": two}), cause=cause))

    def test_who_files_learns_whether_the_code_has_changed_meanwhile(self):
        cause, then = f"https://github.com/acme/widgets/blob/{'b' * 40}/Count.java#L3", ["int", "count;", "if(full)", "drop();", "}"]
        for today, said in ((["new;", *then], "is the same"), ([*then[:2], "while(full)", *then[3:]], "LOOK FIRST"), (OSError("no network"), "could not be looked up (no network)")):
            read = mock.Mock(side_effect=[then, today])
            with mock.patch.object(upstream, "page", read):
                self.assertIn(said, upstream.on_main(cause))
            self.assertEqual(read.call_args.args, ("acme/widgets/HEAD/Count.java",))
        self.assertEqual(upstream.on_main(None), "")
        block = "a\nb\nc\nd\ne\nf\ng"
        for anchor, old, new in (("1", "run();", "rerun();"), ("1", "run", "running"),
                                 ("1", 'return "a b";', 'return "ab";'), ("8", block, block),
                                 ("1-L7", block, block[:-1] + "h"), ("4", block + "\n" + block, block)):
            with mock.patch.object(upstream, "urlopen", side_effect=[io.BytesIO(data.encode()) for data in (old, new)]):
                self.assertIn("LOOK FIRST", upstream.on_main(cause[:-1] + anchor), anchor)

    def test_a_form_is_filled_in_where_the_project_has_one(self):
        cards = {"owners": {"acme": {"security": "https://acme.org/security"}}, "projects": {"acme/gears": {"reports": "https://jira.acme.org/GEARS"}}}
        widgets, gears = (upstream.card(cards, f"https://github.com/{name}/pull/7") for name in ("Acme/Widgets", "acme/gears"))
        self.assertEqual((gears["reports"], widgets["security"]), ("https://jira.acme.org/GEARS", "https://acme.org/security"))
        self.assertEqual(upstream.address(gears["reports"], "A title", "A text"), "https://jira.acme.org/GEARS")
        self.assertEqual(upstream.address(widgets["reports"], "A title", "A & B"), "https://github.com/Acme/Widgets/issues/new?title=A+title&body=A+%26+B")
        self.assertNotIn("body", upstream.address(widgets["reports"], "A title", "x" * upstream.LINK))


class ACheckout(sample.Published):
    """The made-up case of the judgments, judged with a program and checked on a release."""

    def test_a_case_without_a_java_caller_tells_its_steps(self):
        (self.root / upstream.release_check.CARDS).parent.mkdir(parents=True, exist_ok=True)
        (self.root / upstream.release_check.CARDS).write_text('{"projects": {}}')
        plan = json.loads((self.root / sample.CASE / "plan.json").read_text())
        self.write("plan.json", {**plan, "route": {"kind": "reviewed-evidence"}})
        told = {key: value for key, value in SHORT.items() if key not in ("program", "shows")}

        def judged_with(**more):
            self.write("judgments.json", {"schema": sample.judged.SCHEMA, "by": "a session", "on": "2026-12-23", "results": [{**told, **more}]})
            return self.judge()
        self.assertEqual(judged_with(release="Not run.")["needs"]["q6"], [sample.judged.STEPS])
        self.assertIn("q6", judged_with(release="Not run.", steps="Install it twice.", program="report/Lost.java", shows="lost")["needs"])
        self.assertEqual(len(judged_with(release="Not run.", steps="Install it twice.")["records"]), 1)
        original = json.loads((self.root / sample.CASE / "judgments.json").read_text())
        self.assertEqual(upstream.results(self.root)[0]["step"], "land")
        self.write("judgments.json", {**original, "by": ""})
        self.assertEqual(upstream.results(self.root)[0]["step"], "judge", "the writer needs an assessor")
        self.write("judgments.json", {**original, "results": [{**original["results"][0], "steps": ""}]})
        self.assertEqual(upstream.results(self.root)[0]["step"], "judge", "a mark alone cannot complete a judgment")
        self.write("judgments.json", original)
        self.assertEqual(sample.judged.recorded(self.root), {})
        ready, = upstream.results(self.root)
        text = upstream.report(self.root, ready)["text"]
        self.assertEqual(ready["step"], "file")
        self.assertIn("Seen with a build of #7 (`bbbbbbbbbbbb`)", text)
        self.assertIn("\n\nNot run.\n\nInstall it twice.\n\nExpected: Counts every widget", text)
        judged_steps = json.loads((self.root / sample.CASE / "judgments.json").read_text())
        judged_steps["results"][0]["steps"] = "Install it once."
        self.write("judgments.json", judged_steps)
        self.assertEqual(upstream.results(self.root)[0]["step"], "land", "other steps are another judgment")
        self.assertEqual(len(judged_with(release="Not run.", steps="Use <one/> in the build.")["records"]), 1)
        self.assertEqual(sample.judged.recorded(self.root), {})
        self.assertEqual(upstream.results(self.root)[0]["step"], "file")
        judged_steps["results"][0]["steps"] = "Use <two/> in the build."
        self.write("judgments.json", judged_steps)
        self.assertEqual(upstream.results(self.root)[0]["step"], "land", "the public summaries drop the tags")

    def test_the_strongest_result_comes_with_its_text_and_its_address(self):
        run = json.loads((self.root / sample.CASE / "review.json").read_text())["findings"][0]["evidence"]["fix"].split("/")[1]
        (self.root / upstream.release_check.CARDS).parent.mkdir(parents=True, exist_ok=True)
        (self.root / upstream.release_check.CARDS).write_text('{"projects": {}}')
        (self.root / sample.CASE / "report").mkdir()
        (self.root / sample.CASE / "report/Lost.java").write_bytes(PROGRAM)
        self.write(f"runs/{run}/runtime.json", {"jdk": "17.0.16-tem"})
        self.write("judgments.json", {"schema": sample.judged.SCHEMA, "by": "a session", "on": "2026-12-23", "results": [SHORT]})
        first, = upstream.results(self.root)
        self.assertEqual((first["step"], first["outcome"], first["alike"]), ("check", "report", 0))
        self.assertEqual(upstream.cases_of(self.root, ["Acme/widgets", "verification/projects/other", sample.CASE]), [sample.CASE, "verification/projects/other"])
        with self.assertRaisesRegex(ValueError, "no result of acme/gears"):
            upstream.cases_of(self.root, ["acme/gears"])
        answer = self.judge()
        self.assertEqual((answer["records"], upstream.left(self.root, answer)), ([], []), "nothing is worth telling before a release has run")
        self.write("runs/check/release.json", release({"of": run}, sha256="another program"))
        self.assertEqual(upstream.left(self.root, self.judge()), [f"  q6 is to show with a program. python3 factory result check {sample.CASE}"])
        unclear = {"of": run, "standing": {**EARLY["standing"], "comparable": False}}
        self.write("runs/check/release.json", release(unclear, sha256="another program"))
        self.assertEqual(self.judge()["records"], [], "a different program cannot substitute for the controls")
        self.write("runs/check/release.json", release(unclear))
        self.assertEqual(len(self.judge()["records"]), 1)
        self.write("runs/check/release.json", release({"of": run}))
        self.assertEqual(upstream.left(self.root, self.judge()), [])
        with mock.patch.object(upstream.review_candidates, "document", wraps=upstream.review_candidates.document) as read:
            self.assertEqual(sample.judged.recorded(self.root), {})
        self.assertEqual(read.call_count, 3, "for the list of results, for all judgments together, and to write them")
        ready, = upstream.results(self.root)
        said = upstream.report(self.root, ready)
        self.assertEqual((ready["step"], ready["title"], said["against"], said["wants"]), ("file", "A widget goes missing", "Nobody has so many.", None))
        self.assertTrue(said["to"].startswith("https://github.com/acme/widgets/issues/new?title=A+widget+goes+missing&body="))
        self.assertEqual(upstream.by_project([first, ready]), [("acme/widgets", {"check": 1})])
        with mock.patch.object(upstream, "withheld", return_value={sample.CASE}):
            self.assertEqual(upstream.results(self.root), [])
            with self.assertRaises(upstream.Problem):
                upstream.report(self.root, ready)
        before = self.root / sample.CASE / "report/Lost.java"
        before.write_bytes(b"changed since it ran")
        with self.assertRaises(upstream.Problem):
            upstream.report(self.root, ready)
        before.write_bytes(PROGRAM)
        file = self.root / sample.CASE / "judgments.json"
        doc = json.loads(file.read_bytes())
        doc["results"][0]["shows"] = SHOWN["output"][:3]
        file.write_text(json.dumps(doc))
        self.assertEqual(upstream.results(self.root)[0]["step"], "land", "a weaker sign is a different judgment")
        doc["results"][0]["shows"] = SHOWN["output"]
        doc["results"][0]["why"] = "Different from the recorded judgment"
        file.write_text(json.dumps(doc))
        self.assertEqual(upstream.results(self.root)[0]["step"], "land")
        file.write_text("{")
        self.assertEqual(upstream.results(self.root)[0]["step"], "judge")

    def test_a_noticed_thing_needs_no_claim_and_no_landing_and_goes_with_its_case_or_alone(self):
        (self.root / upstream.release_check.CARDS).parent.mkdir(parents=True, exist_ok=True)
        (self.root / upstream.release_check.CARDS).write_text('{"projects": {}}')
        thing = {"name": "small", **{key: value for key, value in SHORT.items() if key != "claim"}}
        self.write("plan.json", {**json.loads((self.root / sample.CASE / "plan.json").read_text()), "url": "https://github.com/acme/widgets/pull/7", "revisions": {"fix": "b" * 40}})
        alone, run = "verification/noticed/acme/widgets", {"release": "7.1.0", "standing": judged.release_check.standing([], {}, {}), "jdk": "21.0.13-tem"}
        about = {"jdk": run["jdk"], "jars": ["org.acme:widgets"]}

        def beside(case, **changes):
            (self.root / case / "report").mkdir(parents=True, exist_ok=True)
            (self.root / case / "report/Lost.java").write_bytes(PROGRAM)
            item = {key: value for key, value in {**thing, "url": "https://github.com/acme/widgets/pull/9", **changes}.items() if value is not None}
            document = {"schema": judged.SCHEMA, "noticed": [item]}
            if case == alone:
                document["about"] = about
            (self.root / case / "judgments.json").write_text(json.dumps(document))
            answer = judged.judge(self.root, case, by="a session", on="2026-12-24")
            row, = [row for row in upstream.results(self.root) if row["claim"] == "small"]
            return answer["needs"].get("small"), row
        for case in (sample.CASE, alone):
            wanted = [judged.ASK_RELEASE.format(case)]
            self.assertEqual([(needs, row["step"]) for needs, row in [beside(case)]], [(wanted, "check")])
            self.assertEqual(upstream.cases_of(self.root, ["acme/widgets"]).count(case), 1)
            for missing, changes in (("attack", {"attack": None}), ("program", {"program": None, "shows": None}), ("url", {"url": "https://example.org/9"}), ("told", {"told": "yes"})):
                needs, row = beside(case, **changes)
                self.assertTrue(row["step"] == "judge" and (held_results.ASK if missing == "attack" else f'"{missing}"') in " ".join(needs), (missing, needs))
            (self.root / case / "runs/check").mkdir(parents=True)
            for printed, step in ((RIGHT, "judge"), (SHOWN, "file")):
                extra = {"about": about} if case == alone else {}
                (self.root / case / "runs/check/release.json").write_text(json.dumps(release({**run, "of": "-", **extra}, release=printed)))
                self.assertEqual(beside(case)[1]["step"], step)
            needs, row = beside(case, origin="pre-existing")
            text = upstream.report(self.root, row)["text"]
            missing, orphan = beside(case, cause=None, sameAs="not-here")
            self.assertEqual(orphan["step"], "judge")
            self.assertIn('"sameAs"', " ".join(missing))
            beside(case, origin="pre-existing")
            self.assertIn("Seen with `org.acme:widgets:7.1.0` on JDK 21.0.13. It was the same before #9, where I noticed it.", text)
            self.assertIn(judged.told(judged.judge(self.root, case, by="", on=""))[0], "small: noticed, external: A widget goes missing")
            with mock.patch.object(upstream, "withheld", return_value={case}):
                self.assertNotIn(case, [row["case"] for row in upstream.results(self.root)])
            self.assertEqual([beside(case, told=told)[1]["step"] for told in ("https://github.com/acme/widgets/issues/10", "no: they say so on the page")], ["told", "done"])
            if case == alone:
                ready = beside(case)[1]
                self.assertEqual(beside(case, url="https://github.com/acme/other/issues/5")[1]["step"], "judge")
                self.assertEqual(beside(case, url=None)[1]["step"], "judge")
                about["jars"] = ["org.acme:changed"]
                self.assertEqual(beside(case)[1]["step"], "check")
                with self.assertRaises(upstream.Problem):
                    upstream.report(self.root, ready)
            shutil.rmtree(self.root / case / "runs")
            (self.root / case / "judgments.json").unlink()

    def test_things_with_one_cause_are_one_line_from_the_start(self):
        (self.root / upstream.release_check.CARDS).parent.mkdir(parents=True, exist_ok=True)
        (self.root / upstream.release_check.CARDS).write_text('{"projects": {}}')
        folder = self.root / "verification/noticed/acme/widgets"
        folder.mkdir(parents=True)

        def shown(**causes):
            things = [{"name": name, "outcome": "report", **({"sameAs": cause} if cause else {})} for name, cause in causes.items()]
            (folder / "judgments.json").write_text(json.dumps({"schema": judged.SCHEMA, "noticed": things}))
            return {row["claim"]: row["alike"] for row in upstream.results(self.root) if row["id"].startswith("NT-")}
        self.assertEqual(shown(first=None, second="first", third="first"), {"first": 2})
        self.assertEqual(shown(first=None, second="unknown"), {"first": 0, "second": 0})
        self.assertEqual(shown(first="second", second="first"), {"first": 0, "second": 0}, "nobody disappears behind a circle")

        beside = upstream.beside

        def previously_grouped(root, holds):
            first, second = beside(root, holds)
            return [first, {**second, "of": first["id"]}]

        with mock.patch.object(upstream, "beside", previously_grouped):
            self.assertEqual(shown(first="second", second=None), {"second": 1}, "a change of primary cannot hide both")
            self.assertEqual(shown(first=None, second=None), {"first": 0, "second": 0})

    def test_a_case_without_a_public_comparison_needs_review_and_a_link_cannot_supply_a_program(self):
        self.write("plan.json", {"claims": self.claims})
        (self.root / upstream.release_check.CARDS).write_text('{"projects": {}}')
        row, = upstream.results(self.root)
        self.assertEqual(row["step"], "judge")
        self.assertNotIn("result check", row["needs"])
        self.assertNotIn("result check", "\n".join(sample.judged.told(self.judge())))
        self.write("judgments.json", {"schema": sample.judged.SCHEMA, "results": [SHORT]})
        self.assertIn("no public caller", self.judge()["needs"]["q6"][0])
        with self.assertRaisesRegex(ValueError, "no result"):
            upstream.cases_of(self.root, ["acme/widgets"])
        source = self.root / sample.CASE / "report/Lost.java"
        source.parent.mkdir()
        source.symlink_to(self.root / sample.CASE / "plan.json")
        for path in ("report/Lost.java", "../Other.java", str(source)):
            self.assertIsNone(upstream.release_check.program_path(self.root, sample.CASE, path))


if __name__ == "__main__":
    unittest.main()
