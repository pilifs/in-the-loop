"""Register repairs beside the sealed first attempts; preserve the original inputs and caller wherever possible."""
import copy
import json
from pathlib import Path

import register
from deployment import HERE, ROOT, INPUTS, classpath, source_output, sha


def generate():
    frozen=HERE/"first/measured.json"
    if sha(frozen)!="2b1221e09a636684f6e7fa2d352b5583ef75b05f3d374fd7b1b34a92cfd934ec":
        raise ValueError("require the complete sealed first-attempt ledger")
    originals=json.loads(frozen.read_bytes())["positions"]
    h=classpath.receipt_at("0b9e6b69659997ce")
    inventory=source_output(h,"artifacts-fix.json")["jars"]
    auxiliary={}
    scope=classpath.written(classpath.receipt_at(INPUTS[0]["receipt"]),"spring-web")
    for r in scope["sides"]["fix"]:
        if r["kind"]=="file" and not r.get("bundle"):
            name=Path(r["file"]).name
            if not any(x["name"]==name and x["sha256"]==r["sha256"] for x in inventory):
                raise ValueError("supplemental archive is missing "+name)
            auxiliary[name]={"sha256":r["sha256"],"holder":h["key"],"inventory":"artifacts-fix.json","archive":"fix/"+name}
    im=classpath.receipt_at(INPUTS[11]["receipt"]);graphs={}
    for side in ("parent","fix"):
        original=source_output(im,f"artifacts-{side}.json")["jars"]
        entries=source_output(im,f"consumer-{side}-baseline.json")["entries"]
        own=next(j for j in original if j["name"]==entries[0]["file"] and j["sha256"]==entries[0]["sha256"])
        graphs[side]={"entries":entries,"archive":{k:own[k] for k in ("name","sha256","entries")}}
    for arm,positions in (("conventional",(1,10,12)),("stock",(1,12))):
        group="adaptive-"+arm
        jobs=[]
        manifest=json.loads((HERE/f"{arm}.manifest.json").read_bytes())
        for n in positions:
            original=originals[n-1]["arms"][arm]
            if original["outcome"]!="first job stopped":raise ValueError("repair must retain a first failed operation")
            spec=json.loads((HERE/"tasks"/arm/f"{n:02}.json").read_bytes())
            spec.update(arm=group,previousJob=original["job"],firstReceipt=original["receipt"],
                        previousStatementSha256=spec["statementSha256"],frozenLedgerSha256=sha(frozen))
            if n==1:
                spec["auxiliary"]=auxiliary
                spec["change"]="Recover two missing repacked libraries from another retained setup, checked against all original ordered digests."
            elif n==10:
                src=(HERE/spec["source"]).read_text()
                old="try (PrometheusMeterRegistry registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT)) {"
                marker='System.out.println(scenario + "_registration_failures=" + rejections.get());\n        }'
                if src.count(old)!=1 or src.count(marker)!=1:raise ValueError("unexpected conventional fixture")
                src=src.replace(old,"PrometheusMeterRegistry registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);\n        try {")
                src=src.replace(marker,marker+" finally {\n            registry.close();\n        }")
                dst=HERE/"adaptive/P10.java";dst.parent.mkdir(exist_ok=True);dst.write_text(src)
                spec.update(source=str(dst.relative_to(HERE)),sourceSha256=sha(dst),
                            change="Close the real registry in finally. The frozen version incorrectly assumed it implemented AutoCloseable.")
            else:
                recipe=Path(INPUTS[11]["setup"]).parent/"consumer_runtime.py"
                spec.update(recipe=str(recipe),recipeSha256=sha(ROOT/recipe),expectedDeployment=graphs,
                            change="Run the existing original consumer build on its prepared offline operation with CASE_JARS_TO. Bind every ordered runtime entry before running the unchanged caller.")
            target=HERE/"tasks"/group/f"{n:02}.json";register.write(target,spec)
            old=next(r for r in manifest["rows"] if r["row"]==f"{arm}-{n:02}")
            job=copy.deepcopy(old["override"])
            job.update(title=f"Recover the {arm} observation for Java transfer position {n}",
                       description=spec['change']+" The first collector receipt and the original statement remain attached.",
                       outputs=[f"{register.REL}/measurements/{group}/{n:02}"])
            worker="adaptive_imaging.py" if n==12 else "execute.py"
            job["steps"]=[{"name":"Apply the registered repair and repeat the original observation","phase":"other",
                          "run":f"python3 {register.REL}/{worker} {target.relative_to(ROOT)} {sha(target)}"}]
            if n==12:
                job.update(needs=[{"readiness":im["key"]}],resources={"cpus":2,"memory":"4G","duration":"12m"})
            jobs.append({"row":f"{group}-{n:02}","override":job})
        manifest.update(batch="java-pr-proof-transfer-20-"+group,created="2026-12-05T03:00:00Z",rows=jobs,
                        title="Recovered original inputs and conventional observers after the first ledger")
        register.write(HERE/f"{group}.manifest.json",manifest)


if __name__=="__main__":generate()
