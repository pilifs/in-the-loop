"""Recompute the picker's answers from the two public tables for each section outage and single return."""
from collections import Counter
import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def source(table):
    with (HERE / "sources" / table).open(encoding="utf-8", newline="") as stream:
        for line, fields in enumerate(csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE), 1):
            if fields and not fields[0].startswith("#"):
                yield line, fields


def control():
    rows = {f"row/{n}": (fields[0].split(","), fields[2]) for n, fields in source("zone1970.tab")}
    plans = {code: [key for key, (members, _) in rows.items() if code in members]
             for _, (code, _) in source("iso3166.tab")}
    assert (len(plans), len(rows), sum(map(len, plans.values()))) == (249, 312, 423)
    assert {code for code, keys in plans.items() if not keys} == {"BV", "HM"}
    return plans, rows


def verify(table, areas, rule, plans, rows):
    values = {key: zone.split("/")[0] for key, (_, zone) in rows.items()}
    hidden = [key for area in areas for key, value in values.items() if value == area]
    assert table["total"] == len(plans)
    assert table["view"]["without"] == hidden
    assert table["roster"] == [code for code, plan in plans.items() if set(hidden).intersection(plan)]
    for key, ref in table["citations"].items():
        assert ref["source"] == "zone1970.tab:" + key.split("/")[1] + " " + rows[key][1]
        assert ref["value"] == ref["origin"] == values[key]

    def reading(code, absent):
        plan = plans[code]
        visible = [k for k in plan if k not in absent]
        if rule in ("complete", "both") and len(visible) < len(plan):
            first = next(k for k in plan if k in absent)
            return "incomplete", None, first + " · withheld"
        if rule == "complete":
            return "covered", None, None
        sections = {values[k] for k in visible}
        if len(sections) > 1:
            return "unresolved", None, "conflicting observations"
        if not sections:
            return "unresolved", None, "0 independent sources, need 1"
        return "determined", sections.pop(), None

    def verdict(row):
        return row["state"], row.get("value"), row["reason"]

    def supported(answer):
        return answer[0] in {"covered", "determined"}

    for key, trial in zip(hidden, table["trials"], strict=True):
        assert trial["restore"] == key
        assert [hit["case"] for hit in trial["cases"]] == [code for code in plans if code in rows[key][0]]
        effects = Counter()
        for hit in trial["cases"]:
            code = hit["case"]
            case = table["cases"][code]
            assert case["current"]["inputs"] == plans[code]
            before, intact = reading(code, hidden), reading(code, ())
            after = reading(code, set(hidden) - {key})
            assert verdict(case["current"]) == before and verdict(case["intact"]) == intact
            assert verdict(hit["after"]) == after, (key, code)
            if supported(before):
                effect = "retained" if supported(after) else "lost"
            elif supported(after):
                effect = "restored" if intact == after else "provisional"
            else:
                effect = "unsupported"
            assert hit["change"] == effect, (key, code)
            effects[effect] += 1
        assert trial["counts"] == dict(effects)
    counts = {t["restore"]: t["counts"].get("restored", 0) for t in table["trials"]}
    best = max(counts.values())
    assert table["summary"]["leaders"] == [key for key in counts if counts[key] == best]
    print(areas, rule, len(hidden), "trials", table["summary"]["leaders"], best,
          table["summary"]["distinct_cases"])


def check_outages(report, plans, rows):
    sections = {k: zone.split("/")[0] for k, (_, zone) in rows.items()}
    areas = dict.fromkeys(sections.values())
    table = report["origin_impact"]
    assert table["summary"]["lost"] == dict(maximum=55, origins=["Africa"])
    assert table["summary"]["gained"]["maximum"] == 3
    assert set(table["summary"]["gained"]["origins"]) == {"America", "Pacific"}
    for origin, trial in zip(areas, table["trials"], strict=True):
        assert trial["origin"] == origin
        removed = {k for k, area in sections.items() if area == origin}
        assert len(removed) == trial["records"]
        affected = [code for code, keys in plans.items() if not removed.isdisjoint(keys)]
        for code, hit in zip(affected, trial["cases"], strict=True):
            keys = plans[code]
            before = {sections[k] for k in keys}
            after = before - {origin}
            assert hit["case"] == code and hit["withdrawn"] == [k for k in keys if k in removed]
            if len(after) == 1:
                assert hit["change"] == "gained"
                assert hit["after"] == dict(state="determined", value=next(iter(after)), reason=None)
            else:
                assert hit["change"] == ("unsupported" if after else "lost")
                reason = "conflicting observations" if after else "0 independent sources, need 1"
                assert hit["after"] == dict(state="unresolved", reason=reason)
            if len(after) <= 1:
                assert hit["alone"] == [k for k in keys if k in removed and
                                        {sections[i] for i in keys if i != k} == after]


