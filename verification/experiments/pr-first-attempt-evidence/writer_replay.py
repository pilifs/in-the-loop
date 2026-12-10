"""Publish the twelve real registrations twice through an isolated canonical writer and read its Git objects."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0,str(ROOT/"llm-dlc/tools"))
from commit_writer import Authority, LINE
import rehearsal
import sync


def command(cwd, env, args, data=None):
    result = subprocess.run(args,cwd=cwd,env=env,input=data,capture_output=True)
    if result.returncode:
        raise ValueError(f"{args[0]} {args[1]}: {result.stderr.decode(errors='replace')[-1800:]}")
    return result.stdout.decode().strip()


def readback(root):
    """This process imports the installed staging tools, exactly as project-publish does."""
    import project_review
    cases = [root/row["plan"]["path"] for row in json.loads((HERE/"reviews.json").read_bytes())]
    authority = Authority(root)
    initial = authority.ref(LINE)
    rows = {}
    for delivery in (1,2):
        for plan in cases:
            case = plan.parent.relative_to(root)
            pair = json.loads(plan.with_name("comparison.json").read_bytes())
            report = project_review.publish(root,pair,{"jobs":[]})
            after = authority.ref(LINE)
            with authority.ledger() as ledger:
                selected = ledger.selected("review/"+str(case))
                accepted = ledger.command(selected["command"])
            blobs = {name:hashlib.sha256(authority.call("cat-file","blob",f"{after}:{case}/{name}")).hexdigest()
                     for name in ("review.json","review.md")}
            if json.loads(authority.call("cat-file","blob",f"{after}:{case}/review.json")) != report:
                raise ValueError("published Git bytes differ from the returned generation")
            row = {"case":str(case),"command":selected["command"],"generation":selected["generation"],"blobs":blobs,
                   "publication":accepted["answer"],"qualifier":report["firstEvidence"]["implementationSha256"]}
            if delivery == 1:
                rows[str(case)] = row
            elif row != rows[str(case)]:
                raise ValueError(f"redelivery changed the accepted generation for {case}")
        if delivery == 1:
            settled = authority.ref(LINE)
    final = authority.ref(LINE)
    if settled != final or authority.call("rev-parse",initial+":verification/jobs") != authority.call("rev-parse",final+":verification/jobs"):
        raise ValueError("second publication moved the writer or submitted proof work")
    return {"schema":"first-evidence-writer-replay/v1","job":os.environ["VERIFY_JOB_ID"],"source":os.environ["VERIFY_SOURCE_COMMIT"],
            "baseline":initial,"settled":settled,"afterReplay":final,"newProofJobs":0,"deliveries":2,"cases":list(rows.values())}


def run(scope, *, check_installation=False):
    host = Path(os.environ["VERIFY_RUNNER_ROOT"])
    source = os.environ["VERIFY_SOURCE_COMMIT"]
    work = scope/"checkout"
    work.mkdir()
    (scope/"tmp").mkdir()
    env = rehearsal.environment(scope,scope.name)
    env.update(TMPDIR=str(scope/"tmp"),XDG_CACHE_HOME=str(scope/"cache"),XDG_CONFIG_HOME=str(scope/"config"),
               VERIFY_REPO=str(work),JJ_USER="Proof rehearsal",JJ_EMAIL="fixture@example.invalid",
               GIT_AUTHOR_NAME="Proof rehearsal",GIT_COMMITTER_NAME="Proof rehearsal",
               GIT_AUTHOR_EMAIL="fixture@example.invalid",GIT_COMMITTER_EMAIL="fixture@example.invalid",
               PYTHONDONTWRITEBYTECODE="1")
    (scope/sync.REHEARSAL_MARK).write_text(scope.name+"\n")
    command(work,env,["git","init","-q"])
    command(scope,env,["git","init","-q","--bare","remote.git"])
    command(work,env,["git","remote","add","origin",str(scope/"remote.git")])
    objects = command(host,env,["git","rev-parse","--path-format=absolute","--git-path","objects"])
    (work/".git/objects/info/alternates").write_text(objects+"\n")
    (work/".git"/sync.REHEARSAL_CHECKOUT).write_text(scope.name+"\n")
    command(work,env,["jj","git","init","--colocate"])
    cases = [Path(r["plan"]["path"]).parent for r in json.loads((HERE/"reviews.json").read_bytes())]
    idx = {**env,"GIT_INDEX_FILE":str(scope/"baseline.index")}
    command(work,idx,["git","read-tree",source])
    changes = []
    for case in cases:
        changes.extend(f"0 {'0'*40}\t{case}/{name}" for name in ("review.json","review.md"))
        # Other-head collectors are canonical inputs of this isolated line. Import their exact retained bytes.
        for path in (ROOT/case/"runs").glob("*/collector.json"):
            job = path.parent.name
            digest = command(work,idx,["git","hash-object","-w","--stdin"],path.read_bytes())
            changes.append(f"100644 {digest}\tverification/results/{job[:4]}/{job[4:6]}/{job[6:8]}/{job}/result.json")
    command(work,idx,["git","update-index","--index-info"],("\n".join(changes)+"\n").encode())
    tree = command(work,idx,["git","write-tree"])
    baseline = command(work,env,["git","commit-tree",tree,"-p",source,"-m","Isolated first-evidence publication inputs"])
    command(work,env,["git","update-ref","refs/heads/rehearsal-inputs",baseline])
    command(work,env,["jj","git","import"])
    # Include the publisher's actual imported repository modules. The frame qualifier imports from lib/python.
    import project_review
    imported = set()
    for module in list(sys.modules.values()):
        filename = getattr(module,"__file__",None)
        if filename and (path := Path(filename).resolve()).is_relative_to(ROOT) and path.suffix == ".py":
            imported.add(str(path.relative_to(ROOT)))
    populated = ["llm-dlc/tools","jobs","examples/tools","lib/tools","lib/python","verification/layout.py","verification/schema",
                 "verification/pipeline.py","verification/capture.py",*(str(p.relative_to(ROOT)) for p in (ROOT/"llm-dlc").glob("*.json")),
                 "verification/experiments/pr-first-attempt-evidence",*(str(p) for p in cases)]
    populated.extend(sorted(p for p in imported if not any(Path(p).is_relative_to(folder) for folder in populated)))
    command(work,env,["jj","sparse","set","--clear",*(arg for p in populated for arg in ("--add",p))])
    command(work,env,["jj","new","-r",baseline])
    command(work,env,[sys.executable,"llm-dlc/tools/sync.py","writer","init","--base",baseline,"--repository",scope.name])
    command(work,env,[sys.executable,"llm-dlc/tools/sync.py","writer","activate","--version","1"])
    if check_installation:
        check = ("import sys,json,tempfile; from pathlib import Path; sys.path.insert(0,'llm-dlc/tools'); "
                 "import project_review,writer_reviews,review_preparation; from commit_writer import Authority; "
                 "a=Authority(Path.cwd()); case=Path(sys.argv[1]); pair=json.loads((case/'comparison.json').read_bytes()); "
                 "cmd=writer_reviews.register(a,pair,{'jobs':[]}); frozen=a.directory/'prepared-reviews'/cmd['payload']['input']/'input'; "
                 "review,manifest=review_preparation.prepare(frozen,Path(sys.argv[2]),repository=a.root); "
                 "assert review['primaryOutcome']=='covered' and 'review.md' in manifest['files']")
        command(work,env,[sys.executable,"-c",check,str(cases[0]),str(scope/"check")])
        return {"prepared":str(cases[0])}
    answer = scope/"readback.json"
    command(work,env,[sys.executable,str(Path(__file__).resolve().relative_to(ROOT)),"--readback",str(answer)])
    return json.loads(answer.read_bytes())


if __name__ == "__main__":
    if "--readback" in sys.argv:
        Path(sys.argv[2]).write_text(json.dumps(readback(ROOT))+"\n")
    elif "--check-installation" in sys.argv:
        with tempfile.TemporaryDirectory(prefix="first-evidence-import-") as tmp:
            print(json.dumps(run(Path(tmp),check_installation=True)))
    else:
        with tempfile.TemporaryDirectory(prefix="first-evidence-writer-") as tmp:
            data = run(Path(tmp))
        (HERE/"writer-receipt.json").write_text(json.dumps(data,indent=2)+"\n")
        print(f"{len(data['cases'])} canonical generations, two deliveries, {data['newProofJobs']} new proof jobs")
