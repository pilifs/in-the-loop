"""Make a private offline write/reuse control with one disposable local count job."""
import argparse
from contextlib import chdir, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from event_demo import ROOT, commit, require, start
from factory_events import Events, digest, event, fields, job_events


def call(*args, timeout=15):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    require(result.returncode == 0, "fixture command failed")
    return result.stdout.decode().strip()


def utc():
    return datetime.now(timezone.utc).isoformat()


def destination(path):
    path = path.absolute()
    default = Path.home() / ".local/state"
    states = (default / "itl", Path(os.environ.get("XDG_STATE_HOME") or default) / "itl")
    require(path == path.resolve() and not any(path.is_relative_to(d.resolve()) for d in states)
            and not any((p / ".git").exists() or (p / ".jj").exists() for p in path.parents),
            "choose a new directory outside checkouts and ITL state")
    path.mkdir(mode=0o700)
    return path


def submissions(cli, worker, omit):
    """Use the real direct path. Fix only the job stamp and the independent attempt roster."""
    import pipeline
    require(pipeline.ROOT == worker == Path.cwd(), "wrong fixture submission root")
    settings = dict(isolation="none", link=[], after_collect=[], handover="off", memory_floor="0",
                    readiness_dir=str(worker.parent / "readiness"), workers=1, cpus=1, memory="1G",
                    job_memory_max="512M", disk_mode="off")
    (worker / "verification").mkdir()
    (worker / "verification/pipeline.toml").write_text("[runner]\n" + "".join(
        f"{k} = {json.dumps(v)}\n" for k, v in settings.items()))
    (worker / "items.txt").write_text("first\nsecond\n")
    args = ["submit", "--purpose", "build", "--title", "Count fixture rows",
            "--description", "Count the two synthetic rows for this offline control.",
            "--cpus", "1", "--memory", "128M", "--memory-limit", "256M", "--duration", "2s",
            "--run", "wc -l < items.txt > count.txt", "--output", "count.txt"]
    stamp = pipeline.new_id("Count fixture rows")
    calls = []
    for action, response in (("write", "wrote "), ("reuse", "already submitted ")):
        attempt = f"control-{action}"
        observer = job_events.Observation(job_events.Invocation("fixture", attempt))
        enabled = omit not in ("both", action)
        with (patch.object(pipeline, "new_id", return_value=stamp),
              patch.object(job_events, "configured", return_value=observer),
              patch.dict(os.environ, ITL_EVENT_CLI=str(cli) if enabled else ""),
              redirect_stdout(StringIO()) as output):
            require(pipeline.main(args) == 0, "fixture submission failed")
        (job, path), = pipeline.layout.jobs(worker).items()
        require(response in output.getvalue() and job in output.getvalue(), "unexpected fixture disposition")
        spec = job_events.spec_digest(json.loads(path.read_bytes()))
        calls.append(dict(ref=attempt, attempt=attempt, route="direct", job=job, due=True,
                          rows=[dict(job=job, action=action, spec=spec)]))
    require(calls[0]["job"] == job and calls[0]["rows"][0]["spec"] == spec, "reuse changed the submitted job")
    return calls


def capture(cli, out, role, imports):
    copy = Path(call(cli, "snapshot", out))
    require(copy.parent == out, "unexpected snapshot destination")
    call(cli, "replay", copy)
    head = call(cli, "impact", "--head", "--offline", copy)
    return dict(stream=copy.name, copy=copy.name, role=role, utc=utc(), status="verified",
                head=head, priorImports=imports)


def independent(calls, worker, integration, receipt, raw):
    job = receipt["id"]
    spec = job_events.spec_digest(receipt["job"]["spec"])
    require(all(c["job"] == job and c["rows"][0]["spec"] == spec for c in calls)
            and receipt["job"]["sha256"] == spec, "fixture specifications differ")
    result = dict(ref="control-receipt", job=job, stream=integration, due=True, spec=spec, receipt=digest(raw),
                  assessment="inapplicable",
                  sourceCommit=receipt["sourceCommit"], status=receipt["status"],
                  attempt=fields(receipt["attempt"], "id number previous"),
                  admittedAt=receipt["timing"]["queue"]["admittedAt"], collectedAt=receipt["collected"]["at"])
    return dict(exhaustive=True, calls=[dict(c, stream=worker) for c in calls],
                jobs=[dict(ref="control-spec", job=job, spec=spec)], results=[result])


