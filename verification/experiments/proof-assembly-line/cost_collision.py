"""Time the same source test in two jj workspaces and recover its inventory in both landing orders."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib/tools"))
import cost_inventory
import cost_observations
import test_costs


def measure(root, raw, attempt, fail):
    raw.mkdir()
    driver = ("import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); import test_costs as tc; "
              "tc.ROOT=Path(sys.argv[2]); sys.exit(tc.run_python_file(tc.ROOT/'test_shared.py',sys.argv[3]))")
    ran = subprocess.run([sys.executable, "-c", driver, str(ROOT/"lib/tools"), str(root), str(raw/"python.jsonl")],
                         cwd=root, env={**os.environ, "COST_FIXTURE_FAIL": str(int(fail)), "PYTHONDONTWRITEBYTECODE":"1"},
                         capture_output=True)
    if ran.returncode != int(fail):
        raise ValueError("the actual unittest outcome did not match the fixture")
    tree = jj(root, "log", "-r", "@-", "--no-graph", "-T", "commit_id")
    count = cost_observations.collect_raw(root, raw, attempt, tree, attempt, cost_inventory)
    if count != 1:
        raise ValueError("each worker timed exactly one test")
    cost_observations.collect_raw(root, raw, attempt, tree, attempt, cost_inventory)


def jj(root, *args):
    env = {**os.environ, "JJ_USER":"Assembly fixture", "JJ_EMAIL":"fixture@example.invalid"}
    return subprocess.run(["jj", *args], cwd=root, env=env, capture_output=True, text=True, check=True).stdout.strip()


def run():
    with tempfile.TemporaryDirectory() as tmp:
        top = Path(tmp)
        root = top / "repo"
        root.mkdir()
        jj(root, "git", "init", "--colocate")
        (root / "lib/src").mkdir(parents=True)
        (root / "lib/src/main.rs").write_text("")
        (root / "test_shared.py").write_text("import os, unittest\nclass Existing(unittest.TestCase):\n"
                                             "    def test_shared(self):\n        self.assertGreater(sum(i*i for i in range(1700000)),0)\n"
                                             "        self.assertEqual(os.getenv('COST_FIXTURE_FAIL'),'0')\n")
        baseline = root / cost_observations.BASELINE
        baseline.parent.mkdir(parents=True)
        baseline.write_bytes(gzip.compress(json.dumps({"read":{}, "exceptions":{"rust":[],"python":[]},
                                                       "evidence":{"rust":{},"python":{}}}).encode(),mtime=0))
        jj(root, "commit", "-m", "Register the timed source")
        for name in ("worker-a","worker-b"):
            jj(root,"workspace","add","--name",name,"-r","@-",str(top/name))
        def work(name):
            wc = top / name
            case = "test_added_" + name[-1]
            (wc/(case+".py")).write_text("import unittest\nclass Added(unittest.TestCase):\n    def "+case+"(self): pass\n")
            jj(wc,"commit","-m","Add the independent test "+name)
            if name=="worker-b":
                measure(wc,top/"b-failed","b.1",True)
            measure(wc,top/(name+"-pass"),name+".2",False)
            jj(wc,"commit","-m","Publish the timing "+name)
            return jj(wc,"log","-r","@-","--no-graph","-T","commit_id")
        with ThreadPoolExecutor(2) as workers:
            a,b=list(workers.map(work,("worker-a","worker-b")))
        checks=[]
        for order in ((a,b),(b,a)):
            jj(root,"new",*order)
            inventory=test_costs.estimate(root)
            rows={r["name"]:r for r in inventory["python"]}
            data=test_costs.dumps(inventory).encode()
            checks.append({"sha256":hashlib.sha256(data).hexdigest(),"tests":len(rows),
                           "timings":rows["Existing.test_shared"]["cost"],
                           "outcomes":sorted((r["identity"]["attempt"],r["outcome"],r["value"]) for r,_ in cost_observations.events(root))})
        if checks[0]!=checks[1] or checks[0]["tests"]!=3 or checks[0]["timings"]["runs"]!=3:
            raise ValueError("landing order changed the measured inventory")
        return {"landingOrders":2,"actualWorkerProcesses":2,"distinctSourceCommits":[a,b],
                "projection":checks[0],"redeliveries":3,"proofReruns":0}


if __name__ == "__main__":
    print(json.dumps(run(),indent=2))
