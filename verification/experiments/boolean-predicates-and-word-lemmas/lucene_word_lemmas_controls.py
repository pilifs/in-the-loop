"""Offline Wave 2 Lean verifier: fresh WireRecordsV2 calculus verification and all 5 negative controls."""
import copy
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib/python"))
sys.path.insert(0, str(ROOT / "jobs"))

import lean
import lean_application as app
import lean_kernel as kernel


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def main():
    lean_exe, tool = kernel.resolve()
    wl_path = ROOT / "lib/lean/WordLemmas.lean"
    wire_v2_path = ROOT / "lib/benchmark/beyond-jbmc/wire/WireRecordsV2.lean"
    recipe_v2_path = ROOT / "lib/benchmark/beyond-jbmc/wire/wire-records-v2.lean-recipe.json"
    murmur_v2_path = ROOT / "lib/benchmark/beyond-jbmc/extended/murmur-stream-v2.lean-recipe.json"
    calc_v2_path = ROOT / "verification/experiments/boolean-predicates-and-word-lemmas/wire-calculus-v2.json"
    out_path = ROOT / "verification/experiments/boolean-predicates-and-word-lemmas/lean-negative-controls.json"

    wl_sha = kernel.sha(wl_path)
    wire_v2_sha = kernel.sha(wire_v2_path)
    recipe_v2 = kernel.load(recipe_v2_path)
    murmur_v2 = kernel.load(murmur_v2_path)

    with tempfile.TemporaryDirectory(prefix="lean-wave2-controls-") as tmp:
        work = Path(tmp)
        home = work / "home"
        home.mkdir()
        env = {
            "HOME": str(home),
            "PATH": f"{lean_exe.parent}:/usr/bin:/bin",
            "LEAN_PATH": str(work),
            "LEAN_SYSROOT": str(lean_exe.parents[1]),
            "LC_ALL": "C.UTF-8",
        }
        shutil.copy2(wl_path, work / "WordLemmas.lean")
        shutil.copy2(wire_v2_path, work / "WireRecords.lean")
        p_wl = subprocess.run(
            [str(lean_exe), "-j1", "-o", str(work / "WordLemmas.olean"), str(work / "WordLemmas.lean")],
            cwd=work, env=env, capture_output=True, text=True, check=True,
        )
        p_wr = subprocess.run(
            [str(lean_exe), "-j1", "-o", str(work / "WireRecords.olean"), str(work / "WireRecords.lean")],
            cwd=work, env=env, capture_output=True, text=True, check=True,
        )
        saved_calc = kernel.load(calc_v2_path)
        assert saved_calc["sourceSha256"] == wire_v2_sha
        assert saved_calc["wordLemmasSha256"] == wl_sha
        assert saved_calc["executableSha256"] == tool["executableSha256"]
        assert saved_calc["kernelOutput"] == p_wr.stdout

        # Control 1: Reversed byte order rejected
        neg_rev = work / "ReversedByteOrder.lean"
        neg_rev.write_text(
            "import WordLemmas\n"
            "example : "
            "((((0x01 : WordLemmas.Byte).signExtend 32) &&& (0x000000ff : WordLemmas.Word)) ||| "
            "((((0x02 : WordLemmas.Byte).signExtend 32) &&& (0x000000ff : WordLemmas.Word)) <<< 8)) = "
            "((0x01 : WordLemmas.Byte) ++ (0x02 : WordLemmas.Byte)).zeroExtend 32 := by decide\n"
        )
        p_rev = subprocess.run([str(lean_exe), "-j1", str(neg_rev)], cwd=work, env=env, capture_output=True, text=True)
        rev_msg = p_rev.stdout + p_rev.stderr
        assert p_rev.returncode == 1 and kernel.FALSE.search(rev_msg), rev_msg

        # Control 2: High-bit sign-extension error rejected
        neg_sign = work / "HighBitSignError.lean"
        neg_sign.write_text(
            "import WordLemmas\n"
            "example : ((0x80 : WordLemmas.Byte).signExtend 32 : WordLemmas.Word) = "
            "(0x80 : WordLemmas.Byte).zeroExtend 32 := by decide\n"
        )
        p_sign = subprocess.run([str(lean_exe), "-j1", str(neg_sign)], cwd=work, env=env, capture_output=True, text=True)
        sign_msg = p_sign.stdout + p_sign.stderr
        assert p_sign.returncode == 1 and kernel.FALSE.search(sign_msg), sign_msg

        # Control 3: Stale archive (wire-calculus.json binding original WireRecords.lean 4a907d47...) rejected
        old_lucene_case, = ROOT.glob("verification/projects/apache/lucene/releases/*/assessments/h3-lucene-wire-records")
        old_side = copy.deepcopy(kernel.load(old_lucene_case / "plan.json")["route"]["lean"]["sides"]["parent"])
        fake_v2_model = {
            "modelId": "5" * 64,
            "run": "completed",
            "control": {"status": "false proposition rejected"},
            "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}} for d in recipe_v2["declarations"]],
            "firstBlocker": None,
        }
        stale_res = app.apply(ROOT, recipe_v2, fake_v2_model, old_side)
        assert stale_res["status"] == "open" and "WireRecords source digest differs from archive" in stale_res["firstBlocker"], stale_res

        # Control 4: Broken import ("missing import", 0/5 checked) distinguished from false-theorem rejection ("false proposition rejected", 5/5 checked)
        good_dest = work / "good-check"
        good_model = kernel.check(recipe_v2, good_dest, installation=(lean_exe, tool))
        assert good_model["control"]["status"] == "false proposition rejected", good_model["control"]
        assert sum(r["status"] == "checked" for r in good_model["declarations"]) == 5

        broken_recipe = copy.deepcopy(recipe_v2)
        broken_recipe["id"] = "lucene-wire-records-broken-import/v2"
        broken_recipe["control"] = {**recipe_v2["control"], "imports": ["MissingWireImportV2"]}
        broken_dest = work / "broken-check"
        broken_model = kernel.check(broken_recipe, broken_dest, installation=(lean_exe, tool))
        assert broken_model["control"]["status"] == "missing import", broken_model["control"]
        assert sum(r["status"] == "checked" for r in broken_model["declarations"]) == 0
        assert "missing import, not falsification" in broken_model["firstBlocker"], broken_model

    # Control 5: H5 attempt to apply Murmur v2 (17/17 checked) to lz4-java XXH32 rejected at both submission and worker
    fake_murmur_model = {
        "modelId": "6" * 64,
        "run": "completed",
        "control": {"status": "false proposition rejected"},
        "declarations": [{**d, "status": "checked", "dependencies": {"propext": "foundational"}} for d in murmur_v2["declarations"]],
        "firstBlocker": None,
    }
    h5_case, = ROOT.glob("verification/projects/lz4/lz4-java/releases/*/assessments/h5-lz4-wrong-consumer")
    h5_plan = kernel.load(h5_case / "plan.json")
    xxh32_results = {}
    for sname, sdoc in h5_plan["route"]["lean"]["sides"].items():
        res = app.apply(ROOT, murmur_v2, fake_murmur_model, sdoc)
        assert res["status"] == "inapplicable" and "xxh32" in res["firstBlocker"] and "murmur3-x86-32" in res["firstBlocker"], res
        xxh32_results[sname] = {"status": res["status"], "firstBlocker": res["firstBlocker"]}

    codec_v2_case, = ROOT.glob("verification/projects/apache/commons-codec/releases/*/assessments/lean-codec-word-lemmas")
    bad_plan_path = codec_v2_case / "plan.json"
    bad_plan = kernel.load(bad_plan_path)
    bad_plan["route"]["lean"]["algorithm"] = "xxh32"
    real_load = kernel.load
    submission_error = None
    with patch.object(kernel, "load", side_effect=lambda p: bad_plan if Path(p) == bad_plan_path else real_load(p)):
        try:
            lean.plan_at(bad_plan_path)
        except ValueError as exc:
            submission_error = str(exc)
    assert submission_error == "inapplicable: xxh32 requires its own registered model", submission_error

    receipt = {
        "schema": "lean-word-lemmas-controls/v1",
        "job": os.environ.get("VERIFY_JOB_ID"),
        "wordLemmasSha256": wl_sha,
        "wireRecordsV2Sha256": wire_v2_sha,
        "wireCalculusV2Verified": True,
        "controls": {
            "reversedByteOrder": {
                "rejected": True,
                "exit": p_rev.returncode,
                "diagnostic": rev_msg.strip(),
            },
            "highBitSignError": {
                "rejected": True,
                "exit": p_sign.returncode,
                "diagnostic": sign_msg.strip(),
            },
            "staleArchive": {
                "rejected": True,
                "status": stale_res["status"],
                "firstBlocker": stale_res["firstBlocker"],
            },
            "brokenImportVsFalseTheorem": {
                "falseTheoremControlStatus": good_model["control"]["status"],
                "falseTheoremCheckedDeclarations": 5,
                "brokenImportControlStatus": broken_model["control"]["status"],
                "brokenImportCheckedDeclarations": 0,
                "brokenImportFirstBlocker": broken_model["firstBlocker"],
                "distinguished": good_model["control"]["status"] != broken_model["control"]["status"],
            },
            "murmurOnXxh32": {
                "submissionRefusal": submission_error,
                "workerSides": xxh32_results,
            },
        },
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
