"""Reopen an already published first-evidence implementation at its exact repository revision."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TOOLS = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [sys.argv[1], str(TOOLS), str(TOOLS.parents[1]/"jobs"), str(TOOLS.parents[1]/"examples/tools"),
                    str(TOOLS.parents[1]/"lib/python")]
from assessment_evidence import original_bytes
from project_pr import Problem
RELEASES = {"ab9ed11bfe7c2d67de6f34a49d151c1862493ed3843ca3accc8bf3f1e29dc8e8":
            "93e4c740768c5879fa9cc39fe753a4a4b22552ea"}
# What the releases above consist of. A later one also has checker_source.py, so it needs its own list here.
COMPONENTS = ("project_first_evidence.py","receipt_observers.py","project_call_path.py","project_review.py",
              "review_preparation.py","assessment_evidence.py","project_evidence.py","project_selector_domain.py")


def replay(version, root, pair, plan, review, view):
    import review_preparation
    revision = RELEASES.get(version)
    if revision is None:
        raise Problem("the plan pins another qualifier implementation")
    with tempfile.TemporaryDirectory(prefix="registered-first-evidence-") as tmp:
        code = Path(tmp) / "llm-dlc/tools"
        code.mkdir(parents=True)
        identities = []
        for name in COMPONENTS:
            raw = original_bytes(root,revision,Path("llm-dlc/tools")/name)
            identities.append((name,hashlib.sha256(raw).hexdigest()))
            (code/name).write_bytes(raw)
        if hashlib.sha256(json.dumps(identities).encode()).hexdigest() != version:
            raise Problem("the retained qualifier bytes differ from the registered implementation")
        roots = review_preparation.read_roots(root)
        request = {"root":str(root),"roots":list(map(str,roots)),"repository":str(review_preparation.git_root(root)),
                   "pair":pair,"plan":plan,"review":review,"view":view}
        done = subprocess.run([sys.executable,"-I",str(Path(__file__).resolve()),str(code),version],
                              input=json.dumps(request).encode(),capture_output=True,timeout=90)
        if done.returncode:
            raise Problem("retained first-evidence replay: " + done.stderr.decode(errors="replace")[-800:])
        result = json.loads(done.stdout)
        if result["firstEvidence"]["implementationSha256"] != version:
            raise Problem("retained first-evidence result identifies another qualifier")
        review.update(result)


def evaluate(version):
    # The child must import the sealed components before any of their current counterparts.
    import project_first_evidence as original
    import review_preparation
    from project_pr import folder
    doc = json.load(sys.stdin)
    root = Path(doc["root"])
    if original.IMPLEMENTATION != version:
        raise Problem("the selected qualifier modules did not load at their registered identity")
    read = original.load
    plan = root / folder(doc["pair"]) / "plan.json"
    original.load = lambda p: doc["plan"] if p == plan else read(p)
    with review_preparation.reading(*(Path(p) for p in doc["roots"]),repository=Path(doc["repository"])):
        original.attach(root,doc["pair"],doc["review"],doc["view"])
    print(json.dumps(doc["review"]))


if __name__ == "__main__":
    evaluate(sys.argv[2])
