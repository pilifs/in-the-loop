"""Diagnose the assertion controls using an independent primitive-only input and the pinned stock package."""
import json
import os
from pathlib import Path
import sys
import tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from execute import dep, dump, invoke, run_stock

job=os.environ["VERIFY_JOB_ID"]
out={"position":0,"job":job,"status":"open","profiles":{},"sourceSha256":dep.sha(HERE/"ReachCalibration.java")}
jdk=Path("/home/filip/.sdkman/candidates/java/21.0.13.0+9-tem")
with tempfile.TemporaryDirectory() as tmp:
    for release in ("8","17"):
        classes=Path(tmp)/release
        classes.mkdir()
        compile_result=invoke([jdk/"bin/javac","-proc:none","-g","--release",release,"-d",classes,HERE/"ReachCalibration.java"])
        if compile_result["exit"]:raise RuntimeError(compile_result["stderr"])
        record={"classSha256":dep.sha(classes/"ReachCalibration.class"),"calls":{},"stock":{}}
        out["profiles"][release]=record
        for role,mode in (("check","true"),("falseControl","false")):
            record["calls"][role]=invoke([jdk/"bin/java","-ea","-cp",classes,"ReachCalibration",mode])
            record["stock"][role]=run_stock("ReachCalibration",[classes],"ReachCalibration."+role)
        if record["calls"]["check"]["exit"] or not record["calls"]["falseControl"]["exit"]:
            raise ValueError("off-cohort original JVM did not discriminate both controls")
    out["status"]="complete"
dump(HERE.parent/"measurements/calibration/00"/job/"result.json",out)
print([(version, {k:v["exit"] for k,v in row["stock"].items()}) for version,row in out["profiles"].items()])
