"""Independent JVM controls for the decoder, without repeating its checker call."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(HERE.parent))
from backlog_product import check
from intake import require, sha

jdk = Path.home()/".sdkman/candidates/java/21.0.13.0+9-tem"
classes = ROOT/"examples/341-utf8-chunk-boundaries"
product = check()
out = HERE.parent/"runs"/"decoder-control"
out.mkdir(parents=True)
with tempfile.TemporaryDirectory() as temp:
    files = sorted((classes/"both").rglob("*.java"))+sorted((classes/"separate").rglob("*.java"))
    subprocess.run([jdk/"bin/javac","-parameters","-d",temp,*files,HERE/"Residual.java"],check=True)
    rows = subprocess.run([jdk/"bin/java","-cp",temp,"chunks.Residual"],check=True,
                          text=True,capture_output=True).stdout.splitlines()
    require(len(rows)==79 and rows[-1]=="slices=78 masks=2048 eof=5578 badText=5448 rejectedExtra=true","wrong controls")
    seen = {(int(x.split()[1]),int(x.split()[2])) for x in rows[:-1]}
    require(seen=={(i,j) for i in range(12) for j in range(i+1,13)}, "missing UTF-8 slice")
    result = dict(job=os.environ["VERIFY_JOB_ID"],source=os.environ["VERIFY_SOURCE_COMMIT"],
                  product=product,release=sha(jdk/"release"),inputs={str(p.relative_to(ROOT)):sha(p) for p in files},
                  slices=rows[:-1],totals=rows[-1])
    (out/"control.json").write_text(json.dumps(result,indent=2)+"\n")
