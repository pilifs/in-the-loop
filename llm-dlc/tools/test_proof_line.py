"""Admission, isolation and recovery of the Proof Workflow on one local host."""
import copy
import json
import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import brief_queue as queue
import proof_line as line
import trace_publication

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "lib/tools"))
sys.path.insert(0, str(ROOT / "verification/experiments/proof-assembly-line"))
import replay
import assembly_capacity as capacity
import assembly_records as records
import immutable


class Admission(unittest.TestCase):
    def test_generation_share_follows_the_pinned_repository_across_case_moves(self):
        policy = line.configured({"projectShare": 1})
        # A setup in repo1 occupies its share. The older waiting PR is in that same repository.
        for prefix in ("", "loops/java-verification/", "loops/java-formal-verification/"):
            rows = [dict(case=f"{prefix}verification/projects/org/{repo}/{i}/pair", name=repo,
                         age=i, stage="setup" if i == 1 else "generate", active=i == 1)
                    for i, repo in enumerate(("repo1", "repo1", "repo2"), 1)]
            self.assertEqual(line.choose(rows, policy, {})[0]["name"], "repo2")

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        entries = []
        for i, repo in enumerate(("Repo1", "repo1", "repo2"), 1):
            case = f"relocated/cases/{i}"
            (root / case).mkdir(parents=True)
            (root / case / "comparison.json").write_text(json.dumps({"url": f"https://github.com/Org/{repo}/pull/{i}"}))
            entries.append(dict(project=case, name=repo, done=[], runs={"setup": "running"} if i == 1 else {}))
        work, _ = line.snapshot(root, entries, lambda *_: "running",
                                lambda entry: ["setup-land" if entry["runs"] else "generate-start"],
                                lambda entry: entry, lambda: "")
        self.assertEqual([r["projectId"] for r in work], ["org/repo1", "org/repo1", "org/repo2"])
        self.assertEqual(line.choose(work, policy, {})[0]["name"], "repo2")

    def test_polling_a_held_queue_does_not_move_the_generation_watermark(self):
        policy = line.configured({"high": 2, "low": 0})
        rows = [dict(case=f"verification/projects/org/repo{i}/1/pair", name=f"repo{i}", age=i,
                     stage="setup" if i < 3 else "generate", active=i < 3) for i in (1, 2, 3)]
        # During a hold the depth reaches the high watermark, then falls between the two watermarks.
        ledger = {}
        self.assertEqual(line.choose(rows, policy, ledger, held=True), (None, "queue held"))
        self.assertEqual(ledger, {})
        self.assertEqual(line.choose(rows[1:], policy, ledger)[0]["name"], "repo3")
        # Likewise an empty poll cannot release an existing pause.
        line.choose(rows, policy, ledger)
        self.assertTrue(ledger["paused"])
        line.choose([], policy, ledger, held=True)
        self.assertIsNone(line.choose(rows[1:], policy, ledger)[0])

    def test_fixed_budget_has_the_same_three_results_and_one_case_drains_alone(self):
        result = replay.compare(replay.fixture(), "ticks")
        serial, pipeline = result["serial"], result["pipeline"]
        self.assertEqual((serial["elapsed"],pipeline["elapsed"],pipeline["peakControllers"]), (30,20,3))
        self.assertEqual((pipeline["idleDomainNoInput"],pipeline["summedService"]),(5,30))
        self.assertEqual([c["evidence"] for c in serial["cases"]],[c["evidence"] for c in pipeline["cases"]])
        self.assertEqual(replay.compare(replay.fixture()[:1], "ticks")["pipeline"]["elapsed"],10)

    def test_controller_handoffs_overlap_and_duplicate_finish_does_not_start_another_run(self):
        from types import SimpleNamespace
        from contextlib import nullcontext
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        policy = line.configured({})
        data = {"defaults": {}, "entries": [], "assembly": policy, "lastSession": "product-session"}
        clock, ends, starts, finished = [0], {}, [], []
        def entry(case, name, generation):
            path = root / case
            path.mkdir(parents=True, exist_ok=True)
            pair = {"url": "https://github.com/p/q/pull/"+name[0], "before":"a","after":"b"}
            (path/"comparison.json").write_text(json.dumps(pair))
            copy = case + "/brief.md"
            (root/copy).write_text("| A.1 Intent | input | changed | caller |\n| A.2 Control | other | unchanged | arithmetic |\n")
            return dict(name=name,project=case,copy=copy,brief=copy if generation else None,source=copy,state="queued",done=[],runs={},
                        settings={"generate":"model" if generation else "none"})
        for i in range(3):
            data["entries"].append(entry(f"verification/projects/p/repo{i}/{i}/pins", str(i), True))
        def step(root, data, e, cfg, due, done):
            if due.endswith("-start"):
                stage=due.split("-")[0]
                run=e["name"] if stage=="domain" else e["name"]+"-"+stage
                e["runs"][stage]=run
                e["state"]=stage
                ends[run]=(clock[0]+{"generate":2,"setup":3,"domain":5}[stage],e["generation"])
                starts.append((clock[0],run,cfg["workspace"]))
                return {"started":run}
            if due=="brief":
                child=entry(e["project"], e["name"]+"-brief",False)
                child["generatedBy"]=e["name"]
                queue.placed(data["entries"],child,"after",e["name"])
                e["queued"]=child["name"]
            if due=="notes":
                folder=root/e["project"]
                pair=json.loads((folder/"comparison.json").read_bytes())
                (folder/"lock").write_bytes(b"pins")
                bound={"url":pair["url"],"revisions":{"parent":"a","fix":"b"},"lock":str((folder/"lock").relative_to(root)),
                       "lockSha256":immutable.digest(b"pins"),"tasks":[{"jobStatus":"passed","receiptKey":"key","jobReceiptSha256":"receipt"}]}
                (folder/"handoff.json").write_text(json.dumps(bound))
        api=SimpleNamespace(step=step, effective=queue.effective,steps_of=queue.steps_of,
             run_state=lambda root,run:"running" if run in ends and ends[run][0]>clock[0] else "stopped",
             Problem=queue.Problem,now=lambda: str(clock[0]),commit=lambda *a:None)
        budget=SimpleNamespace(reserve=lambda *a:None,release=lambda *a:None,worker=lambda *a:nullcontext())
        line.admit(root,data,api,budget,tools="tool")
        handed = []
        while ends:
            clock[0]=min(v[0] for v in ends.values())
            for run,(_,token) in list((k,v) for k,v in ends.items() if v[0]==clock[0]):
                if not handed:
                    # A landing that changed the queue's own code ends the dispatch there, with the landing recorded
                    # and no step after it taken (brief_queue.py then hands over to that code). Asked again, as the
                    # landed code asks, it goes on from the queue as it is, and the whole run ends as it would have.
                    api.code_landed = lambda: True
                    handed.append(line.admit(root,data,api,budget,tools="tool",acknowledge=(run,token)))
                    del api.code_landed
                    self.assertEqual((handed[0]["codeLanded"],handed[0]["steps"],handed[0]["startedRuns"]),
                                     (True,[run.removesuffix("-generate")+" generate-land"],[]))
                    self.assertNotIn("codeLanded", line.admit(root,data,api,budget,tools="tool"))
                else:
                    line.admit(root,data,api,budget,tools="tool",acknowledge=(run,token))
                del ends[run]
                self.assertEqual(line.admit(root,data,api,budget,tools="tool",acknowledge=(run,token))["alreadyFinished"],run)
                finished.append(run)
        self.assertEqual(clock[0],20)
        self.assertEqual(len(starts),9)
        self.assertEqual(len({ws for _,_,ws in starts}),3)
        self.assertEqual(data["lastSession"],"product-session")

    def test_recovered_launch_keeps_the_first_invocation_without_copying_queue_texts(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        entry = dict(name="example", project="verification/projects/p/repo/1/pins", generation="a"*64,
                     toolRevision="b"*40)
        settings = dict(setupClient="claude", setup="claude-opus-5-6", setupEffort="high", setupFirst="private")
        ran = queue.ran_with(entry, settings, settings, {}, "setup")
        out = dict(started="run", model=settings["setup"], ranWith=ran)
        choice = line.launch_choice(entry, "setup", "run", settings, out, "c"*64)
        self.assertEqual(choice["selectedInvocation"], dict(client="claude", model=settings["setup"], effort="high"))
        self.assertIsNone(line.launch_choice(entry, "setup", "run", settings, {}, "c"*64))
        self.assertIsNone(line.launch_choice(entry, "setup", "run", dict(settings, setupEffort="low"), out, "c"*64))
        name = line.event(root, entry, "start", "setup", "run", launchChoice=choice)
        original = (root/name).read_bytes()
        self.assertNotIn(b"private", original)
        self.assertNotIn(b"setupFirst", original)
        line.event(root, entry, "start", "setup", "run")
        self.assertEqual((root/name).read_bytes(), original)
        with self.assertRaisesRegex(ValueError, "different bytes"):
            line.event(root, entry, "start", "setup", "run", briefSha256="d"*64)

    def test_an_entry_awaiting_the_run_that_submitted_it_is_passed_over_and_never_charged(self):
        """A `prove` from inside a run names the run on the entry (brief_queue.generator_wait): while that run has not
        landed, the dispatcher starts nothing for the entry and goes on to what else is eligible."""
        from types import SimpleNamespace
        from contextlib import nullcontext
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        data = {"defaults": {}, "entries": [], "assembly": line.configured({"generate": 2})}
        for i, name in enumerate(("awaited", "free")):
            case = f"verification/projects/p/repo{i}/{i}/pins"
            (root / case).mkdir(parents=True)
            (root / case / "comparison.json").write_text(json.dumps({"url": f"https://github.com/p/repo{i}/pull/{i}", "before": "a", "after": "b"}))
            data["entries"].append(dict(name=name, project=case, copy=case + "/brief.md", brief=case + "/brief.md", source=case, state="queued",
                                        done=[], runs={}, added=str(i), settings={"generate": "model"}))
        awaited, starts = {"awaited"}, []
        def step(root, data, e, cfg, due, done):
            starts.append((e["name"], due))
            e["runs"]["generate"], e["state"] = e["name"] + "-generate", "generate"
            return {"started": e["runs"]["generate"]}
        api = SimpleNamespace(step=step, effective=queue.effective, steps_of=queue.steps_of, run_state=lambda root, run: "running",
                              Problem=queue.Problem, now=lambda: "now", commit=lambda *a: None,
                              generator_wait=lambda root, e: "awaiting the landing of run author, which submitted it" if e["name"] in awaited else None)
        budget = SimpleNamespace(reserve=lambda *a: None, release=lambda *a: None, worker=lambda *a: nullcontext())
        report = line.admit(root, data, api, budget, tools="tool")
        self.assertEqual(starts, [("free", "generate-start")], "the entry behind it keeps its turn")
        self.assertIn("awaiting the landing of run author", report["blocked"]["awaited"])
        first = data["entries"][0]
        self.assertEqual((first["state"], first["runs"], first["done"]), ("queued", {}, []))
        self.assertEqual((list(data["assemblyLedger"]["charges"]), data["assemblyLedger"]["starts"]), (["free-generate"], 1))
        self.assertFalse((root / first["project"] / "assembly").exists(), "no event of a start for it")
        awaited.clear()  # the run has landed, with no reported review for it: an ordinary entry again
        line.admit(root, data, api, budget, tools="tool")
        self.assertEqual(starts[-1], ("awaited", "generate-start"))

    def test_admission_stops_as_soon_as_a_running_phases_turns_report_more_than_the_cap_allows(self):
        """Until 2026-12-04 every phase was charged a flat `phaseCents` (500) against the cap, whatever its turns
        cost, and what it really cost was read only when it landed, and only from cycles the watcher had been asked
        about (a one-cycle phase has none). A phase now counts for what its turns have reported, while it still runs."""
        from types import SimpleNamespace
        from contextlib import nullcontext
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        flat = {"generateReserveCents": 0, "setupReserveCents": 0, "domainReserveCents": 0}  # every stage reserves phaseCents
        data = {"defaults": {}, "entries": [], "assembly": line.configured({"generate": 3, "phaseCents": 500, "maxSpendCents": 10000, **flat})}
        def add(i, name):
            case = f"verification/projects/p/repo{i}/{i}/pins"
            (root / case).mkdir(parents=True)
            (root / case / "comparison.json").write_text(json.dumps({"url": f"https://github.com/p/repo{i}/pull/{i}", "before": "a", "after": "b"}))
            data["entries"].append(dict(name=name, project=case, copy=case + "/brief.md", brief=case + "/brief.md", source=case, state="queued",
                                        done=[], runs={}, added=str(i), settings={"generate": "model"}))
        starts, reported = [], {}
        def step(root, data, e, cfg, due, done):
            starts.append(e["name"])
            e["runs"]["generate"], e["state"] = e["name"] + "-generate", "generate"
            return {"started": e["runs"]["generate"]}
        api = SimpleNamespace(step=step, effective=queue.effective, steps_of=queue.steps_of, run_state=lambda root, run: "running",
                              Problem=queue.Problem, now=lambda: "now", commit=lambda *a: None)
        budget = SimpleNamespace(reserve=lambda *a: None, release=lambda *a: None, worker=lambda *a: nullcontext(),
                                 spent=lambda run: {"cents": reported[run], "turns": 1, "unknownTurns": 0} if run in reported else None)
        add(0, "a"), add(1, "b")
        first = line.admit(root, data, api, budget, tools="tool")
        self.assertEqual((starts, data["assemblyLedger"]["charges"]), (["a", "b"], {"a-generate": 500, "b-generate": 500}))
        self.assertEqual((first["spend"]["chargedCents"], first["spend"]["reportedCents"], first["spend"]["capCents"]), (1000, 0, 10000))
        reported["a-generate"] = 9600  # a's turn has ended and said what it cost; the phase has not landed
        add(2, "c")
        report = line.admit(root, data, api, budget, tools="tool")
        self.assertEqual(starts, ["a", "b"], "c is not started: a's real cost and the two reservations pass the cap")
        self.assertIn("configured model spend budget exhausted: 10100 of 10000 cents", report["next"])
        self.assertEqual(data["assemblyLedger"]["charges"], {"a-generate": 9600, "b-generate": 500})
        self.assertEqual((report["spend"]["chargedCents"], report["spend"]["reportedCents"], report["spend"]["reservedBeyondReportedCents"]),
                         (10100, 9600, 500))
        data["assembly"]["maxSpendCents"] = 20000  # a person raises the cap: the wave goes on
        line.admit(root, data, api, budget, tools="tool")
        self.assertEqual(starts, ["a", "b", "c"])

    def test_a_stand_in_wave_whose_phases_cost_more_than_their_reservation_stops_at_the_cap(self):
        """Three cases of three phases each, whose phases really cost $10, $15 and $60 where each reserves $5: at the
        flat charge all nine would start against a cap of $120 (nine times $5), for $255 of real spend. By what the
        turns report, the wave stops when the cap is reached, and says so."""
        from types import SimpleNamespace
        from contextlib import nullcontext
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cost = {"generate": 1000, "setup": 1500, "domain": 6000}
        flat = {"generateReserveCents": 0, "setupReserveCents": 0, "domainReserveCents": 0}
        data = {"defaults": {}, "entries": [], "assembly": line.configured({"phaseCents": 500, "maxSpendCents": 12000, **flat})}
        clock, ends, starts, ended = [0], {}, [], {}
        def entry(case, name, generation):
            path = root / case
            path.mkdir(parents=True, exist_ok=True)
            (path / "comparison.json").write_text(json.dumps({"url": "https://github.com/p/q/pull/" + name[0], "before": "a", "after": "b"}))
            copy = case + "/brief.md"
            (root / copy).write_text("| A.1 Intent | input | changed | caller |\n| A.2 Control | other | unchanged | arithmetic |\n")
            return dict(name=name, project=case, copy=copy, brief=copy if generation else None, source=copy, state="queued", done=[], runs={},
                        settings={"generate": "model" if generation else "none"})
        for i in range(3):
            data["entries"].append(entry(f"verification/projects/p/repo{i}/{i}/pins", str(i), True))
        def step(root, data, e, cfg, due, done):
            if due.endswith("-start"):
                stage = due.split("-")[0]
                run = e["name"] if stage == "domain" else e["name"] + "-" + stage
                e["runs"][stage], e["state"] = run, stage
                ends[run] = (clock[0] + {"generate": 2, "setup": 3, "domain": 5}[stage], e["generation"])
                starts.append((run, stage))
                return {"started": run}
            if due == "brief":
                child = entry(e["project"], e["name"] + "-brief", False)
                child["generatedBy"] = e["name"]
                queue.placed(data["entries"], child, "after", e["name"])
                e["queued"] = child["name"]
            if due == "notes":
                folder = root / e["project"]
                pair = json.loads((folder / "comparison.json").read_bytes())
                (folder / "lock").write_bytes(b"pins")
                bound = {"url": pair["url"], "revisions": {"parent": "a", "fix": "b"}, "lock": str((folder / "lock").relative_to(root)),
                         "lockSha256": immutable.digest(b"pins"), "tasks": [{"jobStatus": "passed", "receiptKey": "key", "jobReceiptSha256": "receipt"}]}
                (folder / "handoff.json").write_text(json.dumps(bound))
        api = SimpleNamespace(step=step, effective=queue.effective, steps_of=queue.steps_of,
                              run_state=lambda root, run: "running" if run in ends and ends[run][0] > clock[0] else "stopped",
                              Problem=queue.Problem, now=lambda: str(clock[0]), commit=lambda *a: None)
        # A phase's one turn reports its cost when it ends, which is before the watcher lands the phase.
        budget = SimpleNamespace(reserve=lambda *a: None, release=lambda *a: None, worker=lambda *a: nullcontext(),
                                 spent=lambda run: {"cents": cost[ended[run]], "turns": 1, "unknownTurns": 0} if run in ended else None)
        stage_of = lambda run: dict(starts)[run]
        report = line.admit(root, data, api, budget, tools="tool")
        peak = report["spend"]["chargedCents"]
        while ends:
            clock[0] = min(v[0] for v in ends.values())
            for run, (_, token) in [(k, v) for k, v in ends.items() if v[0] == clock[0]]:
                ended[run] = stage_of(run)
                report = line.admit(root, data, api, budget, tools="tool", acknowledge=(run, token))
                peak = max(peak, report["spend"]["chargedCents"])
                del ends[run]
        ledger = data["assemblyLedger"]
        real = sum(cost[stage] for _, stage in starts)
        self.assertLess(len(starts), 9, "the wave stopped before every phase had started")
        self.assertIn("configured model spend budget exhausted", report["next"])
        self.assertEqual((sum(ledger["charges"].values()), report["spend"]["reportedCents"]), (real, real), "every phase that ran is charged what it cost")
        self.assertGreaterEqual(real + 500, 12000, "nothing that still fitted was held back")
        # A reservation under the real cost lets the phases in flight pass the cap, by no more than what they cost.
        self.assertLessEqual(real, 12000 + cost["domain"])
        self.assertTrue(all(not p["open"] and p["turns"] == 1 for p in ledger["phases"].values()))
        # With reservations that are not under the real costs (the defaults are the top of what was measured), the
        # charge never passes the cap at all.
        honest = line.configured({"maxSpendCents": 12000})
        self.assertEqual([line.reservation(honest, s) for s in line.STAGES], [1200, 1600, 7600])
        self.assertLessEqual(peak, 12000 + cost["domain"])

    def test_a_phase_is_charged_its_reservation_until_it_has_ended_and_then_what_its_turns_reported(self):
        from types import SimpleNamespace
        policy = line.configured({})
        self.assertEqual({s: line.reservation(policy, s) for s in line.STAGES}, {"generate": 1200, "setup": 1600, "domain": 7600})
        self.assertEqual(line.reservation(line.configured({"domainReserveCents": 0, "phaseCents": 900}), "domain"), 900)
        stored = {k: v for k, v in policy.items() if not k.endswith("ReserveCents")}  # a queue that stored its policy before 2026-12-04
        self.assertEqual(line.reservation(stored, "domain"), 7600)
        said = {}
        budget = SimpleNamespace(spent=lambda run: said.get(run))
        ledger = {}
        line.charge_admission(ledger, policy, "r", None, "domain")
        line.charge_admission(ledger, policy, "r", None, "domain")  # the same admission, seen again after a crash
        self.assertEqual((ledger["charges"], ledger["starts"]), ({"r": 7600}, 1))
        said["r"] = {"cents": 3000, "turns": 1, "unknownTurns": 0}
        self.assertEqual(line.settle_spend(ledger, budget, policy)["chargedCents"], 7600, "still running: the reservation holds")
        said["r"] = {"cents": 9000, "turns": 2, "unknownTurns": 0}
        self.assertEqual(line.settle_spend(ledger, budget, policy)["chargedCents"], 9000, "it has reported more than it reserved")
        ledger["phases"]["r"]["open"] = False
        said["r"] = {"cents": 3000, "turns": 1, "unknownTurns": 0}
        self.assertEqual(line.settle_spend(ledger, budget, policy)["chargedCents"], 3000, "ended, every turn's cost known: what it cost")
        said["r"] = {"cents": 3000, "turns": 2, "unknownTurns": 1}
        spend = line.settle_spend(ledger, budget, policy)
        self.assertEqual((spend["chargedCents"], spend["unknownTurns"]), (7600, 1), "a turn of unknown cost: the reservation stands in for it")
        # A parked run that is continued is the same run with the same record of turns: reserved again while it runs,
        # and counted once when it has ended.
        line.charge_admission(ledger, policy, "r", "a-readiness-key", "domain")
        said["r"] = {"cents": 12000, "turns": 3, "unknownTurns": 0}
        self.assertEqual((ledger["starts"], line.settle_spend(ledger, budget, policy)["chargedCents"]), (2, 15200))
        ledger["phases"]["r"]["open"] = False
        self.assertEqual(line.settle_spend(ledger, budget, policy)["chargedCents"], 12000)
        # A phase that died with nothing reported keeps its reservation: what its turn cost, nobody said.
        line.charge_admission(ledger, policy, "dead", None, "setup")
        self.assertEqual(line.settle_spend(ledger, budget, policy)["chargedCents"], 12000 + 1600)
        # A ledger from before the phases were recorded keeps each charge as it stands.
        old = {"charges": {"x": 500}, "starts": 1, "admissions": {}}
        self.assertEqual((line.settle_spend(old, budget, policy)["chargedCents"], old["phases"]["x"]["open"]), (500, False))

    def test_parked_and_oversized_jobs_leave_room_for_unblocking_and_drain(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        policy = line.configured({"high":2,"low":0})
        capacity.configure(root,policy)
        self.assertIn("larger",capacity.reserve(root,"oversize",capacity.demand(90,2)))
        self.assertIsNone(capacity.reserve(root,"small",capacity.demand(1,1024)))
        rows = [dict(case=f"verification/projects/p/{i}/1/head", name=str(i),stage=stage,active=False,age=i)
                for i,stage in enumerate(["domain","domain","setup","generate"])]
        rows[2]["unblocks"]=True
        ledger={}
        chosen,_=line.choose(rows,policy,ledger)
        self.assertIs(chosen,rows[2])
        self.assertTrue(ledger["paused"])
        rows[0]["active"]=True
        self.assertIsNone(line.choose(rows,{**policy,"mode":"drain"},ledger)[0])
        self.assertIsNone(line.choose(rows,policy,ledger,held=True)[0])
        capacity.release(root,"small")
        self.assertFalse(capacity.read(root)["controllers"])

    def test_stale_run_cannot_release_a_new_comparison_or_a_changed_brief(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        case="verification/projects/p/q/1/pins"
        folder=root/case
        pair=dict(url="https://github.com/p/q/pull/1",before="a",after="b")
        entry=dict(project=case,runs={"domain":"case-1"},copy="brief.md")
        line.stamp(entry,pair,"tool")
        frozen=folder/"assembly"/entry["generation"]/"brief.md"
        frozen.parent.mkdir(parents=True)
        frozen.write_bytes(b"Observed output")
        entry["briefSha256"]=immutable.digest(frozen.read_bytes())
        (root/"brief.md").write_bytes(frozen.read_bytes())
        (folder/"comparison.json").write_text(json.dumps(pair))
        (root/"lock").write_bytes(b"pins")
        h={"url":pair["url"],"revisions":{"parent":"a","fix":"b"},"lock":"lock","lockSha256":immutable.digest(b"pins"),
           "tasks":[{"receiptKey":"key-A","jobReceiptSha256":"receipt","jobStatus":"passed"}]}
        (folder/"handoff.json").write_text(json.dumps(h))
        self.assertEqual(line.handoff(root,entry)[0]["receiptKeys"],["key-A"])
        h["revisions"]["fix"]="old";(folder/"handoff.json").write_text(json.dumps(h))
        self.assertIn("different",line.handoff(root,entry)[1])
        with self.assertRaises(ValueError): line.scoped(entry,"case-1",line.digest(["old"]))
        (root/"brief.md").write_text("Different question")
        self.assertIn("changed",line.handoff(root,entry)[1])

    def test_reordered_attempt_publication_recovers_both_watchers_and_detects_overwrites(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        state=root/"state"
        case="verification/projects/p/q/1/pair"
        for producer,jobid in (("worker-a","job-a"),("worker-b","job-b")):
            spec={"id":jobid,"outputs":[case+"/runs"]}
            records.attach(spec,dict(case=case,generation="c"*64,producer=producer))
            rows=[]
            for n in (2,1):
                attempt=f"{jobid}.{n:03d}.local"
                src=root/attempt
                output=case+"/runs/"+jobid+"/out.json"
                data=str(n).encode()
                file=src/"outputs"/output
                file.parent.mkdir(parents=True); file.write_bytes(data)
                result={"id":jobid,"job":{"spec":spec},"sourceCommit":"base","status":"passed","attempt":{"id":attempt,"number":n},
                        "outputs":[{"path":output,"bytes":len(data),"sha256":immutable.digest(data),"change":"added"}]}
                (src/"result.json").write_bytes(immutable.encoded(result))
                saved=records.stage(state,src,result)
                r=records.seal(root,saved,result,lambda *args:None)
                records.notify(root,r); records.notify(root,r)
                rows.append(r)
            self.assertEqual([r["number"] for r in records.notices(root,producer)],[1,2])
            with self.assertRaises(ValueError): records.check_outputs(spec,["lib/tests/costs.json"])
        records.recover_pending(state)
        self.assertTrue((state/"results/job-a/result.json").is_file())
        self.assertTrue((state/"results/job-b/result.json").is_file())
        import cost_observations
        token = "timed.001.measure"
        tree = "a"*40
        timing = cost_observations.observation(root, attempt=token,tree=tree,profile="debug",language="rust",
                    file="lib/tests/test.rs",name="a_test",scope="run alone",seconds=1,outcome="passed",producer="timed")
        name = timing.relative_to(root).as_posix()
        job = {"id":"timed","outputs":[name]}
        records.attach(job,dict(case=case,generation="c"*64,producer="worker-a"))
        staged = root/"timed-stage"
        (staged/"outputs"/name).parent.mkdir(parents=True)
        payload = timing.read_bytes()
        (staged/"outputs"/name).write_bytes(payload)
        result = {"id":"timed","sourceCommit":tree,"job":{"spec":job},"attempt":{"id":token,"number":1},"status":"passed",
                  "outputs":[{"path":name,"bytes":len(payload),"sha256":immutable.digest(payload),"change":"added"}]}
        (staged/"result.json").write_bytes(immutable.encoded(result))
        records.seal(root,staged,result,lambda *args:None)
        result["sourceCommit"] = "b"*40
        with self.assertRaisesRegex(ValueError,"another test attempt or tree"):
            records.seal(root,staged,result,lambda *args:None)


    def test_a_crash_after_resuming_a_parked_proof_spends_one_continuation(self):
        from types import SimpleNamespace
        from contextlib import nullcontext
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        case = "verification/projects/p/q/1/pins"
        gen, key, run = "a"*64, "b"*64, "pr-q-brief"
        directory = root / case
        frozen = directory/"assembly"/gen/"brief.md"
        frozen.parent.mkdir(parents=True)
        frozen.write_text("registered")
        pair = {"url":"https://github.com/p/q/pull/1","before":"p","after":"f","setup":{"created":False}}
        (directory/"comparison.json").write_text(json.dumps(pair))
        (root/"lock").write_text("locked")
        bound = {"url":pair["url"],"revisions":{"parent":"p","fix":"f"},"lock":"lock","lockSha256":immutable.digest(b"locked"),
                 "tasks":[{"jobStatus":"passed","receiptKey":key,"jobReceiptSha256":"r"}]}
        (directory/"handoff.json").write_text(json.dumps(bound))
        entry = dict(name=run, project=case, generation=gen, toolRevision="tools", state="domain", copy=str(frozen), generatedBy="pr-q",
                     runs={"domain":run}, done=["setup-start","setup-land","notes","domain-start"], settings={"generate":"none"},
                     briefSha256=immutable.digest(frozen.read_bytes()))
        data = dict(entries=[entry], defaults={}, assembly=line.configured({}))
        legs = [1]
        def start(*args):
            legs[0] += 1
            raise KeyboardInterrupt("controller has started, watcher has not acknowledged")
        api = SimpleNamespace(run_state=lambda root,name:"stopped" if legs[0]==1 else "running",
                              run_tool=start, commit=lambda *a:None, effective=queue.effective,
                              steps_of=queue.steps_of, Problem=queue.Problem)
        budget = SimpleNamespace(release=lambda *a:None, reserve=lambda *a:None, legs=lambda run:legs[0],
                                 worker=lambda scope:nullcontext(), ready=lambda k:k==key, owns=lambda k,c:k==key and c==case)
        line.admit(root,data,api,budget,parked=(run,gen,key))
        saved = copy.deepcopy(data)
        with self.assertRaises(KeyboardInterrupt):
            line.admit(root,data,api,budget,resume=(run,gen,key))
        again = line.admit(root,saved,api,budget,resume=(run,gen,key))
        self.assertEqual((again["alreadyResumed"],legs[0]),(run,2))
        self.assertEqual(saved["assemblyLedger"]["starts"],1)
        self.assertNotIn("parked",saved["entries"][0])

    def test_one_example_number_per_comparison_and_foreign_writes_become_proposals(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        case = "verification/projects/p/q/1/pins"
        other = "verification/projects/p/q/2/pins"
        with ThreadPoolExecutor(3) as workers:
            numbers = list(workers.map(lambda path: records.reserve_example(root, path)[1]["number"], (case, other, case)))
        self.assertEqual(numbers[0], numbers[2])
        self.assertNotEqual(numbers[0], numbers[1])
        (root/case).mkdir(parents=True)
        (root/case/"comparison.json").write_text(json.dumps({"entry":"pr-q-1","before":"a","after":"b"}))
        scope = {"case":case,"generation":"a"*64,"producer":"pr-q-1-brief"}
        records.phase_outputs(root, scope, lambda path:None, [case+"/plan.json",f"examples/{numbers[0]:03}-fixture/example.json"])
        with self.assertRaisesRegex(ValueError,"proposals"):
            records.phase_outputs(root,scope,lambda path:None,["lib/tests/costs.json"])

    def test_a_generated_brief_lands_with_its_routing_and_earlier_work_siblings(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        case = "verification/projects/p/q/1/pins"
        (root/case).mkdir(parents=True)
        (root/case/"comparison.json").write_text(json.dumps({"entry":"pr-q-1","before":"a","after":"b"}))
        scope = {"case":case,"generation":"a"*64,"producer":"pr-q-1-generate"}
        records.phase_outputs(root, scope, lambda path:None,
                              [f"llm-dlc/loops/pr-q-1-brief{tail}" for tail in
                               (".md", "-generation.md", ".routing.json", ".earlier-work.json")])
        for foreign in ("llm-dlc/loops/pr-q-2-brief.routing.json", "llm-dlc/loops/pr-q-1-brief.notes.json"):
            with self.assertRaisesRegex(ValueError,"proposals"):
                records.phase_outputs(root, scope, lambda path:None, [foreign])

    def test_a_phase_lands_allow_list_proposals_and_nothing_else_of_the_allow_list(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        case = "verification/projects/p/q/1/pins"
        (root/case).mkdir(parents=True)
        (root/case/"comparison.json").write_text(json.dumps({"entry":"pr-q-1","before":"a","after":"b"}))
        scope = {"case":case,"generation":"a"*64,"producer":"pr-q-1-generate"}
        approved = {"kind":"k","reason":"r","proposed_by":"p","proposed_on":"d","status":"approved",
                    "value":"v","authorized_by":"a","approved_on":"d"}
        waiting = {"kind":"k","masked":"m","reason":"r","proposed_by":"p","proposed_on":"d","status":"proposed"}
        base = {"schema":1,"entries":{"1"*32:approved,"2"*32:waiting}}
        def lands(after, before=base):
            (root/"llm-dlc").mkdir(exist_ok=True)
            (root/records.ALLOWLIST).write_text(json.dumps(after))
            records.phase_outputs(root, scope, lambda path: json.dumps(before).encode() if before is not None else None,
                                  [records.ALLOWLIST])
        lands({"schema":1,"entries":{**base["entries"],"3"*32:waiting,"4"*32:waiting}})
        refused = [
            {"schema":1,"entries":{**base["entries"],"3"*32:{**waiting,"status":"approved"}}},
            {"schema":1,"entries":{**base["entries"],"3"*32:{**waiting,"value":"v"}}},
            {"schema":1,"entries":{"2"*32:waiting}},
            {"schema":1,"entries":{**base["entries"],"1"*32:{**approved,"reason":"other"}}},
            {"schema":1,"entries":{**base["entries"],"2"*32:{**waiting,"status":"approved","value":"v",
                                                           "authorized_by":"a","approved_on":"d"}}},
            {"schema":2,"entries":base["entries"]},
            {"schema":1,"entries":{"1"*32:approved}},
            {"schema":1,"entries":{**base["entries"],"2"*32:{**waiting,"reason":"other"}}},
        ]
        for after in refused:
            with self.assertRaisesRegex(ValueError, "proposed entries"):
                lands(after)
        with self.assertRaisesRegex(ValueError, "proposed entries"):
            lands({"schema":1,"entries":{"3"*32:waiting}}, before=None)

    def test_integration_writer_checks_all_patch_bases_before_applying_and_can_retry(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        case = "verification/projects/p/q/1/pins"
        original = {"lib/src/shared.rs": b"old"}
        def proposal(edits):
            files, blobs = [], {}
            for name, content in edits.items():
                before = original.get(name)
                sha = immutable.digest(content)
                files.append({"path":name, "baseSha256":immutable.digest(before) if before else None, "sha256":sha})
                blobs[sha] = content
            manifest = {"schema":"proof-line-patch/v1", "base":"a"*40, "case":case, "files":files}
            raw = immutable.encoded(manifest)
            key = immutable.digest(raw)
            folder = root / case / "proposals" / key
            immutable.publish(folder/"proposal.json",raw)
            for sha,content in blobs.items():
                immutable.publish(folder/"blobs"/sha,content)
            return key
        new = "lib/tests/new.rs"
        shared = "lib/src/shared.rs"
        (root / shared).parent.mkdir(parents=True)
        (root / shared).write_bytes(b"another change")
        key = proposal({new:b"test", shared:b"proposed"})
        read = lambda rev,name:original.get(name)
        result = records.integrate_proposal(root,case,key,read)
        self.assertEqual(result["state"],"overlap")
        self.assertFalse((root/new).exists())
        self.assertTrue((root/result["record"]).is_file())
        (root/shared).write_bytes(b"old")
        for _ in range(2):
            self.assertEqual(records.integrate_proposal(root,case,key,read)["state"],"applied")
        self.assertEqual((root/new).read_bytes(),b"test")
        self.assertEqual((root/shared).read_bytes(),b"proposed")

    def test_frozen_publication_retains_verified_links_and_the_growing_session(self):
        key="a"*64
        base={"session_id":"session","status":"open","logs":{key:{"bytes":6,"url":None}}}
        active=copy.deepcopy(base); active["status"]="continued";active["logs"]={"b"*64:{"bytes":9,"url":None}}
        frozen=copy.deepcopy(base);url=lambda sid,sha:"https://example.test/"+sid+"/"+sha
        frozen["logs"][key]["url"]=url("session",key)
        for a,b in [(frozen,active),(active,frozen)]:
            merged=trace_publication.reconcile(base,a,b,url)
            self.assertEqual((merged["status"],set(merged["logs"])),("continued",{key,"b"*64}))
            self.assertEqual(merged["logs"][key],frozen["logs"][key])
        frozen["logs"][key]["bytes"]=4
        self.assertIsNone(trace_publication.reconcile(base,active,frozen,url))

    def test_generate_start_is_blocked_when_comparison_has_unresolved_blocker(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case = root / "verification/projects/acme/lib/1/unresolved"
            case.mkdir(parents=True)
            (case / "comparison.json").write_text(json.dumps({
                "url": "https://github.com/acme/lib/pull/1",
                "blocker": "the candidate rebased range does not match the complete submitted PR patch",
            }))
            entry = {
                "name": "pr-acme-lib-1-deadbeef", "project": "verification/projects/acme/lib/1/unresolved",
                "done": [], "runs": {}, "added": "2026-12-05T02:00:00Z",
            }
            work, boundaries = line.snapshot(
                root, [entry], lambda r, run: "none", lambda s: ("generate-start", "generate-land", "brief"),
                lambda e: {}, lambda: "2026-12-12T00:00:00Z",
            )
            self.assertEqual(boundaries, [])
            self.assertEqual(len(work), 1)
            self.assertEqual(work[0]["blocker"], "routing")
            self.assertIn("rebased range", work[0]["why"])

if __name__=="__main__":
    unittest.main()
