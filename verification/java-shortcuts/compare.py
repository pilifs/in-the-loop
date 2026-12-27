"""Q126. The only mode which starts a checker is a verification job."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from fixtures import CASES, digest, jvm, tools, write


def commands(case, trial):
    common = ["--unwind", "16", "--max-array-length", "8", "--gaps", "strict", "--timeout", "75", "--json"]
    if case == "setter":
        args = ["--classes", "classes/before", "--engine", "native", *common]
        caller = ["prove", "obs.M#m", "--assert", "result", *args]
        yield "lemma", ["prove", "obs.Account#setLevel", "--writes", "this.level",
                        "--assert", "this.level == v", *args]
        yield "ordinary", [*caller, "--lemmas", "level.contract"]
        yield "direct", caller
        if trial == "a":
            yield "both", [*caller, "--lemmas", "both.contract"]
    else:
        method = "obs.M#price" if case == "price" else "obs.M#m"
        args = ["equivalence", "--target", method, "--engine", "jbmc", *common, "--before", "classes/before",
                "--after", "classes/after"]
        yield "ordinary", args
        yield "direct", [*args, "--no-shared-callees"]
        if trial == "a":
            yield "same", [*args[:-1], "classes/same"]
            if case in ("bad", "inverse", "init"):
                yield "control", [*args[:-1], "classes/control"]


def check(name, arguments):
    # Keep the actual proof wire, including its text, even when the process cannot give a verdict.
    folder = Path("checks", name)
    folder.mkdir(parents=True)
    args = ["jvmcontract", *arguments, "--work", str(folder / "work")]
    private = (Path("scratch") / name).absolute()
    env = dict(os.environ)
    for key in ("HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "TMPDIR"):
        path = private / key
        path.mkdir(parents=True)
        env[key] = str(path)
    for key in ("CLASSPATH", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS", "JVMCONTRACT_TRANSCRIPTS"):
        env.pop(key, None)
    raw = folder / "answer.json"
    with raw.open("wb") as stdout, (folder / "stderr.txt").open("wb") as stderr:
        result = subprocess.run(["timeout", "-k", "4s", "105s", *args], env=env, stdout=stdout, stderr=stderr)
    row = dict(command=args, exit=result.returncode, answer=digest(raw), outcome="no answer")
    try:
        answer = json.loads(raw.read_bytes())
        if arguments[0] == "prove":
            answer, = answer
        verdict = answer["verdict"]
        if (verdict in ("verified", "violation", "unverifiable")
                and result.returncode == (0 if verdict == "verified" else 1)):
            row.update(outcome=verdict, target=answer["target"], shared=answer.get("shared", []),
                       proof=answer.get("proof"), problem=answer.get("problem"))
            if "--cache" in arguments:
                row["cacheBypassed"] = next((line for line in answer["output"].splitlines()
                                             if "outside the cached method closures" in line), None)
            write(folder / "answer.txt", answer["output"])
    except (ValueError, TypeError, KeyError):
        row["outcome"] = "invalid answer"
    print(name, "exit", result.returncode, row["outcome"], flush=True)
    return row


def job(case, trial, *, directory="q126", build=jvm, plan=commands):
    if not all(os.environ.get(key) for key in ("VERIFY_JOB_ID", "VERIFY_SOURCE_COMMIT", "JVMCONTRACT_LIB_TREE", "JVMCONTRACT")):
        raise SystemExit("requires the queue's verification adapter")
    out = Path(directory).resolve()
    evidence = out / "evidence"
    evidence.mkdir(parents=True)
    os.chdir(evidence)
    witness = build(case, controls=trial == "a")
    requests = list(plan(case, trial))
    versions = tools("jvmcontract", *(["jbmc"] if any("jbmc" in args for _, args in requests) else []))
    if versions["jvmcontract"]["sha256"] != digest(Path(os.environ["JVMCONTRACT"])):
        raise SystemExit("wrong checker on PATH")
    # Bind the checker's JDK without disclosing a host-specific installation path.
    home = os.environ.get("JAVA_HOME")
    versions["JAVA_HOME"] = ({part: digest(path) if (path := Path(home, part)).is_file() else None
                              for part in ("bin/java", "release")} if home else None)
    record = dict(job=os.environ["VERIFY_JOB_ID"], revision=os.environ["VERIFY_SOURCE_COMMIT"],
                  libTree=os.environ["JVMCONTRACT_LIB_TREE"], tools=versions, trial=trial, jvm=witness, checks={})
    for name, args in requests:
        record["checks"][name] = check(name, args)
    with tarfile.open(out / "evidence.tar.gz", "w:gz") as bundle:
        for path in sorted(Path(".").rglob("*")):
            if path.parts[0] == "scratch" or path.parts[2:4] in (("work", "jdk"), ("work", "models")):
                continue
            if not path.is_symlink() and path.is_file():
                bundle.add(path, recursive=False)
    record["bundle"] = digest(out / "evidence.tar.gz")
    write(out / "index.json", json.dumps(record, indent=2) + "\n")
    if any(r["outcome"] in ("invalid answer", "no answer") for r in record["checks"].values()):
        raise SystemExit("incomplete checker evidence")
    return record


if __name__ == "__main__":
    if sys.argv[1:] == ["--plan"]:
        print(json.dumps({f"{case}-{trial}": dict(commands(case, trial))
                          for case in CASES for trial in "ab"}, indent=2))
    elif len(sys.argv) == 4 and sys.argv[1] == "--job" and sys.argv[2] in CASES and sys.argv[3] in ("a", "b"):
        job(*sys.argv[2:])
    else:
        raise SystemExit("use --plan to inspect the commands without starting a checker")
