"""Compare the ordinary plan preview, live watcher, final cycle assessment and archived report."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"llm-dlc/tools"))
import single_run

CASES=(("petclinic","verification/change-verification/petclinic-plan.json",("6 established","61 open","4 of 17","unavailable from this run")),
       ("wire","verification/change-verification/wire/summary.json",("response","NoSuchMethodError","new provider first","3 outside")),
       ("log4j","verification/classpath-entry-discovery/log4j-first-ranking.json",("6 of 6","8 effective changed classes","4 class-level uncertainties","22 ranked entries")),
       ("optional","verification/preservation/cases/324/plan.json",("3 established","supplier invocations","Input 0","0 of 1")))


def run(work):
    output={}
    for name,relative,expected in CASES:
        file=ROOT/relative
        record=single_run.Run(work,name)
        record.dir.mkdir(parents=True)
        record.path.write_text(json.dumps({"folder":str(work),"changePlan":str(file),"name":name,
                                         "legs":[{}],"cycleCosts":{"1.1":0},"session":"fixture"}))
        live=single_run.summary(single_run.state(record))
        assessment=single_run.assessment(record,{"cycle":1})
        saved=subprocess.check_output([sys.executable,ROOT/"examples/tools/build.py","--change-plan","review",file],text=True)
        for word in expected:
            if not all(word in text for text in (live,assessment["preservationReview"],saved)):
                raise ValueError(f"{name}: the same preservation fact was missing from one watcher surface: {word}")
        output[name]={"input":relative,"checkedOn":["plan review","live summary","final cycle assessment"],"facts":expected}
    from targets import preservation_review
    copy = work / "ranking.json"
    copy.write_bytes((ROOT / CASES[2][1]).read_bytes())
    sibling = copy.with_suffix(".preservation.md")
    sibling.write_text("Previous rendering\n")
    inline = single_run.preservation_summary(copy)
    if '<a id="uncertainClasses"></a>' not in inline or str(sibling) in inline:
        raise ValueError("the live summary links into stale Markdown")
    review = preservation_review.project(json.loads(copy.read_bytes()), work)
    sibling.write_text(preservation_review.render(review) + "\n")
    compact = single_run.preservation_summary(copy)
    if str(sibling) + "#uncertainClasses" not in compact or '<a id="uncertainClasses"></a>' in compact:
        raise ValueError("the compact summary lost its current inventory drill-down")
    output["log4j"]["staleMarkdown"] = "inline inventory until the sibling matches the source"
    return output


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--output",type=Path,required=True)
    a=args.parse_args()
    with tempfile.TemporaryDirectory(prefix="saved-watcher-") as tmp:
        a.output.write_text(json.dumps(run(Path(tmp)),indent=2)+"\n")
