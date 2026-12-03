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
        while ends:
            clock[0]=min(v[0] for v in ends.values())
            for run,(_,token) in list((k,v) for k,v in ends.items() if v[0]==clock[0]):
                line.admit(root,data,api,budget,tools="tool",acknowledge=(run,token))
                del ends[run]
                self.assertEqual(line.admit(root,data,api,budget,tools="tool",acknowledge=(run,token))["alreadyFinished"],run)
                finished.append(run)
        self.assertEqual(clock[0],20)
        self.assertEqual(len(starts),9)
        self.assertEqual(len({ws for _,_,ws in starts}),3)
        self.assertEqual(data["lastSession"],"product-session")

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

if __name__=="__main__":
    unittest.main()
