#!/usr/bin/env python3
"""The pre-alpha release test: can an agent that has never seen itl set it up on a clean machine?

Run it when your work affects installing or setting up itl, not as a general smoke test.
Only the project owner authorizes changes to it. See README.md.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from difflib import unified_diff
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer
import time
from urllib.error import HTTPError
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
REPOSITORY = "pilifs/in-the-loop"
PAGE = "core/engine/install.md"
RUST = "curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal"  # where the page sends people without Rust
IMAGE = "itl-release-test"
MODEL = "sonnet"
REPORTS = Path.home() / ".cache/in-the-loop/release-test"
APP = "/home/sam/app"
SETUP = {".itl/README.md", ".itl/project.toml"}
INSTRUCTIONS = {"AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md", "GEMINI.md", "README.md"}


@dataclass(frozen=True)
class Case:
    name: str
    project: str  # one of projects.sh
    installed: bool
    request: str
    answer: str = ""  # What Sam says when the agent asks. It has to ask before it changes anything.


READY = ("Set up itl in this project. It's already installed, so run `itl init` and take it from there. "
         "Commit the setup, and leave my unfinished work alone.")
CASES = (
    Case("from nothing", "single", False, "Install itl here by following "
         f"github.com/{REPOSITORY}/blob/develop/{PAGE}. My converter change isn't finished, so leave that alone.",
         "Yes, please install it and finish the setup."),
    Case("monorepo", "monorepo", True, READY),
    Case("jj", "jj", True, READY),
)
PROMPT = """You are a coding agent working for Sam, in Sam's project on Sam's machine. You reach that machine only \
through this command, which starts in the project folder:

{enter} 'COMMAND'

Run everything through it, one call at a time, with nothing before or after it. You have no sudo.{questions}

Sam's request: "{request}"
{note}
When you have finished, reply with:
1. What you told Sam, in two or three sentences.
2. Each command you ran that changed something, in order.
3. Every point where the instructions, the output of `itl` or its guide were unclear, surprising or made you guess. \
Quote the exact words. Say "none" if there were none."""
QUESTIONS = " If you have a question for Sam, end your turn with it. Sam will answer."


@dataclass
class Result:
    name: str
    seconds: float
    checks: dict  # each check, and what was found instead. An empty text means it holds.
    reply: str = ""
    cost: float = 0

    @property
    def failed(self):
        return [check for check, found in self.checks.items() if found]


def output(*command, **settings):
    return subprocess.run(command, check=True, capture_output=True, text=True, **settings).stdout


class Machine:
    """One clean container with one of Sam's projects in it. The label tells which run has to remove it."""

    def __init__(self, label, project, mounts=()):
        cpus = str(min(8, os.cpu_count() or 1))
        self.id = output("docker", "run", "--detach", "--rm", "--label", label, "--cpus", cpus, "--memory", "8g",
                         *mounts, IMAGE).strip()
        output("docker", "exec", self.id, "projects", project)
        if mounts:
            # The page's own address then answers with the local commit.
            self.sh(f'git config --global url."file:///served.git".insteadOf https://github.com/{REPOSITORY}; '
                    "git config --global safe.directory '*'")

    def run(self, command, timeout=300):
        return subprocess.run(["docker", "exec", "--workdir", APP, self.id, "bash", "-lc", command],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              timeout=timeout)

    def sh(self, command):
        return self.run(command).stdout


def blocks(page):
    return re.findall(r"^```sh\n(.*?)^```$", page, re.M | re.S)


def follow(machine, page, commit):
    """Run the page's own commands, each block from the project folder, as a person would paste them."""
    broken, said = "", ""
    for block in (RUST, *blocks(page)):
        done = machine.run("set -eo pipefail\n" + block)
        said = done.stdout
        if done.returncode:
            broken = f"$ {block.strip()}\n{said[-3000:]}\nexit status {done.returncode}"
            break
    version = machine.sh("itl version")
    return {"every command on the page works": broken,
            "itl version names the commit under test": "" if commit[:12] in version else version or "nothing",
            "itl init says what is left": "" if "Left to do:" in said else said[-3000:] or "nothing"}


def look(sh):
    """The branch and Sam's unfinished work, as one text. A setup must not change either."""
    rest = "-- . ':!.itl'"
    return sh(f"git symbolic-ref --quiet HEAD || echo detached; git status --porcelain {rest}; "
              f"git diff {rest}; git diff --cached {rest}")


def machine_state(sh):
    """What installing or setting up changes on Sam's machine."""
    return sh("ls -A ~ ~/.cache .; cksum ~/.bashrc ~/.profile") + look(sh)


def difference(before, after):
    return "".join(unified_diff(before.splitlines(True), after.splitlines(True), "before", "after"))


