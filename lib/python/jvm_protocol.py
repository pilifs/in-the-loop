"""Live finite protocol runs. Registered historical jobs keep their pinned model runner."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def run(checker, directory, jdk, jar, arguments, seconds=120):
    """Return the registered TLC exit, raw output and exact text dump for independent exploration."""
    directory = Path(directory).resolve()
    config, module = arguments[-2:]
    if arguments != ["-workers","1","-fp","0","-metadir","metadata","-dump","reachable.txt","-config",config,module]:
        raise ValueError("expected a registered finite TLC exploration")
    if any(Path(p).name != p for p in (config, module)) or not module.endswith(".tla") or not config.endswith(".cfg"):
        raise ValueError("expected case-owned model files")
    if list(directory.glob("reachable.txt*")) or (directory / "metadata").exists():
        raise ValueError("state exploration needs a fresh directory")
    env = {k:v for k,v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS","JDK_JAVA_OPTIONS","_JAVA_OPTIONS","CLASSPATH")}
    env.update(JAVA_HOME=str(Path(jdk).resolve()), TLA2TOOLS_JAR=str(Path(jar).resolve()), JVMCONTRACT_JAVA_OPTS="-Xmx384m")
    cmd = [str(Path(checker).resolve()), "tlc", module, "--config", config, "--protocol", "--dump-states", "reachable.txt",
           "--timeout", str(seconds), "--json"]
    proc = subprocess.run(cmd, cwd=directory, env=env, capture_output=True, timeout=seconds+10)
    if not proc.stdout:
        raise ValueError(proc.stderr.decode(errors="replace")[-400:] or "no TLC record")
    record = json.loads(proc.stdout)
    if (record.get("schema") != "jvmcontract-tlc-dump/v1" or record.get("arguments") != arguments
            or record.get("exitCode") is None):
        raise ValueError("state exploration did not execute the registered TLC command")
    states = list(directory.glob("reachable.txt*"))
    if len(states) != 1:
        raise ValueError("expected one state dump")
    raw = states[0].read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["sha256"] or len(raw) != record["bytes"]:
        raise ValueError("state dump differs from the checker's record")
    return record["exitCode"], record["output"], raw.decode()
