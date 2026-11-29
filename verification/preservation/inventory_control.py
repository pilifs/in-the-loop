"""Use physical classpaths to check additions, removals, shadows, handlers and provider order."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import subprocess

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"examples/tools"))
from targets import change_evidence, change_inventory, entry_discovery, preservation_review


def build(where, sources):
    src=where/"source"
    src.mkdir(parents=True)
    out=where/"classes"
    out.mkdir()
    for name,code in sources.items():
        (src/(name+".java")).write_text("package count; public class "+name+" {"+code+"}")
    subprocess.run(["javac","-J-Xmx128m","-J-XX:-UsePerfData","-g:none","-d",out,*sorted(src.glob("*.java"))],check=True,timeout=20)
    return out


def compare(graphs, index):
    launches={}
    views={}
    for s,cp in graphs.items():
        hashes=[change_inventory.file_digest(p) for p in cp]
        views[s]=index.view(cp,hashes,17)
        launches[s]={"production":{"key":change_inventory.digest(["JDK17",hashes]),"clientIndex":0}}
    inv=entry_discovery.discover(views)
    # Use only permanent content and provider identities in the saved fixture.
    plan={"schema":"java-change-plan/v1","launches":launches,"inventory":inv,"claims":[]}
    data=preservation_review.project(plan)["bytecode"]
    return {"id":data["scope"],"localized":data["localized"],"entries":[[r["entry"],r["change"]] for r in data["methods"]],
            "uncertainClasses":data["uncertainClasses"],"resources":data["changedResources"],
            "shadowOnly":[p["owner"] for p in data["otherPhysicalChanges"] if p["selectors"]],"status":data["status"],
            "unreadable":data["unknown"].get("unreadable")}


def run(directory):
    graphs={}
    for s,n,handler,member in (("old",1,"NumberFormatException","removed"),("new",2,"RuntimeException","added")):
        app=build(directory/(s+"-app"),{"Main":"public static int "+member+"(){return 1;}",
                  "Handler":"public static int parse(String s){try{return Integer.parseInt(s);}catch("+handler+" ex){return 0;}}",
                  "Provider":"public static int read(){return 7;}"})
        other=build(directory/(s+"-dep"),{"Provider":f"public static int read(){{return {n};}}"})
        (app/"text.txt").write_text(s)
        graphs[s]=[app,other]
    index=entry_discovery.Index()
    regular=compare(graphs,index)
    reverse=compare({s:list(reversed(cp)) for s,cp in graphs.items()},index)
    if (regular["localized"],reverse["localized"])!=(2,3) or regular["id"]==reverse["id"]:
        raise ValueError("classpath order or addition/removal denominator")
    if regular["entries"]!=[["count.Main#added()I","added"],["count.Main#removed()I","removed"]] or regular["shadowOnly"]!=["count/Provider"]:
        raise ValueError("shadow or addition/removal classification")
    if regular["uncertainClasses"]!=["count/Handler"] or regular["resources"]!=["text.txt"]:
        raise ValueError("handler-only and resource changes must remain separate")
    for s,cp in graphs.items():
        (cp[0]/"Unreadable.class").write_bytes(s.encode())
    broken=compare(graphs,entry_discovery.Index())
    if not broken["unreadable"] or broken["status"]!="partial":
        raise ValueError("an unreadable changed class leaves the denominator partial")
    return {"appFirst":regular,"dependencyFirst":reverse,"unreadable":broken}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="physical-inventory-") as tmp:
        change_evidence.write_json(args.output,run(Path(tmp)))