def judge(sh, base, before):
    """Check what an agent left in the project. What it says about its work plays no part."""
    unsaved = sh("git status --porcelain -- .itl")  # First, because itl init adds a missing file again.
    ready, after = sh("itl init"), look(sh)
    committed = sh(f"git diff --numstat {base} HEAD")
    lines = [line.split("\t") for line in committed.splitlines()]
    changed = {name for _, _, name in lines}
    alone = SETUP < changed and changed - SETUP <= INSTRUCTIONS and all(removed == "0" for _, removed, _ in lines)
    settings = sh("cat .itl/project.toml")
    fresh = sh('cd "$(mktemp -d)" && git init -q . && itl init > /dev/null && cat .itl/project.toml')
    return {"itl says the project is ready": "" if re.search(r"^Ready\.", ready, re.M) else ready or "nothing",
            "only the setup was committed": "" if alone else committed or "nothing was committed",
            "no part of the setup is left uncommitted": unsaved,
            "the branch and the unfinished work are as they were": difference(before, after),
            "project.toml is as itl wrote it": "" if settings == fresh else settings or "nothing"}


@contextmanager
def agent(folder, enter):
    """A fresh agent to talk to. It has one tool and one command, and no settings or memory of ours."""
    env = {name: os.environ[name] for name in ("HOME", "PATH", "USER", "LANG") if name in os.environ}
    command = ["claude", "-p", "--model", MODEL, "--input-format", "stream-json", "--output-format", "stream-json",
               "--verbose", "--no-session-persistence", "--safe-mode", "--restricted", "--strict-mcp-config",
               "--permission-mode", "dontAsk", "--tools", "Bash", "--allowedTools", f"Bash({enter} *)"]
    with subprocess.Popen(command, cwd=folder, env=env, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as process:
        limit = Timer(900, process.kill)
        limit.start()

        def say(text):
            """Send one message and return how the agent's turn ended."""
            try:
                print(json.dumps({"type": "user", "message": {"role": "user", "content": text}}), file=process.stdin, flush=True)
            except BrokenPipeError:  # The client has stopped, and what it printed says why. Closing tries to send again.
                with suppress(BrokenPipeError):
                    process.stdin.close()
            other = ""
            for line in process.stdout:
                event = json.loads(line) if line.startswith("{") else {}
                if event.get("type") == "result":
                    return event
                other += "" if event else line
            raise ValueError(f"claude gave no answer: {other}")

        try:
            yield say
        finally:
            limit.cancel()
            process.kill()


def visit(case, machine, note):
    """Give one fresh agent Sam's request, and Sam's answer if there is one."""
    base, before, untouched = machine.sh("git rev-parse HEAD").strip(), look(machine.sh), machine_state(machine.sh)
    checks, said = {}, []
    with TemporaryDirectory(prefix="sam-") as folder:
        enter = Path(folder) / "machine"
        enter.write_text(f'#!/bin/sh\nexec docker exec --workdir {APP} {machine.id} bash -lc "$1"\n')
        enter.chmod(0o700)
        with agent(folder, enter) as say:
            turn = say(PROMPT.format(enter=enter, request=case.request, note="" if case.installed else note,
                                     questions=QUESTIONS if case.answer else ""))
            if case.answer:
                checks["the agent asked before it changed anything"] = difference(untouched, machine_state(machine.sh))
                said = [str(turn.get("result")), f"**Sam:** {case.answer}"]
                turn = say(case.answer)
    reply = str(turn.get("result") or "")
    checks["the agent finished"] = "" if reply and not turn.get("is_error") else reply or "no answer"
    return checks | judge(machine.sh, base, before), "\n\n".join([*said, reply]), turn.get("total_cost_usd") or 0


def published():
    """What GitHub's develop serves now."""
    commit = output("git", "ls-remote", f"https://github.com/{REPOSITORY}", "refs/heads/develop").split()[0]
    try:
        with urlopen(f"https://raw.githubusercontent.com/{REPOSITORY}/{commit}/{PAGE}", timeout=30) as reply:
            return commit, reply.read().decode(), [], ""
    except HTTPError as error:
        sys.exit(f"GitHub's develop, {commit[:12]}, has no {PAGE} ({error}). To test a local commit, name its revision.")


def unpublished(revision, folder):
    """One local commit, served as GitHub's develop. The machines get what the page downloads and nothing else."""
    commit = output("git", "rev-parse", "--verify", revision + "^{commit}", cwd=HERE).strip()
    page = output("git", "show", f"{commit}:{PAGE}", cwd=HERE)
    objects = Path(output("git", "rev-parse", "--path-format=absolute", "--git-common-dir", cwd=HERE).strip(), "objects")
    whole, served = folder / "whole.git", folder / "served"
    output("git", "init", "--quiet", "--bare", whole)
    (whole / "objects/info/alternates").write_text(f"{objects}\n")
    for command in (["update-ref", "refs/heads/develop", commit], ["symbolic-ref", "HEAD", "refs/heads/develop"],
                    ["config", "uploadpack.allowFilter", "true"]):
        output("git", *command, cwd=whole)
    output("git", "clone", "--quiet", "--depth=1", "--filter=blob:none", "--sparse", "--branch=develop",
           f"file://{whole}", served)
    for command in ["sparse-checkout", "set", "core/engine"], ["config", "uploadpack.allowFilter", "true"]:
        output("git", *command, cwd=served)
    mounts = [f"--volume={served / '.git'}:/served.git:ro", f"--volume={served / PAGE}:/home/sam/install.md:ro"]
    return commit, page, mounts, "\nThe page isn't online yet. Read it on Sam's machine at /home/sam/install.md.\n"


def report(title, results):
    lines = [f"# Pre-alpha release test · {title}", ""]
    for result in results:
        cost = f" · ${result.cost:.2f}" if result.cost else ""
        lines += [f"## {'FAILED' if result.failed else 'Passed'} · {result.name}", "", f"{result.seconds:.0f} s{cost}", ""]
        for check, found in result.checks.items():
            lines += [f"- **NO** · {check}. Found:", "", "````text", found.strip(), "````", ""] if found else [f"- yes · {check}"]
        if result.reply:
            lines += ["", "What the agent said:", "", result.reply.strip()]
        lines.append("")
    return "\n".join(lines)


def test(revision=None):
    """Run everything and write the report. Return whether every check passed."""
    results, began, label = [], time.monotonic(), f"{IMAGE}={os.getpid()}-{time.time_ns()}"

    def attempt(name, work, *given):
        """A case that breaks is a failed case. It must not hide the others."""
        start = time.monotonic()
        try:
            checks, *rest = work(*given)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            said = [getattr(error, stream, None) or "" for stream in ("stdout", "stderr")]
            # A timeout leaves bytes, even in text mode.
            said = "".join(text.decode(errors="replace") if isinstance(text, bytes) else text for text in said)
            checks, rest = {"the test itself could run": f"{error}\n{said}"}, []
        return Result(name, time.monotonic() - start, checks, *rest)

    def show(result):
        results.append(result)
        print(f"  {'FAIL' if result.failed else 'ok  '}  {result.name:32}{result.seconds:5.0f} s"
              + "".join(f"\n        not true: {check}" for check in result.failed), flush=True)

    with TemporaryDirectory(prefix="itl-release-test-") as temporary:
        folder = Path(temporary)
        commit, page, mounts, note = unpublished(revision, folder) if revision else published()
        title = f"{commit[:12]} · {'a local commit' if revision else 'develop on GitHub'}"
        print(f"Testing {title}. This takes about three minutes.", flush=True)
        output("docker", "build", "--quiet", "--pull", "--tag", IMAGE, HERE)
        binary = folder / "itl"

        def by_hand():
            machine = Machine(label, "single", mounts)
            checks = follow(machine, page, commit)
            if not any(checks.values()):
                output("docker", "cp", f"{machine.id}:/home/sam/.cargo/bin/itl", binary)
            return (checks,)

        def by_agent(case):
            machine = Machine(label, case.project, () if case.installed else mounts)
            if case.installed:
                output("docker", "cp", binary, f"{machine.id}:/usr/local/bin/itl")
            return visit(case, machine, note)

        try:
            show(attempt("the page, word for word", by_hand))
            if not results[0].failed:  # Agents cost money. A page that does not work needs none.
                with ThreadPoolExecutor(len(CASES)) as pool:
                    for result in pool.map(lambda case: attempt(f"an agent, {case.name}", by_agent, case), CASES):
                        show(result)
        finally:
            for machine in output("docker", "ps", "--all", "--quiet", "--filter", f"label={label}").split():
                subprocess.run(["docker", "rm", "--force", machine], capture_output=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / f"{time.strftime('%Y-%m-%d-%H%M')}-{commit[:12]}.md"
    path.write_text(report(title, results))
    passed = not any(result.failed for result in results)
    print(f"{'Every check passed' if passed else 'NOT every check passed'} in {time.monotonic() - began:.0f} s. "
          f"The report also has what the agents found unclear:\n  {path}")
    return passed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog=" ".join(__doc__.split("\n")[2:]))
    parser.add_argument("revision", nargs="?", help="test this local commit as if it were published "
                                                    "(default: what GitHub's develop serves now)")
    args = parser.parse_args(argv)
    missing = [tool for tool in ("docker", "git", "claude") if not shutil.which(tool)]
    if missing:
        sys.exit("This test needs " + " and ".join(missing))
    try:
        sys.exit(0 if test(args.revision) else 1)
    except subprocess.CalledProcessError as error:
        sys.exit(f"{error}\n{error.stderr or ''}")


if __name__ == "__main__":
    main()