def fixture(folder, cli, out, omit):
    # event_demo.start clears the environment and creates a private HOME,
    # XDG_STATE_HOME and Git worker. Only run this as a separate CLI.
    worker, _ = start(folder)
    os.environ.update(VERIFY_CGROUP_FILE=os.devnull, PYTHONDONTWRITEBYTECODE="1")
    state = folder / "state/itl"
    require(Path(call(cli, "path")).parent == state, "wrong worker journal root")
    # A fully omitted roster must still have a verified nonempty stream.
    Events(worker, cli).append([event("fixture", "control", "FixturePrepared", {})])
    calls = submissions(cli, worker, omit)
    job = calls[0]["job"]
    revision = commit("Count two lines", "items.txt", "verification/jobs", "verification/pipeline.toml")
    pipeline = ROOT / "jobs/pipeline.py"
    with patch.dict(os.environ, ITL_EVENT_CLI=str(cli)):
        call(sys.executable, "-B", pipeline, "run", "--rev", "HEAD", timeout=30)
    group, = job_events.progress(Events(worker, cli).read(), job)
    finish, = group["runnerFinishes"]
    require(not group["results"] and finish["status"] == "passed" and finish["stagedSha256"],
            "runner completion must be visible before collection")
    call(sys.executable, "-B", pipeline, "collect", "--json", timeout=30)
    import project_evidence
    result = project_evidence.JobOutput(worker, job)
    require(result.receipt["sourceCommit"] == revision and result.receipt["status"] == "passed"
            and int(result.output("count.txt")) == 2, "expected one successful two-line count")
    first = capture(cli, out, "worker", "excluded")
    rows = Events(worker, cli).read(offline=out / first["copy"], at=first["head"])
    expected = [c["attempt"] for c in calls if omit not in ("both", c["rows"][0]["action"])]
    require([r["data"]["attempt"] for r in rows if r["kind"] == "JobSubmitted"] == expected,
            "fixture observations differ from the requested omission")
    integration = folder / "integration"
    integration.mkdir()
    with chdir(integration):
        call("git", "init", "-q", "--template=")
        commit("Control integration")
        os.environ["XDG_STATE_HOME"] = str(folder / "integration-state")
        require(Path(call(cli, "path")).parent == folder / "integration-state/itl", "wrong integration journal root")
        command = [sys.executable, "-IB", TOOLS / "factory_events.py", "--itl", cli, "import-job",
                   job, "--root", worker]
        require(call(*command) == "4 new observations", "expected admission, result, storage and staging pin")
        group, = job_events.progress(Events(integration, cli).read(), job)
        require(group["results"][0]["stagedSha256"] == finish["stagedSha256"], "different collected stage")
        head = call(cli, "impact", "--head")
        require(call(*command) == "0 new observations" and call(cli, "impact", "--head") == head,
                "repeating the same import changed the journal")
        second = capture(cli, out, "integration", "known")
    os.environ["XDG_STATE_HOME"] = str(state.parent)
    require(call(cli, "impact", "--head") == first["head"], "worker changed during import")
    native = independent(calls, first["stream"], second["stream"], result.receipt, result.raw)
    return [first, second], native


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--itl", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--omit", choices=("write", "both", "none"), default="write")
    args = parser.parse_args()
    os.umask(0o077)
    cli = args.itl.resolve(strict=True)
    binary = digest(cli.read_bytes())
    out = destination(args.out)
    with tempfile.TemporaryDirectory(dir=out) as folder, chdir(out):
        streams, native = fixture(Path(folder), cli, out, args.omit)
    require(digest(cli.read_bytes()) == binary, "fixture binary changed")
    raw = json.dumps(native, sort_keys=True).encode() + b"\n"
    (out / "native.json").write_bytes(raw)
    manifest = dict(schema="itl-evidence/v1", scope={"fixture": "write-reuse/v1"}, utc=utc(),
                    binary=binary, streams=streams, native="native.json", nativeSha256=digest(raw))
    (out / "manifest.json").write_text(json.dumps(manifest, sort_keys=True) + "\n")
    print("Fixture ready. Two calls, one local count, two verified snapshots, zero additions on reimport.")


if __name__ == "__main__":
    main()
