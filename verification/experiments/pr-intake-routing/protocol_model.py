"""Execute the registered abstract protocol and retain TLC's complete state dump for publication."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
from project_evidence import digest, load, within, write
from project_protocol import configuration, exploration


def main(directory, seal, *, jdk=None):
    registration = directory / "protocol-question.json"
    if digest(registration.read_bytes()) != seal:
        raise ValueError("the submitted protocol question changed")
    req = load(registration)
    job = os.environ["VERIFY_JOB_ID"]
    out = directory / "model-runs" / job
    out.mkdir(parents=True, exist_ok=False)
    result = {"job": job, "url": req["url"], "assessment": req["assessment"], "registrationSha256": seal}
    operation = "bind the registered model, configuration, TLC and JDK"
    try:
        for name, sha in req["inputs"].items():
            if digest(within(ROOT, name).read_bytes()) != sha:
                raise ValueError("registered model input differs: " + name)
        if jdk is None:
            handoff_path = directory / "handoff.json"
            handoff = load(handoff_path if handoff_path.is_file() else directory.parents[1] / "handoff.json")
            jdk = Path(handoff["jdk"]["path"]).expanduser()
        jar = Path(os.environ.get("TLA2TOOLS_JAR") or "~/tools/tla2tools.jar").expanduser()
        result.update(toolSha256=digest(jar.read_bytes()), jdkReleaseSha256=digest((jdk / "release").read_bytes()))
        if result["toolSha256"] != req["toolSha256"] or result["jdkReleaseSha256"] != req["jdkReleaseSha256"]:
            raise ValueError("the registered TLC or Java runtime differs")
        args = configuration(req, within(directory, req["config"]).read_text())
        if args != req["arguments"]:
            raise ValueError("the exhaustive command changed")
        result["arguments"] = args
        operation = "run TLC over the entire registered state space"
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in (req["module"], req["config"]):
                shutil.copyfile(within(directory, name), work / name)
            cmd = [jdk / "bin/java", "-Xmx384m", "-XX:+UseParallelGC", "-cp", jar, "tlc2.TLC", *args]
            clean = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS", "CLASSPATH")}
            run = subprocess.run(cmd, cwd=work, env=clean, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
            result["exitCode"] = run.returncode
            (out / "tlc-output.txt").write_text(run.stdout)
            print(run.stdout, flush=True)
            operation = "read every distinct state and check the independent reachability controls"
            dumps = list(work.glob("reachable.txt*"))
            if len(dumps) != 1:
                raise ValueError("TLC did not write one registered state dump")
            shutil.copyfile(dumps[0], out / "states.txt")
            result["exploration"] = exploration(req, run.stdout, (out / "states.txt").read_text(), run.returncode)
    except Exception as exc:
        result["firstOperation"] = operation + ": " + str(exc)
        raise
    finally:
        write(out / "result.json", result)


if __name__ == "__main__":
    main(within(ROOT, sys.argv[1]), sys.argv[2])
