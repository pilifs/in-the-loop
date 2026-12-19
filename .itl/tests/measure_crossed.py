"""Compare four independent answers to a crossing of two journal snapshots."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_history import sample, timed, calculate, HISTORY_QUESTIONS
from itl_inference import decode, encode, pin, require
from itl_questions import challenge, compare_frequency, crossed, evaluate


def installed(exe, views, questions, expected):
    with TemporaryDirectory() as temp:
        home = Path(temp)
        repo = home / "sample"
        env = dict(PATH="/usr/bin:/bin", HOME=temp, TMPDIR=temp, XDG_DATA_HOME=str(home / "data"),
                   XDG_STATE_HOME=str(home / "state"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
        subprocess.run(["git", "init", "-q", repo], env=env, check=True)
        project = repo / ".itl/projects/jobs"
        (project / "questions").mkdir(parents=True)
        (project / "fixtures").mkdir()
        config = 'schema = "itl-project/v1"\n'
        for name, table, h, spec in zip(("early", "late"), ("", ".inputs.late"), views, questions):
            config += f'[projects.jobs{table}]\nfixture="{name}.jsonl"\nsha256="{h.revision}"\n'
            (project / "fixtures" / (name + ".jsonl")).write_bytes(h.export())
            (project / "questions" / (name + ".json")).write_bytes(encode(spec))
        (repo / ".itl/project.toml").write_text(config)

        def call(*args, cwd=repo):
            return subprocess.check_output([exe, *args], env=env, cwd=cwd)

        answers = Path(decode(call("questions", "inspect", "--json"))["paths"]["answers"])
        files = []
        for side, name, slot in (("left", "early", "default"), ("right", "late", "late")):
            timed("save " + name, call, "ask", "jobs/" + name, "--input", slot, "--save", name)
            packet = answers / (name + ".json")
            print(name, packet.stat().st_size, "answer bytes")
            digest = pin(packet.read_bytes())
            evidence = project / "fixtures" / (name + ".jsonl")
            files.extend([f"--{side}-file", packet, f"--{side}-pin", digest, f"--{side}-inventory", evidence])
            if name == "early":
                flags = ["questions", "challenge", "--file", packet, "--pin", digest, "--inventory", evidence]
        raw = timed("standalone replay and cross", call, "questions", "compare", *files, "--cross", "--json", cwd=home)
        print(len(raw), "CLI output bytes")
        require(encode(decode(raw)["crossed"]) == encode(expected), "different installed comparison")
        option = project / "questions/late.json"
        for case in ([], ["--case", "0" * 32]):
            raw = timed("standalone challenge", call, *flags, "--with", option, *case, "--json", cwd=home)
            result = decode(raw)
            print(len(raw), "focused bytes" if case else "full bytes")
            require(result["proposal"]["result_sha256"] == expected["cells"][1]["result_sha256"],
                    "different proposal pin")


def run():
    early, late = sample('b'), sample('a')
    original = HISTORY_QUESTIONS["outcomes"]
    revised = dict(original, expected=[{"Exit": 0}, {"Exit": 1}], assumptions="Both codes accepted here.")
    print("Input bytes", len(early.export()), len(late.export()))

    def direct():
        return [calculate(history, spec, {})["result_sha256"]
                for history in (early, late) for spec in (original, revised)]

    pins = timed("four independent answers including pins", direct)
    study = timed("crossed", crossed, (early, original, {}), (late, revised, {}))
    require(pins == [r["result_sha256"] for r in study["cells"]], "different result pins")
    table, = study["tables"]
    require(list(map(len, table["by_question"])) == [256, 512]
            and list(map(len, table["by_evidence"])) == [256, 256]
            and not table["masked"] and not table["partial"], "different effects")
    print("Report bytes", len(timed("encode", encode, study)))
    same = timed("two questions on one snapshot", crossed, (late, original, {}), (late, revised, {}))
    require([r["result_sha256"] for r in same["cells"]] == pins[2:] * 2, "one snapshot differs")

    def independent():
        a, b = (evaluate(early, spec, {}) for spec in (original, revised))
        return a, b, compare_frequency(a, b)

    reference = timed("two independent readings and comparison", independent)
    trial = timed("challenge on the same ledger", challenge, early, original, {}, revised)
    for value, key in zip(reference, ("original", "proposal", "comparison")):
        require(encode(value) == encode(trial[key]), "challenge differs at " + key)
    print(next(line for line in Path("/proc/self/status").read_text().splitlines() if line.startswith("VmHWM:")))
    if len(sys.argv) == 2:
        installed(Path(sys.argv[1]).resolve(), (early, late), (original, revised), study)


if __name__ == "__main__":
    run()
