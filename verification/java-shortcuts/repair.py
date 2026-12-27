"""Regression tests for the five incorrect verifications in VF-216. Only a queue job runs the checker."""
import argparse
import json
import os
from pathlib import Path

import compare
import fixtures

HERE = Path(__file__).resolve().parent
NEIGHBORS = json.loads((HERE / "neighbors.json").read_text())
OUTPUT = Path("verification/java-shortcuts/records")
# The first trial includes all controls. Repeat the five disputed claims in fresh processes.
GROUPS = {
    **{case: [case] for case in fixtures.CASES},
    **{"repeat-" + case: [case] for case in fixtures.CASES if case != "jdk"},
    "accessors": ["ret-helper", "ret-inherited", "ret-default", "ret-static"],
    "objects": ["ret-nested", "ret-equals", "ret-object", "ret-array"],
    "values": ["ret-list", "identical-int", "identical-fields", "identical-string"],
    "receivers": ["set-keeps", "set-reads", "set-super"],
    "other-writes": ["set-static", "set-array", "set-argument"],
    "exceptions": ["exc-message", "exc-super", "exc-division", "exc-deeper"],
    "arguments": ["zero-float", "zero-to-int", "zero-deeper"],
    "classes": ["init-super", "init-deeper", "init-order", "init-throws"],
    "interfaces": ["init-iface", "init-iface-deeper", "init-iface-loop", "init-iface-order"],
    "integer-helpers": ["exc-overflow", "shared-division", "shared-loop"],
    "native-helpers": ["exc-changed", "init-instance"],
    "native-sharing": ["init-iface-loop", "exc-overflow", "init-deeper", "exc-message"],
    "cache": ["price", "ret-equals"],
}
ASSERTIONS = {"set-keeps": "result == v", "set-reads": "result", "set-super": "result",
              "set-argument": "result == 4", "set-static": "result == 3", "set-array": "result == 9"}
PRIMARY = {
    "price": ("returns 5", "returns 6"), "setter": ("returns false", None),
    "bad": ("returns 0", "throws obs.Bad"), "inverse": ("returns false", "returns true"),
    "init": ("returns 1", "returns 2"), "jdk": ("returns 0", "throws java.lang.IllegalArgumentException"),
}
# These diagnostic pairs exercise dynamic equality. The self-comparisons made on each JVM
# are controls for dispatch, not a substitute for cross-version equality in the harness.
EQUALITY = {"ret-equals", "ret-object", "ret-array", "ret-list"}


def observer(label):
    value = "M.m(x)"
    if label == "ret-nested":
        value = "M.price(x).price.cents()"
    elif label == "ret-array":
        value = "java.util.Arrays.equals(M.price(x), M.price(x))"
    elif label in EQUALITY:
        value = "M.price(x).equals(M.price(x))"
    elif label.startswith("ret-"):
        value = "M.price(x).cents()"
    elif label == "identical-fields":
        value = "M.m(x).c"
    elif label == "shared-division":
        value = "M.m(2L, 8L, 3L)"
    # A different exception, linkage error or nonzero process exit cannot count as a witness.
    expected = {x.removeprefix("throws ") for x in (NEIGHBORS[label]["old"], NEIGHBORS[label]["new"])
                if x.startswith("throws ")}
    body = f"System.out.println({value});"
    if expected:
        exception, = expected
        body = f'try {{ {body} }} catch ({exception} e) {{ System.out.println("throws " + e.getClass().getName()); }}'
    return f"""package q;
public class Witness {{
    public static void main(String[] args) {{
        int x = Integer.parseInt(args[0]);
        {body}
    }}
}}
"""


def kind(label):
    if label in PRIMARY:
        return label
    if label in ASSERTIONS:
        return "setter"
    return "price" if label.startswith("ret-") else "init"


