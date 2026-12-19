"""Cost of returning to one saved question in a worktree with many large answers."""
import json
import os
from pathlib import Path
from resource import getrusage, RUSAGE_CHILDREN
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_history import HISTORY_QUESTIONS, encode, require, sample, timed


def measure(binary, home):
    env = dict(PATH="/usr/bin:/bin", HOME=str(home), TMPDIR=str(home),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
    repo = home / "project"
    subprocess.run(["git", "init", "-q", repo], env=env, cwd=home, check=True)

    def run(*args):
        return subprocess.check_output([binary, *args], cwd=repo, env=env)

    root = repo / ".itl"
    h = sample("b")
    (root / "projects/checks/fixtures").mkdir(parents=True)
    (root / "projects/checks/fixtures/records.jsonl").write_bytes(h.export())
    (root / "project.toml").write_text('schema="itl-project/v1"\n[projects.checks]\nfixture="records.jsonl"\n'
                                       f'sha256="{h.revision}"\n')
    (root / "questions").mkdir()
    (root / "questions/outcomes.json").write_bytes(encode(HISTORY_QUESTIONS["outcomes"]))
    request = ("ask", "global/outcomes", "--project", "checks")
    saved = json.loads(timed("save", run, *request, "--save", "original", "--json"))
    directory = Path(json.loads(run("questions", "inspect", "--json"))["paths"]["answers"])
    original = directory / "original.json"
    for i in range(31):
        path = shutil.copyfile(original, directory / f"prior-{i}.json")
        path.chmod(0o600)
        os.utime(path, (1, 1))
    print(32 * original.stat().st_size, "bytes in 32 separate local files")
    listing = ("questions", "private", "--json")
    full = timed("full listing", run, *listing)
    recent = timed("one recent answer", run, *listing, "--recent", "1")
    print(len(full), len(recent), "listing bytes")
    require(json.loads(recent)["answers"] == json.loads(full)["answers"][:1]
            and json.loads(recent)["omitted"] == 31, "incorrect latest answer")
    resume = timed("replay and resume", run, "questions", "resume", "original", "--draft", "trial",
                   "--pin", saved["saved"]["sha256"], "--json")
    expected = saved["results"][0]["result_sha256"]
    require(json.loads(resume)["resumed"]["result_sha256"] == expected, "resume did not match")
    again = timed("new ask", run, *request, "--draft", "trial", "--json")
    require(json.loads(again)["results"][0]["result_sha256"] == expected, "draft changed the result")
    print(expected, "peak child KiB on Linux", getrusage(RUSAGE_CHILDREN).ru_maxrss)


if __name__ == "__main__":
    with TemporaryDirectory() as home:
        measure(Path(sys.argv[1]).resolve(), Path(home))