def check(binary, home):
    repo = home / "repo"
    env = dict(HOME=str(home), TMPDIR=str(home), PATH="/usr/bin:/bin",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "init", "-q", repo], cwd=home, env=env, check=True)
    (repo / ".itl").mkdir()
    (repo / ".itl/project.toml").write_bytes((HERE / "project.toml").read_bytes())
    subprocess.run(["git", "apply", "-"], input=(HERE / "section.patch").read_bytes(), cwd=repo, env=env, check=True)
    modules = home / "modules"
    modules.mkdir()
    for flag in ("--inference", "--support"):
        subprocess.run([binary, "python", flag, modules], cwd=repo, env=env, check=True)
    sys.path[:0] = [str(modules), str(HERE)]
    from itl_support import Study, decide
    from project import project

    def run(*args):
        return json.loads(subprocess.check_output([binary, *args, "--json"], cwd=repo, env=env))

    h = project()
    inventory = home / "zones.jsonl"
    inventory.write_bytes(h.export())
    subprocess.run([binary, "questions", "bind", "picker", inventory], cwd=repo, env=env, check=True)
    spec = json.loads((repo / ".itl/projects/picker/questions/section.json").read_bytes())
    study = Study(h, spec)
    plans, rows = control()
    intact = run("ask", "picker/section", "--save", "intact")["results"][0]
    assert intact["roster"] == list(plans) and intact["counts"]["determined"] == 238
    assert all(intact["cases"][key]["reason"] == "no observations" for key in ("BV", "HM"))

    grouped = run("questions", "impact", "intact", "--by-origin")
    check_outages(grouped, plans, rows)
    assert grouped["origin_impact"] == study.origin_impact()
    for code in ("CD", "VN", "CL", "BV"):
        args = ["questions", "impact", "intact", "--case", code]
        one = run(*args, "--by-origin")
        assert one["origin_impact"] == study.origin_impact(case=code)
        assert list(one["cases"]) == [code]
        if code in ("CD", "VN"):
            assert one["origin_impact"]["trials"][0]["only_together"] == {"lost": 1}
            assert run(*args)["impact"]["counts"] == {"retained": 2}

    def both(rule, visible, gaps):
        return decide({"type": "all"} if gaps else rule, visible, gaps)

    for i, areas in enumerate((["Asia"], ["Asia", "Indian"], ["America"])):
        view = [arg for area in areas for arg in ("--without-origin", area)]
        for rule in ("section", "complete"):
            query = ["ask", "picker/" + rule]
            if rule == "complete":
                query.extend(["--draft", "trial"])
            name = rule + str(i)
            answer = run(*query, *view, "--save", name)
            command = ["questions", "recovery", name, "--pin", answer["saved"]["sha256"]]
            table = run(*command, "--restore-each")["recovery"]
            verify(table, areas, rule, plans, rows)
            if rule == "section":
                assert table == study.restorations(without_origin=areas)
                inspect = ["questions", "fields", "--answer", name, "--support", "locations"]
                profile = run(*inspect)["support"]
                sections = [zone.split("/")[0] for _, zone in rows.values()]
                visible = Counter(s for s in sections if s not in areas)
                assert {b["value"]: b["count"] for b in profile["values"]} == visible
                assert profile["withheld"] == len(rows) - visible.total()
                assert profile == study.profile(without_origin=areas)
                if i == 0:
                    run(*inspect, "--complete", "--draft", "picker/complete", "trial")
                    focus = run(*command, "--id", "row/40")["recovery"]
                    assert focus["trials"][0]["counts"] == {"restored": 4, "lost": 1}
                    assert table["summary"]["leaders"] == ["row/305"]
                    assert table["summary"]["mixed"] == ["row/40"]
            else:
                saved = run("questions", "challenge", "section" + str(i), "--draft", "picker/complete", "trial",
                            "--case", "TF", "--save", "held" + str(i))
                assert saved["proposal"]["result_sha256"] == answer["results"][0]["result_sha256"]
                replay = run("questions", "recovery", "held" + str(i), "--pin", saved["saved"]["sha256"],
                             "--restore-each")
                assert replay["recovery"] == table
                if i == 0:
                    subprocess.run(["git", "apply", "-"], input=(HERE / "lists.patch").read_bytes(),
                                   cwd=repo, env=env, check=True)
                adopted = run("ask", "picker/lists", *view)["results"][0]
                assert adopted["cases"] == answer["results"][0]["cases"]
                assert adopted["view_sha256"] == answer["results"][0]["view_sha256"]
        strict = study.restorations(without_origin=areas, policy=both)
        assert strict["calculation"] == "custom, unchecked"
        verify(strict, areas, "both", plans, rows)
    assert run("ask", "picker/section")["results"][0]["result_sha256"] == intact["result_sha256"]
    assert run("questions", "verify", "intact")["result_sha256"] == intact["result_sha256"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(folder))