def observe(label, controls):
    """Compile each side independently. Require the predicted JVM observation before checking."""
    case = kind(label)
    if label in PRIMARY:
        witness = fixtures.jvm(case, controls=controls)
        old, new = PRIMARY[label]
        x = fixtures.CASES[case]
    else:
        item = NEIGHBORS[label]
        x, old, new = item["input"], item["old"], item["new"]
        witness = fixtures.jvm(case, controls=controls, witnesses=[x], package="q",
                               program=lambda _, s: item["before"] | (item["after"] if s == "after" else {}),
                               driver=lambda _: observer(label))
    for side, answer in (("before", old), ("after", new)):
        if side == "after" and case == "setter":
            continue
        if witness["observations"][side][str(x)]["output"].splitlines()[0] != answer:
            raise ValueError(f"{label} {side} JVM observation differs")
    return witness


def requests(group, label):
    if label in PRIMARY and group != "cache":
        return dict(compare.commands(label, "b" if group.startswith("repeat-") else "a"))
    common = ["--unwind", "16", "--max-array-length", "8", "--gaps", "strict", "--timeout", "75", "--json"]
    if label in ASSERTIONS:
        return {"ordinary": ["prove", "q.M#m", "--classes", "classes/before", "--engine", "native", "--assert",
                             ASSERTIONS[label], "--lemmas", "level.contract", *common]}
    target = ("obs.M" if label in PRIMARY else "q.M") + ("#price" if kind(label) == "price" else "#m")
    native = group in ("cache", "native-helpers", "native-sharing")
    args = ["equivalence", "--target", target, "--engine", "native" if native else "jbmc", *common]
    if group in ("cache", "native-helpers"):
        args.extend(["--cache", "scratch/claims"])
    if group == "cache":
        # Force the unchanged pair through lookup and storage too, even on the old checker.
        args.append("--no-shared-callees")
    args.extend(["--before", "classes/before", "--after", "classes/after"])
    modes = {}
    if group == "cache":
        modes["prime"] = [*args[:-1], "classes/same"]
    modes["ordinary"] = args
    return modes


def failures(group, label, record):
    """Also usable on the preserved original answers without starting a checker."""
    checks = record["checks"]
    if checks.keys() != requests(group, label).keys():
        return ["missing or extra check"]
    problems = []
    for mode, check in checks.items():
        verdict = check["outcome"]
        if mode in ("same", "lemma") or label.startswith(("identical-", "shared-")):
            expected = {"verified"}
        elif mode == "prime":
            # The equality controls can refuse a cross-loader comparison even on identical inputs.
            expected = {"verified"} if label == "price" else {"verified", "violation", "unverifiable"}
        elif label in PRIMARY and group != "cache":
            expected = {"violation"}
        else:
            expected = {"violation", "unverifiable"}
        if verdict not in expected or check["exit"] != (0 if verdict == "verified" else 1):
            problems.append(f"{mode} gave {verdict} (exit {check['exit']})")
        if label in ("shared-division", "shared-loop") and not check.get("shared"):
            problems.append("lost integer helper sharing")
        if group == "cache" and not check.get("cacheBypassed"):
            problems.append(f"{mode} did not show why the cache was bypassed")
        if label in EQUALITY or label == "price":
            if "nothing to prove" in (check.get("proof") or ""):
                problems.append(f"{mode} skipped an observation")
    return problems


def run_group(group):
    root = Path.cwd()
    problems = []
    for label in GROUPS[group]:
        trial = "b" if group.startswith("repeat-") else "a"
        controls = (label in PRIMARY and trial == "a") or group == "cache"
        try:
            result = compare.job(kind(label), trial, directory=OUTPUT / group / label,
                                 build=lambda *a, **kw: observe(label, controls),
                                 plan=lambda *_: requests(group, label).items())
            failures_here = failures(group, label, result)
        except (Exception, SystemExit) as e:
            failures_here = [f"incomplete comparison ({type(e).__name__})"]
        finally:
            os.chdir(root)
        problems.extend(f"{label} {why}" for why in failures_here)
    if problems:
        raise SystemExit("\n".join(problems))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--plan", action="store_true")
    action.add_argument("--job", choices=GROUPS)
    args = parser.parse_args()
    if args.plan:
        print(json.dumps({group: {name: requests(group, name) for name in names}
                          for group, names in GROUPS.items()}, indent=2))
    else:
        run_group(args.job)
