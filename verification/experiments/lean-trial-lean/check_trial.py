#!/usr/bin/env python3
"""Reproducible source-bound Lean 4.36.0 check and mutation controls for Q114 (`Blaster::cycled`).

Modes:
  python3 verification/experiments/lean-trial-lean/check_trial.py --verify
      Verify working-tree and Git trial-revision pins (including a dirty-local-copy rejection
      control), run `lean_kernel.check` on `cycle-encoding.lean-recipe.json`, and check all Lean
      negative controls (false proposition, malformed import, proof hole, native-evaluation axiom
      rejection, and stale source-digest detection).

  python3 verification/experiments/lean-trial-lean/check_trial.py --verify --with-rust-mutations
      Also build isolated disposable copies of `lib` (`jvmcontract`) outside the checkout (creating
      `<TMPDIR>/disposable-work` atomically and refusing if pre-existing scratch is present) to verify:
        1. Byte-for-byte agreement between the uninstrumented compiled `Blaster::cycled` export
           and `ExportedBridge.lean` (circuit parameters and full Boolean gate DAGs).
        2. Exact branch execution (`offset = 0` ordinary path vs `offset = i64::MAX` scaled-origin
           zero fallback), full `(defs, wordLits, condLits)` equality with the uninstrumented build,
           and `has_room_for` refusals (including solver transcript disabling cycles).
        3. Isolated mutation removing ONLY `!within((origin, origin), all(width))` on the fixed
           requests: pure model survival vs digest invalidation vs semantic Lean & SAT refutation,
           plus kernel-checked proof that no alternative `(c, p, r)` encoding survives.
        4. Isolated mutation deliberately excluding `-1`: single-point SAT & Lean DAG refutation.

  python3 verification/experiments/lean-trial-lean/check_trial.py --generate
      Regenerate `ExportedBridge.lean`, `cycle-encoding.lean-recipe.json`, and `results.json`.
  python3 verification/experiments/lean-trial-lean/check_trial.py --verify --measure-repeats --update-results
      Measure repeat full-kernel and warm precompiled `.olean` inspection timings and update `results.json`.
"""
from __future__ import annotations

if not __debug__:
    raise RuntimeError(
        "check_trial.py must not run with Python assertions disabled (-O / PYTHONOPTIMIZE)"
    )

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "lib/python"))
sys.path.insert(0, str(ROOT / "jobs"))
import lean_kernel as kernel  # noqa: E402

TRIAL_REVISION = "3452baff566016cbe55e4701094d2ba9606e7d02"
EXPECTED_GIT_OBJECTS = {
    "lib/src": "39443d9cc4caae9cd2a4cd493dd54285eeaa167e",
    "lib/Cargo.toml": "018c659ce0c6def549a42530518f46f3280970cd",
    "lib/Cargo.lock": "3fb71957bd8959f849791e2bb7dcb5d0216b4976",
    "lib/src/bmc/bits/cycles.rs": "666951a8ed545000db32a2091f1431af496fcd27",
    "lib/src/bmc/cycles.rs": "9206b8b8e98e3e494c3d071c2936f825e2f175f8",
    "lib/src/bmc/bits/bounds.rs": "ac6fa15ea1306ad924f63ad282125e7229248838",
    "lib/tests/fixtures/arithmetic/Whole.java": "cf485e12d3276e480865a0b9c714ed5219634756",
}
EXPECTED_SOURCE_SHA256 = {
    "lib/Cargo.toml": "70d585a5b2981ce79f52c66102bf69dc6bbaa7d762a3c6640c6ce84b3fd45171",
    "lib/Cargo.lock": "15fdde75ae828f724291917322ea6951626c2fbab865d0353b5d3155659eb038",
    "lib/src/bmc/bits/cycles.rs": "f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249",
    "lib/src/bmc/cycles.rs": "33bce93cc17ccb78799adb10b6357be56e54e036e30089df7ace8ede3af6cb65",
    "lib/src/bmc/bits/bounds.rs": "2872e4716a269d295d61e1ab2b40758952fc07900808fca92787a72c4dee3759",
    "lib/src/bmc/sums.rs": "94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965",
    "lib/src/bmc/bits.rs": "ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc",
    "lib/tests/fixtures/arithmetic/Whole.java": "085879b5ed52e5cd23ed3fe99935cbb6b32f3a26c96f38a0036aa5e86cc5743c",
}
PINNED_SOURCE_FILES = list(EXPECTED_SOURCE_SHA256.keys())

EXPECTED_FIVE_POINTS = {
    "MIN": {"c": -1537228672809129302, "p": 2, "r": 0, "word": -9223372036854775808},
    "NEG1": {"c": -1, "p": 2, "r": 1, "word": -1},
    "ZERO": {"c": 0, "p": 0, "r": 0, "word": 0},
    "ONE": {"c": 0, "p": 0, "r": 1, "word": 1},
    "MAX": {"c": 1537228672809129301, "p": 0, "r": 1, "word": 9223372036854775807},
}

RECIPE_ID = "jvmcontract-cycled-64-trial/v1"
RECIPE_PATH = HERE / "cycle-encoding.lean-recipe.json"
CYCLE_LEAN_PATH = HERE / "CycleEncoding.lean"
BRIDGE_LEAN_PATH = HERE / "ExportedBridge.lean"
RESULTS_PATH = HERE / "results.json"

ORIGIN_GUARD_ORIG = (
    "if !within((first, last), all(width)) "
    "|| !within((origin, origin), all(width)) "
    "|| terms > super::super::sums::TERMS {"
)
ORIGIN_GUARD_REMOVED = (
    "if !within((first, last), all(width)) || terms > super::super::sums::TERMS {"
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git_working_tree_sha1(path: Path) -> str:
    """Compute the exact Git blob or tree SHA-1 directly from checked-out filesystem bytes."""
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        raw = os.readlink(path).encode("utf-8")
        return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
    if stat.S_ISREG(st.st_mode):
        raw = path.read_bytes()
        return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
    if stat.S_ISDIR(st.st_mode):
        entries = []
        for child in path.iterdir():
            cst = os.lstat(child)
            if stat.S_ISDIR(cst.st_mode):
                mode = "40000"
                sort_key = (child.name + "/").encode("utf-8")
            elif stat.S_ISLNK(cst.st_mode):
                mode = "120000"
                sort_key = child.name.encode("utf-8")
            elif cst.st_mode & stat.S_IXUSR:
                mode = "100755"
                sort_key = child.name.encode("utf-8")
            else:
                mode = "100644"
                sort_key = child.name.encode("utf-8")
            child_hex = git_working_tree_sha1(child)
            rec = f"{mode} {child.name}\0".encode("utf-8") + bytes.fromhex(child_hex)
            entries.append((sort_key, rec))
        entries.sort(key=lambda item: item[0])
        body = b"".join(rec for _, rec in entries)
        return hashlib.sha1(f"tree {len(body)}\0".encode("ascii") + body).hexdigest()
    raise RuntimeError(f"unsupported filesystem object for Git hash: {path}")


def scratch_base() -> Path:
    env_tmp = os.environ.get("TMPDIR")
    if env_tmp and not Path(env_tmp).resolve().is_relative_to(Path("/tmp")):
        base = Path(env_tmp)
    else:
        base = Path.home() / ".cache/in-the-loop/lean-trial-lean-q114"
    base.mkdir(parents=True, exist_ok=True)
    return base


def cargo_target_dir() -> Path:
    srv = Path("/srv/in-the-loop/cargo-targets")
    if srv.is_dir() and os.access(srv, os.W_OK):
        d = srv / "lean-trial-lean-q114"
    else:
        d = Path.home() / ".cache/in-the-loop/lean-trial-lean-q114-target"
    d.mkdir(parents=True, exist_ok=True)
    return d


def run_measured(argv: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 300) -> dict:
    """Run a bounded subprocess under choom -n 500 and measure wall seconds and peak RSS KiB via wait4."""
    wrapped = ["choom", "-n", "500", "--", "timeout", str(timeout), *argv]
    if shutil.which("choom") is None:
        wrapped = ["timeout", str(timeout), *argv]
    t0 = time.monotonic()
    proc = subprocess.Popen(
        wrapped, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    out_chunks: list[str] = []
    err_chunks: list[str] = []
    t_out = threading.Thread(target=lambda: out_chunks.append(proc.stdout.read()))
    t_err = threading.Thread(target=lambda: err_chunks.append(proc.stderr.read()))
    t_out.start()
    t_err.start()
    _, status, rusage = os.wait4(proc.pid, 0)
    t_out.join()
    t_err.join()
    proc.stdout.close()
    proc.stderr.close()
    wall = time.monotonic() - t0
    if os.WIFEXITED(status):
        rc = os.WEXITSTATUS(status)
    elif os.WIFSIGNALED(status):
        rc = -os.WTERMSIG(status)
    else:
        rc = 1
    proc.returncode = rc
    return {
        "exit": rc,
        "wallSeconds": round(wall, 4),
        "peakKiB": int(rusage.ru_maxrss),
        "stdout": "".join(out_chunks),
        "stderr": "".join(err_chunks),
    }


def verify_trial_revision(root: Path = ROOT, *, git_repo: Path = ROOT) -> dict:
    """Verify both Git commits AND actual checked-out working-tree bytes against the trial pins."""
    head = subprocess.check_output(["git", "-C", str(git_repo), "rev-parse", "HEAD"], text=True).strip()
    trial_present = (
        subprocess.run(
            ["git", "-C", str(git_repo), "cat-file", "-e", f"{TRIAL_REVISION}^{{commit}}"],
            capture_output=True,
        ).returncode
        == 0
    )
    objects = {}
    object_mismatches = []
    for rel, expected in EXPECTED_GIT_OBJECTS.items():
        target = root / rel
        require(target.exists(), f"missing pinned input path: {target}")
        in_worktree = git_working_tree_sha1(target)
        at_head = subprocess.check_output(
            ["git", "-C", str(git_repo), "rev-parse", f"HEAD:{rel}"], text=True
        ).strip()
        at_trial = (
            subprocess.check_output(
                ["git", "-C", str(git_repo), "rev-parse", f"{TRIAL_REVISION}:{rel}"], text=True
            ).strip()
            if trial_present
            else None
        )
        ok = (in_worktree == expected) and (at_head == expected) and (at_trial in (None, expected))
        if not ok:
            object_mismatches.append(rel)
        objects[rel] = {
            "expected": expected,
            "inWorkingTree": in_worktree,
            "atWorkspaceBase": at_head,
            "atTrialRevision": at_trial,
            "matched": ok,
        }
    if object_mismatches:
        raise RuntimeError(f"trial revision Git object mismatch (working tree or commit) on: {object_mismatches}")

    digests = {}
    sha256_mismatches = []
    for rel in PINNED_SOURCE_FILES:
        actual_sha = sha256_file(root / rel)
        digests[rel] = actual_sha
        if actual_sha != EXPECTED_SOURCE_SHA256[rel]:
            sha256_mismatches.append(rel)
    if sha256_mismatches:
        raise RuntimeError(f"pinned working-tree SHA-256 mismatch on: {sha256_mismatches}")

    rustc_ver = subprocess.check_output(["rustc", "--version"], text=True).strip()
    return {
        "trialRevision": TRIAL_REVISION,
        "workspaceBase": head,
        "trialCommitPresent": trial_present,
        "allObjectsMatch": True,
        "workingTreeBytesVerified": True,
        "gitObjects": objects,
        "sourceSha256": digests,
        "rustcVersion": rustc_ver,
    }


def check_dirty_local_input_rejected() -> dict:
    """Negative control: an uncommitted/dirty working-tree edit to `cycles.rs` with Git HEAD
    unchanged MUST be rejected by `verify_trial_revision` before any mode accepts the inputs."""
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="dirty-pin-control-") as td:
        fake_root = Path(td)
        (fake_root / "lib").mkdir(parents=True)
        shutil.copy2(ROOT / "lib/Cargo.toml", fake_root / "lib/Cargo.toml")
        shutil.copy2(ROOT / "lib/Cargo.lock", fake_root / "lib/Cargo.lock")
        shutil.copytree(ROOT / "lib/src", fake_root / "lib/src")
        (fake_root / "lib/tests/fixtures/arithmetic").mkdir(parents=True)
        shutil.copy2(
            ROOT / "lib/tests/fixtures/arithmetic/Whole.java",
            fake_root / "lib/tests/fixtures/arithmetic/Whole.java",
        )
        dirty_cycles = fake_root / "lib/src/bmc/bits/cycles.rs"
        orig_text = dirty_cycles.read_text()
        require(orig_text.count(ORIGIN_GUARD_ORIG) == 1, "expected unique scaled-origin guard in cycles.rs")
        dirty_cycles.write_text(orig_text.replace(ORIGIN_GUARD_ORIG, ORIGIN_GUARD_REMOVED, 1))
        dirty_sha = sha256_file(dirty_cycles)
        require(
            dirty_sha != EXPECTED_SOURCE_SHA256["lib/src/bmc/bits/cycles.rs"],
            "dirty control did not change cycles.rs SHA-256",
        )
        try:
            verify_trial_revision(fake_root, git_repo=ROOT)
        except RuntimeError as exc:
            msg = str(exc)
            require(
                "lib/src" in msg and "lib/src/bmc/bits/cycles.rs" in msg,
                f"dirty control failed for unexpected reason: {msg}",
            )
            return {
                "status": "dirty working-tree input rejected",
                "dirtyCyclesSha256": dirty_sha,
                "error": msg,
            }
        raise RuntimeError("verify_trial_revision unexpectedly accepted a dirty working-tree copy of cycles.rs")


def verify_bridge_source_pin(expected_cycles_sha: str) -> None:
    require(BRIDGE_LEAN_PATH.is_file(), f"missing {BRIDGE_LEAN_PATH}")
    needle = f'def pinnedCyclesRsSha256 : String := "{expected_cycles_sha}"'
    require(
        needle in BRIDGE_LEAN_PATH.read_text(),
        f"ExportedBridge.lean is missing the exact pinned cycles.rs SHA-256 ({expected_cycles_sha})",
    )


RUST_EXPORTER_SOURCE = r'''
use super::*;
use super::bounds::all;
use std::collections::HashMap;

fn export_one(label: &str, offset: i64) -> serde_json::Value {
    let mut b = Blaster::new();
    let unit = Unit { size: 2, constant: 0, words: Vec::new() };
    let shape = Shape { units: vec![unit], size: 3, offset };
    let (word, conditions) = b.cycled(64, &shape, all(64));
    let parts = b.parts_of(&word);
    assert_eq!(parts.len(), 3, "expected [cycles, pos, unit]");
    let (cycles_bits, pos_bits_vec, unit_bits_vec) = (&parts[0], &parts[1], &parts[2]);

    let mut input_index: HashMap<usize, usize> = HashMap::new();
    let mut count_distinct_inputs = |bits: &Bits| -> usize {
        let mut n = 0usize;
        for &l in bits {
            if !is_const(l) {
                let v = l.unsigned_abs() as usize;
                assert!(l > 0 && matches!(b.def(v), Def::Input));
                let next_idx = input_index.len();
                if let std::collections::hash_map::Entry::Vacant(e) = input_index.entry(v) {
                    e.insert(next_idx);
                    n += 1;
                }
            }
        }
        n
    };
    let cycle_width = count_distinct_inputs(cycles_bits);
    let pos_width = count_distinct_inputs(pos_bits_vec);
    let unit_width = count_distinct_inputs(unit_bits_vec);

    let cycle_sext_ok = (cycle_width..64).all(|i| cycles_bits[i] == cycles_bits[cycle_width - 1]);
    let pos_zext_ok = (pos_width..64).all(|i| pos_bits_vec[i] == FALSE);
    let unit_zext_ok = (unit_width..64).all(|i| unit_bits_vec[i] == FALSE);

    let bnds = b.bounds(&conditions);
    let (c_first, c_last) = b.limits_under(&bnds, cycles_bits);
    let (p_low, p_high) = b.limits_under(&bnds, pos_bits_vec);
    let (r_low, r_high) = b.limits_under(&bnds, unit_bits_vec);

    let sum = b.sum_of(&word);
    let sum_const = sum.constant();
    let mut coeff_cycle = 0i128;
    let mut coeff_pos = 0i128;
    let mut coeff_unit = 0i128;
    for &(id, k) in sum.terms() {
        let w = b.word_of(id);
        if &w == cycles_bits {
            coeff_cycle = k;
        } else if &w == pos_bits_vec {
            coeff_pos = k;
        } else if &w == unit_bits_vec {
            coeff_unit = k;
        } else {
            panic!("unexpected sum term");
        }
    }
    let emits_sum_fits = !b.sums.fits(&sum, 64);
    let most = sum.terms().iter().try_fold(sum.constant().abs(), |acc, &(id, k)| {
        let (lo, hi) = b.limits(&b.word_of(id));
        acc.checked_add(k.abs() * lo.abs().max(hi.abs()))
    });
    let sum_fits_width = match most {
        Some(n) => (129 - n.leading_zeros() as usize).max(64),
        None => 128 + (sum.terms().len() + 1).next_power_of_two().ilog2() as usize,
    };

    let mut gates = Vec::with_capacity(b.defs.len());
    for v in 0..b.defs.len() {
        let g = if v == 0 {
            serde_json::json!(["unused"])
        } else if v == 1 {
            serde_json::json!(["constTrue"])
        } else {
            match b.def(v) {
                Def::Input => {
                    let idx = *input_index.get(&v).expect("mapped input bit");
                    serde_json::json!(["input", idx])
                }
                Def::And(x, y) => serde_json::json!(["and", x, y]),
                Def::Xor(x, y) => serde_json::json!(["xor", x, y]),
                Def::Ite(c, x, y) => serde_json::json!(["ite", c, x, y]),
                Def::Lazy(_) | Def::Word(_) | Def::Read(_) => panic!("unexpected non-gate def"),
            }
        };
        gates.push(g);
    }

    let cycled_count = b.cycled.len();
    let positions_count = b.positions.len();
    let clauses_count = b.clauses;
    let variables_count = b.variables();

    let domain_sat = b.solve_with(&conditions);
    let targets: [(&str, i64); 5] = [
        ("MIN", i64::MIN),
        ("NEG1", -1),
        ("ZERO", 0),
        ("ONE", 1),
        ("MAX", i64::MAX),
    ];
    let mut target_results = serde_json::Map::new();
    for (name, val) in targets {
        let mut ask = conditions.clone();
        let target_bits = b.constant(val, 64);
        ask.push(b.eq(&word, &target_bits));
        let sat = b.solve_with(&ask);
        let entry = if sat == Some(true) {
            serde_json::json!({
                "sat": true,
                "c": b.eval(cycles_bits),
                "p": b.eval(pos_bits_vec),
                "r": b.eval(unit_bits_vec),
                "word": b.eval(&word),
            })
        } else {
            serde_json::json!({ "sat": sat })
        };
        target_results.insert(name.to_string(), entry);
    }

    serde_json::json!({
        "label": label,
        "requestedOffset": offset,
        "cycledCount": cycled_count,
        "positionsCount": positions_count,
        "variablesCount": variables_count,
        "clausesCount": clauses_count,
        "cycleBits": cycle_width,
        "posBits": pos_width,
        "unitBits": unit_width,
        "cycleSignExtended": cycle_sext_ok,
        "posZeroExtended": pos_zext_ok,
        "unitZeroExtended": unit_zext_ok,
        "firstBound": c_first.to_string(),
        "lastBound": c_last.to_string(),
        "posRange": [p_low, p_high],
        "unitRange": [r_low, r_high],
        "sumConst": sum_const.to_string(),
        "coeffCycle": coeff_cycle,
        "coeffPos": coeff_pos,
        "coeffUnit": coeff_unit,
        "emitsSumFits": emits_sum_fits,
        "sumFitsWidth": sum_fits_width,
        "wordLits": word,
        "condLits": conditions,
        "gates": gates,
        "domainSat": domain_sat,
        "targets": target_results,
    })
}

#[test]
fn q114_source_bound_export() {
    let off0 = export_one("offset_0", 0);
    let off_max = export_one("offset_i64_max", i64::MAX);

    let plain = Blaster::new();
    let room_size3 = plain.has_room_for(3);
    let room_size2 = plain.has_room_for(2);
    let room_too_big = plain.has_room_for((1 << 20) + 1);

    let tmp_tr = tempfile::NamedTempFile::new().unwrap();
    let tr = super::super::transcript::Transcript::create(tmp_tr.path(), &[String::from("q114")]).unwrap();
    let recorded = Blaster::recorded(Some(tr));
    let room_with_transcript = recorded.has_room_for(3);

    let make_words = super::super::sat::named("cadical-finite:inputs=4").unwrap();
    let words_blaster = Blaster::over(make_words(), None);
    let room_with_words = words_blaster.has_room_for(3);

    let mut full_places = Blaster::new();
    for _ in 0..12 {
        let u = Unit { size: 2, constant: 0, words: Vec::new() };
        let _ = full_places.cycled(64, &Shape { units: vec![u], size: 3, offset: 0 }, all(64));
    }
    let room_at_12_places = full_places.has_room_for(3);

    let out = serde_json::json!({
        "offset0": off0,
        "offsetMax": off_max,
        "refusals": {
            "hasRoomSize3Plain": room_size3,
            "hasRoomSize2Refused": !room_size2,
            "hasRoomAbovePositionsRefused": !room_too_big,
            "hasRoomWithTranscriptRefused": !room_with_transcript,
            "hasRoomWithWordsSolverRefused": !room_with_words,
            "hasRoomAt12PlacesRefused": !room_at_12_places,
        }
    });
    println!("Q114_EXPORT_JSON {}", serde_json::to_string(&out).unwrap());
}
'''

BRANCH_PROBE_HOOK = '''        if !within((first, last), all(width)) || !within((origin, origin), all(width)) || terms > super::super::sums::TERMS {
            Q114_BRANCH_LOG.with(|log| log.borrow_mut().push((
                shape.offset,
                !within((first, last), all(width)),
                !within((origin, origin), all(width)),
                terms > super::super::sums::TERMS,
                first,
                last,
                origin,
            )));
            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, words: Vec::new() }).collect();
            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));
        }'''

BRANCH_PROBE_TARGET = '''        if !within((first, last), all(width)) || !within((origin, origin), all(width)) || terms > super::super::sums::TERMS {
            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, words: Vec::new() }).collect();
            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));
        }'''


@contextmanager
def acquire_disposable_work_dir(base: Path | None = None):
    """Create `<base>/disposable-work` atomically without ever removing pre-existing scratch.

    A stable directory path under `scratch_base()` is essential on this host because
    `~/.cargo/config.toml` sets `build.build-dir = "/srv/in-the-loop/cargo-targets/{workspace-path-hash}"`:
    a random `mkdtemp` suffix hashes to a fresh multi-GB Cargo `build-dir` on every run and
    forces C++ `cadical` (`-O3`) and all crate dependencies to recompile from scratch.
    Following reviewer advice (`isolate-scratch`), we refuse cleanly if `disposable-work`
    already exists and remove it on exit ONLY when this invocation created it.
    """
    parent = base if base is not None else scratch_base()
    parent.mkdir(parents=True, exist_ok=True)
    work_root = parent / "disposable-work"
    try:
        os.mkdir(work_root)
    except FileExistsError as exc:
        raise RuntimeError(
            f"refusing to touch pre-existing scratch directory {work_root} "
            "(another invocation may be active or left scratch behind)"
        ) from exc
    try:
        yield work_root
    finally:
        shutil.rmtree(work_root, ignore_errors=True)


def check_preexisting_scratch_preserved() -> dict:
    """Negative control: if `<TMPDIR>/disposable-work` already exists, `acquire_disposable_work_dir`
    must refuse without deleting or altering its contents."""
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="scratch-guard-control-") as td:
        probe_base = Path(td)
        existing = probe_base / "disposable-work"
        existing.mkdir()
        sentinel = existing / "keep-me.txt"
        sentinel.write_text("untouched")
        try:
            with acquire_disposable_work_dir(probe_base):
                pass
        except RuntimeError as exc:
            require(
                sentinel.is_file() and sentinel.read_text() == "untouched",
                "pre-existing scratch sentinel was modified or deleted!",
            )
            return {
                "status": "pre-existing disposable-work refused and preserved",
                "error": str(exc),
            }
        raise RuntimeError("acquire_disposable_work_dir unexpectedly accepted an existing directory")


def prepare_disposable_lib(work_dir: Path) -> Path:
    """Create a disposable copy of `lib` outside the checkout without touching repository files."""
    dst = work_dir / "lib"
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "lib/Cargo.toml", dst / "Cargo.toml")
    shutil.copy2(ROOT / "lib/Cargo.lock", dst / "Cargo.lock")
    shutil.copytree(ROOT / "lib/src", dst / "src")
    for linked in ("models", "solvers", ".config"):
        src_item = ROOT / "lib" / linked
        if src_item.exists():
            os.symlink(src_item, dst / linked)
    return dst


def require_zero_offset_row(row: dict, *, requested_offset: int, context: str, excluded_points: set[str] | None = None) -> None:
    excluded = excluded_points or set()
    require(row["requestedOffset"] == requested_offset, f"{context}: wrong requestedOffset")
    require(row["cycledCount"] == 1, f"{context}: expected cycledCount == 1")
    require(row["positionsCount"] == 2, f"{context}: expected positionsCount == 2")
    require(row["cycleBits"] == 62, f"{context}: expected cycleBits == 62")
    require(row["posBits"] == 2, f"{context}: expected posBits == 2")
    require(row["unitBits"] == 1, f"{context}: expected unitBits == 1")
    require(row["cycleSignExtended"] is True, f"{context}: cycleSignExtended must be True")
    require(row["posZeroExtended"] is True, f"{context}: posZeroExtended must be True")
    require(row["unitZeroExtended"] is True, f"{context}: unitZeroExtended must be True")
    require(row["firstBound"] == "-1537228672809129302", f"{context}: wrong firstBound")
    require(row["lastBound"] == "1537228672809129301", f"{context}: wrong lastBound")
    require(row["posRange"] == [0, 2], f"{context}: wrong posRange")
    require(row["unitRange"] == [0, 1], f"{context}: wrong unitRange")
    require(row["sumConst"] == "0", f"{context}: expected sumConst == '0'")
    require(row["coeffCycle"] == 6, f"{context}: expected coeffCycle == 6")
    require(row["coeffPos"] == 2, f"{context}: expected coeffPos == 2")
    require(row["coeffUnit"] == 1, f"{context}: expected coeffUnit == 1")
    require(row["emitsSumFits"] is True, f"{context}: emitsSumFits must be True")
    require(row["sumFitsWidth"] == 65, f"{context}: expected sumFitsWidth == 65")
    require(len(row["wordLits"]) == 64, f"{context}: expected 64 wordLits")
    require(row["domainSat"] is True, f"{context}: domainSat must be True (not False or None)")
    for pt_name, exp in EXPECTED_FIVE_POINTS.items():
        got = row["targets"].get(pt_name)
        require(isinstance(got, dict), f"{context}: missing target {pt_name}")
        if pt_name in excluded:
            require(got.get("sat") is False, f"{context}: target {pt_name} expected sat is False, got {got}")
        else:
            require(got.get("sat") is True, f"{context}: target {pt_name} expected sat is True, got {got}")
            for field in ("c", "p", "r", "word"):
                require(
                    got.get(field) == exp[field],
                    f"{context}: target {pt_name} field {field} expected {exp[field]}, got {got.get(field)}",
                )


def validate_rust_suite(rust_suite: dict) -> None:
    """Validate every expected refusal, branch event, extension flag, parameter, DAG, and SAT answer."""
    uninst = rust_suite["uninstrumented"]["export"]
    for ref_key, ref_val in uninst["refusals"].items():
        require(ref_val is True, f"uninstrumented refusal {ref_key} expected True, got {ref_val!r}")
    require_zero_offset_row(uninst["offset0"], requested_offset=0, context="uninstrumented.offset0")
    require_zero_offset_row(
        uninst["offsetMax"], requested_offset=9223372036854775807, context="uninstrumented.offsetMax"
    )
    require(len(uninst["offset0"]["condLits"]) == 4, "uninstrumented.offset0: expected 4 condLits")
    require(len(uninst["offset0"]["gates"]) == 803, "uninstrumented.offset0: expected 803 gates")
    require(
        uninst["offsetMax"]["gates"] == uninst["offset0"]["gates"]
        and uninst["offsetMax"]["wordLits"] == uninst["offset0"]["wordLits"]
        and uninst["offsetMax"]["condLits"] == uninst["offset0"]["condLits"],
        "uninstrumented offsetMax fallback DAG must equal offset0 DAG",
    )

    bp = rust_suite["branchProbe"]["observations"]
    require(bp["offset0"]["fallbackCount"] == 0, "branchProbe.offset0: expected fallbackCount == 0")
    require(bp["offset0"]["fallbackEvents"] == [], "branchProbe.offset0: expected empty fallbackEvents")
    require(bp["offset0"]["cycledLen"] == 1 and bp["offset0"]["positionsLen"] == 2, "branchProbe.offset0: bad counts")
    require(bp["offsetMax"]["fallbackCount"] == 1, "branchProbe.offsetMax: expected fallbackCount == 1")
    require(
        bp["offsetMax"]["fallbackEvents"]
        == [
            {
                "offsetAtFallback": 9223372036854775807,
                "firstLastOutsideI64": False,
                "originOutsideI64": True,
                "termsAboveLimit": False,
                "rawFirst": "-4611686018427387904",
                "rawLast": "-1537228672809129302",
                "scaledOrigin": "18446744073709551614",
            }
        ],
        f"branchProbe.offsetMax: unexpected fallbackEvents {bp['offsetMax']['fallbackEvents']!r}",
    )
    require(
        bp["offsetMax"]["cycledLen"] == 1 and bp["offsetMax"]["positionsLen"] == 2,
        "branchProbe.offsetMax: bad counts",
    )
    for req in ("offset0", "offsetMax"):
        for field in ("gates", "wordLits", "condLits"):
            require(
                bp[req][field] == uninst[req][field],
                f"branchProbe.{req}.{field} differed from uninstrumented export",
            )

    mut1 = rust_suite["mutationRemoveScaledOriginGuard"]
    require(mut1["digestChangedFromPinned"] is True, "mut1: digest must differ from pinned cycles.rs")
    require_zero_offset_row(mut1["export"]["offset0"], requested_offset=0, context="mut1.offset0")
    m1_max = mut1["export"]["offsetMax"]
    require(m1_max["requestedOffset"] == 9223372036854775807, "mut1.offsetMax: wrong requestedOffset")
    require(m1_max["cycleBits"] == 63, "mut1.offsetMax: expected cycleBits == 63")
    require(m1_max["posBits"] == 2 and m1_max["unitBits"] == 1, "mut1.offsetMax: wrong part widths")
    require(
        m1_max["cycleSignExtended"] is True
        and m1_max["posZeroExtended"] is True
        and m1_max["unitZeroExtended"] is True,
        "mut1.offsetMax: extension flags must be True",
    )
    require(
        m1_max["firstBound"] == "-4611686018427387904" and m1_max["lastBound"] == "-1537228672809129302",
        "mut1.offsetMax: wrong cycle bounds",
    )
    require(m1_max["sumConst"] == "-2", f"mut1.offsetMax: expected wrapped sumConst '-2', got {m1_max['sumConst']!r}")
    require(m1_max["emitsSumFits"] is True and m1_max["sumFitsWidth"] == 66, "mut1.offsetMax: expected 66-bit sum_fits")
    require(m1_max["domainSat"] is False, f"mut1.offsetMax: expected domainSat is False, got {m1_max['domainSat']!r}")
    for pt_name in EXPECTED_FIVE_POINTS:
        got = m1_max["targets"].get(pt_name, {})
        require(got.get("sat") is False, f"mut1.offsetMax: target {pt_name} expected sat is False, got {got!r}")

    mut2 = rust_suite["mutationExcludeNeg1"]
    require(mut2["digestChangedFromPinned"] is True, "mut2: digest must differ from pinned cycles.rs")
    require_zero_offset_row(
        mut2["export"]["offset0"], requested_offset=0, context="mut2.offset0", excluded_points={"NEG1"}
    )
    require_zero_offset_row(
        mut2["export"]["offsetMax"],
        requested_offset=9223372036854775807,
        context="mut2.offsetMax",
        excluded_points={"NEG1"},
    )


def run_disposable_rust_suite() -> dict:
    """Run uninstrumented export, branch-counter probe, safeguard-removal mutation, and -1 exclusion
    inside `<scratch_base>/disposable-work` (created atomically; never deletes pre-existing scratch)."""
    target_dir = cargo_target_dir()
    lock_path = target_dir / ".q114-cargo-suite.lock"
    original_cycles_bytes = (ROOT / "lib/src/bmc/bits/cycles.rs").read_bytes()
    original_cycles_sha = hashlib.sha256(original_cycles_bytes).hexdigest()
    require(
        original_cycles_sha == EXPECTED_SOURCE_SHA256["lib/src/bmc/bits/cycles.rs"],
        "working-tree cycles.rs SHA-256 does not match pinned trial digest",
    )
    original_bits_text = (ROOT / "lib/src/bmc/bits.rs").read_text()

    with lock_path.open("w") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        with acquire_disposable_work_dir() as work_root:
            run_tmp = work_root / "tmp"
            run_tmp.mkdir(parents=True, exist_ok=True)
            env = {
                **os.environ,
                "CARGO_TARGET_DIR": str(target_dir),
                "CARGO_BUILD_JOBS": "4",
                "TMPDIR": str(run_tmp),
            }
            lib_dir = prepare_disposable_lib(work_root)
            (lib_dir / "src/bmc/bits/q114_export.rs").write_text(RUST_EXPORTER_SOURCE)
            (lib_dir / "src/bmc/bits.rs").write_text(
                original_bits_text + "\n#[cfg(test)]\nmod q114_export;\n"
            )
            now = time.time() + 1.0
            for p in (lib_dir / "src").rglob("*.rs"):
                os.utime(p, (now, now))

            # 1. Uninstrumented export (cycles.rs byte-identical to trial revision).
            require(
                sha256_file(lib_dir / "src/bmc/bits/cycles.rs") == original_cycles_sha,
                "disposable copy of cycles.rs does not match original trial digest",
            )
            uninst_run = run_measured(
                [
                    "cargo",
                    "test",
                    "--offline",
                    "--lib",
                    "bmc::bits::q114_export::q114_source_bound_export",
                    "--",
                    "--exact",
                    "--nocapture",
                ],
                cwd=lib_dir,
                env=env,
            )
            if uninst_run["exit"] != 0:
                raise RuntimeError(
                    f"uninstrumented disposable export failed:\n{uninst_run['stderr']}\n{uninst_run['stdout']}"
                )
            export_line = next(
                (
                    ln.removeprefix("Q114_EXPORT_JSON ")
                    for ln in uninst_run["stdout"].splitlines()
                    if ln.startswith("Q114_EXPORT_JSON ")
                ),
                None,
            )
            require(export_line is not None, "missing Q114_EXPORT_JSON line in uninstrumented output")
            uninst_data = json.loads(export_line)

            # 2. Branch-counter probe in disposable copy (proving which branch actually ran, and checking
            #    that the entire emitted gate DAG `b.defs` + `wordLits` + `condLits` is identical).
            cycles_text = original_cycles_bytes.decode()
            require(BRANCH_PROBE_TARGET in cycles_text, "missing fallback branch block in cycles.rs")
            branch_cycles = (
                cycles_text.replace(BRANCH_PROBE_TARGET, BRANCH_PROBE_HOOK, 1)
                + "\nthread_local! { pub(super) static Q114_BRANCH_LOG: std::cell::RefCell<Vec<(i64, bool, bool, bool, i128, i128, i128)>> = const { std::cell::RefCell::new(Vec::new()) }; }\n"
                + r'''
#[cfg(test)]
mod q114_branch_probe {
    use super::*;
    use super::super::bounds::all;
    use std::collections::HashMap;

    #[test]
    fn q114_observe_branches() {
        let mut out = serde_json::Map::new();
        for (name, offset) in [("offset0", 0i64), ("offsetMax", i64::MAX)] {
            Q114_BRANCH_LOG.with(|log| log.borrow_mut().clear());
            let mut b = Blaster::new();
            let unit = Unit { size: 2, constant: 0, words: Vec::new() };
            let (word, conditions) = b.cycled(64, &Shape { units: vec![unit], size: 3, offset }, all(64));
            let parts = b.parts_of(&word);
            let mut input_index: HashMap<usize, usize> = HashMap::new();
            for part_bits in &parts {
                for &l in part_bits {
                    if !is_const(l) {
                        let v = l.unsigned_abs() as usize;
                        let next_idx = input_index.len();
                        input_index.entry(v).or_insert(next_idx);
                    }
                }
            }
            let mut gates = Vec::with_capacity(b.defs.len());
            for v in 0..b.defs.len() {
                let g = if v == 0 {
                    serde_json::json!(["unused"])
                } else if v == 1 {
                    serde_json::json!(["constTrue"])
                } else {
                    match b.def(v) {
                        Def::Input => serde_json::json!(["input", *input_index.get(&v).expect("mapped input")]),
                        Def::And(x, y) => serde_json::json!(["and", x, y]),
                        Def::Xor(x, y) => serde_json::json!(["xor", x, y]),
                        Def::Ite(c, x, y) => serde_json::json!(["ite", c, x, y]),
                        Def::Lazy(_) | Def::Word(_) | Def::Read(_) => panic!("unexpected non-gate def"),
                    }
                };
                gates.push(g);
            }
            let events: Vec<serde_json::Value> = Q114_BRANCH_LOG.with(|log| {
                log.borrow().iter().map(|e| serde_json::json!({
                    "offsetAtFallback": e.0,
                    "firstLastOutsideI64": e.1,
                    "originOutsideI64": e.2,
                    "termsAboveLimit": e.3,
                    "rawFirst": e.4.to_string(),
                    "rawLast": e.5.to_string(),
                    "scaledOrigin": e.6.to_string(),
                })).collect()
            });
            out.insert(name.to_string(), serde_json::json!({
                "fallbackCount": events.len(),
                "fallbackEvents": events,
                "cycledLen": b.cycled.len(),
                "positionsLen": b.positions.len(),
                "gates": gates,
                "wordLits": word,
                "condLits": conditions,
            }));
        }
        println!("Q114_BRANCH_JSON {}", serde_json::to_string(&out).unwrap());
    }
}
'''
            )
            (lib_dir / "src/bmc/bits/cycles.rs").write_text(branch_cycles)
            t2 = time.time() + 2.0
            os.utime(lib_dir / "src/bmc/bits/cycles.rs", (t2, t2))
            branch_run = run_measured(
                [
                    "cargo",
                    "test",
                    "--offline",
                    "--lib",
                    "bmc::bits::cycles::q114_branch_probe::q114_observe_branches",
                    "--",
                    "--exact",
                    "--nocapture",
                ],
                cwd=lib_dir,
                env=env,
            )
            if branch_run["exit"] != 0:
                raise RuntimeError(
                    f"branch probe failed:\n{branch_run['stderr']}\n{branch_run['stdout']}"
                )
            branch_line = next(
                (
                    ln.removeprefix("Q114_BRANCH_JSON ")
                    for ln in branch_run["stdout"].splitlines()
                    if ln.startswith("Q114_BRANCH_JSON ")
                ),
                None,
            )
            require(branch_line is not None, "missing Q114_BRANCH_JSON line in branch probe output")
            branch_data = json.loads(branch_line)

            # 3. Mutation 1: Remove ONLY `!within((origin, origin), all(width))` in `cycles.rs`.
            require(cycles_text.count(ORIGIN_GUARD_ORIG) == 1, "expected unique scaled-origin guard in cycles.rs")
            mut1_text = cycles_text.replace(ORIGIN_GUARD_ORIG, ORIGIN_GUARD_REMOVED, 1)
            (lib_dir / "src/bmc/bits/cycles.rs").write_text(mut1_text)
            mut1_sha = sha256_file(lib_dir / "src/bmc/bits/cycles.rs")
            t3 = time.time() + 3.0
            os.utime(lib_dir / "src/bmc/bits/cycles.rs", (t3, t3))
            mut1_run = run_measured(
                [
                    "cargo",
                    "test",
                    "--offline",
                    "--lib",
                    "bmc::bits::q114_export::q114_source_bound_export",
                    "--",
                    "--exact",
                    "--nocapture",
                ],
                cwd=lib_dir,
                env=env,
            )
            if mut1_run["exit"] != 0:
                raise RuntimeError(
                    f"mutation 1 export failed:\n{mut1_run['stderr']}\n{mut1_run['stdout']}"
                )
            mut1_line = next(
                (
                    ln.removeprefix("Q114_EXPORT_JSON ")
                    for ln in mut1_run["stdout"].splitlines()
                    if ln.startswith("Q114_EXPORT_JSON ")
                ),
                None,
            )
            require(mut1_line is not None, "missing Q114_EXPORT_JSON line in mutation 1 output")
            mut1_data = json.loads(mut1_line)

            # 4. Mutation 2: Deliberately exclude `-1` on the unmutated safeguard.
            retain_line = "        conditions.retain(|&c| c != TRUE);"
            require(cycles_text.count(retain_line) == 1, "expected unique conditions.retain line in cycles.rs")
            mut2_text = cycles_text.replace(
                retain_line,
                "        let neg_one = self.constant(-1, width);\n"
                "        conditions.push(-self.eq(&word, &neg_one));\n"
                + retain_line,
                1,
            )
            (lib_dir / "src/bmc/bits/cycles.rs").write_text(mut2_text)
            mut2_sha = sha256_file(lib_dir / "src/bmc/bits/cycles.rs")
            t4 = time.time() + 4.0
            os.utime(lib_dir / "src/bmc/bits/cycles.rs", (t4, t4))
            mut2_run = run_measured(
                [
                    "cargo",
                    "test",
                    "--offline",
                    "--lib",
                    "bmc::bits::q114_export::q114_source_bound_export",
                    "--",
                    "--exact",
                    "--nocapture",
                ],
                cwd=lib_dir,
                env=env,
            )
            if mut2_run["exit"] != 0:
                raise RuntimeError(
                    f"mutation 2 export failed:\n{mut2_run['stderr']}\n{mut2_run['stdout']}"
                )
            mut2_line = next(
                (
                    ln.removeprefix("Q114_EXPORT_JSON ")
                    for ln in mut2_run["stdout"].splitlines()
                    if ln.startswith("Q114_EXPORT_JSON ")
                ),
                None,
            )
            require(mut2_line is not None, "missing Q114_EXPORT_JSON line in mutation 2 output")
            mut2_data = json.loads(mut2_line)

    suite = {
        "uninstrumented": {
            "cyclesSha256": original_cycles_sha,
            "cost": {"wallSeconds": uninst_run["wallSeconds"], "peakKiB": uninst_run["peakKiB"]},
            "export": uninst_data,
        },
        "branchProbe": {
            "cost": {"wallSeconds": branch_run["wallSeconds"], "peakKiB": branch_run["peakKiB"]},
            "observations": branch_data,
            "identicalCircuitToUninstrumented": True,
        },
        "mutationRemoveScaledOriginGuard": {
            "mutatedCyclesSha256": mut1_sha,
            "digestChangedFromPinned": mut1_sha != original_cycles_sha,
            "cost": {"wallSeconds": mut1_run["wallSeconds"], "peakKiB": mut1_run["peakKiB"]},
            "export": mut1_data,
        },
        "mutationExcludeNeg1": {
            "mutatedCyclesSha256": mut2_sha,
            "digestChangedFromPinned": mut2_sha != original_cycles_sha,
            "cost": {"wallSeconds": mut2_run["wallSeconds"], "peakKiB": mut2_run["peakKiB"]},
            "export": mut2_data,
        },
    }
    validate_rust_suite(suite)
    return suite


def render_pos_idx(n: int) -> str:
    require(n >= 1, f"PosIdx requires n >= 1, got {n}")
    if n == 1:
        return ".xH"
    inner = render_pos_idx(n >> 1)
    return f".xI ({inner})" if (n & 1) else f".xO ({inner})"


def render_dag_lit(lit: int) -> str:
    require(lit != 0, "Blaster literal cannot be 0")
    if lit < 0:
        return f".neg ({render_pos_idx(-lit)})"
    return f".pos ({render_pos_idx(lit)})"


def render_gate_lean(g: list) -> str:
    tag = g[0]
    if tag == "unused":
        return ".unused"
    if tag == "constTrue":
        return ".constTrue"
    if tag == "input":
        return f".input ({render_pos_idx(int(g[1]) + 1)})"
    if tag == "and":
        return f".andGate ({render_dag_lit(int(g[1]))}) ({render_dag_lit(int(g[2]))})"
    if tag == "xor":
        return f".xorGate ({render_dag_lit(int(g[1]))}) ({render_dag_lit(int(g[2]))})"
    if tag == "ite":
        return (
            f".iteGate ({render_dag_lit(int(g[1]))}) "
            f"({render_dag_lit(int(g[2]))}) ({render_dag_lit(int(g[3]))})"
        )
    raise ValueError(f"unknown gate {g}")


def render_circuit_lean(name: str, row: dict, effective_offset_expr: str) -> str:
    pos_bound = int(row["posRange"][1]) + 1
    unit_bound = int(row["unitRange"][1]) + 1
    emits = "true" if row["emitsSumFits"] else "false"
    return f"""def {name} : EmittedCircuit :=
  {{ effectiveOffset := {effective_offset_expr}
    cycleBits := {row["cycleBits"]}
    posBits := {row["posBits"]}
    unitBits := {row["unitBits"]}
    firstBound := BitVec.ofInt 64 ({row["firstBound"]})
    lastBound := BitVec.ofInt 64 ({row["lastBound"]})
    posBound := BitVec.ofInt 64 {pos_bound}
    unitBound := BitVec.ofInt 64 {unit_bound}
    sumConst := {row["sumConst"]}
    coeffCycle := {row["coeffCycle"]}
    coeffPos := {row["coeffPos"]}
    coeffUnit := {row["coeffUnit"]}
    emitsSumFits := {emits}
    sumFitsWidth := {row["sumFitsWidth"]} }}
"""


def render_dag_lean(prefix: str, row: dict) -> str:
    gates_str = ", ".join(render_gate_lean(g) for g in row["gates"])
    word_str = ", ".join(render_dag_lit(int(x)) for x in row["wordLits"])
    cond_str = ", ".join(render_dag_lit(int(x)) for x in row["condLits"])
    return f"""def {prefix}Defs : List GateOp := [{gates_str}]
def {prefix}WordLits : List DagLit := [{word_str}]
def {prefix}CondLits : List DagLit := [{cond_str}]
"""


def render_exported_bridge(export_data: dict, cycles_sha256: str) -> str:
    off0 = export_data["offset0"]
    off_max = export_data["offsetMax"]
    ref = export_data["refusals"]
    bool_lit = lambda b: "true" if b else "false"
    parts = [
        f"""import CycleEncoding

/-!
# Source-bound Rust export bridge for `Blaster::cycled` (Q114)

Generated by `verification/experiments/lean-trial-lean/check_trial.py` from a disposable test
build of `lib/src/bmc/bits/cycles.rs` (SHA-256 `{cycles_sha256}`) at trial revision
`{TRIAL_REVISION}`.

Binds the exported circuit parameters, refusal answers, and actual emitted Boolean gate DAGs
(`Blaster.defs`, `{len(off0["gates"])}` entries) for Request A (`offset = 0`) and Request B
(`offset = i64::MAX`) to the foundational theorems in `CycleEncoding.lean`.
-/

namespace ExportedBridge
open CycleEncoding
set_option maxRecDepth 16384

def pinnedCyclesRsSha256 : String := "{cycles_sha256}"

""",
        render_circuit_lean("rustExportedOffset0", off0, "(0 : BitVec 64)"),
        "\n",
        render_circuit_lean(
            "rustExportedOffsetMax",
            off_max,
            "(0 : BitVec 64)" if int(off_max["sumConst"]) == 0 else "BitVec.ofInt 64 I64_MAX",
        ),
        "\n",
        render_dag_lean("rustDagOffset0", off0),
        "\n",
        render_dag_lean("rustDagOffsetMax", off_max),
        f"""
def rustRefusalObservations : List Bool :=
  [{bool_lit(ref["hasRoomSize3Plain"])},
   {bool_lit(ref["hasRoomSize2Refused"])},
   {bool_lit(ref["hasRoomAbovePositionsRefused"])},
   {bool_lit(ref["hasRoomWithTranscriptRefused"])},
   {bool_lit(ref["hasRoomWithWordsSolverRefused"])},
   {bool_lit(ref["hasRoomAt12PlacesRefused"])}]

theorem rust_export_offset0_matches_model :
    rustExportedOffset0 = specOffset0.circuit := by
  decide

theorem rust_export_offsetMax_matches_fallback_model :
    rustExportedOffsetMax = specOffsetMax.circuit ∧
    rustExportedOffsetMax ≠ specOffsetMaxUnguarded.circuit := by
  decide

theorem rust_export_offset0_preserves_all_signed64 :
    CircuitPreservesAllSigned64 rustExportedOffset0 := by
  have h : rustExportedOffset0 = zeroOffsetCircuit := by decide
  rw [h]
  exact zeroOffsetCircuit_preserves_all_signed64

theorem rust_export_offsetMax_preserves_all_signed64 :
    CircuitPreservesAllSigned64 rustExportedOffsetMax := by
  have h : rustExportedOffsetMax = zeroOffsetCircuit := by decide
  rw [h]
  exact zeroOffsetCircuit_preserves_all_signed64

theorem rust_export_refusals_agree_with_model :
    rustRefusalObservations =
      [hasRoomFor 3 0 false false,
       !hasRoomFor 2 0 false false,
       !hasRoomFor (POSITIONS + 1) 0 false false,
       !hasRoomFor 3 0 false true,
       !hasRoomFor 3 0 true false,
       !hasRoomFor 3 PLACES false false] ∧
    rustRefusalObservations.all id = true := by
  decide

theorem rust_dag_five_points_offset0 :
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 I64_MIN) = true ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 (-1)) = true ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 0) = true ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 1) = true ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 I64_MAX) = true := by
  decide

theorem rust_dag_five_points_offsetMax :
    rustDagOffsetMaxDefs = rustDagOffset0Defs ∧
    rustDagOffsetMaxWordLits = rustDagOffset0WordLits ∧
    rustDagOffsetMaxCondLits = rustDagOffset0CondLits ∧
    dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits
      (BitVec.ofInt 64 I64_MIN) = true ∧
    dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits
      (BitVec.ofInt 64 (-1)) = true ∧
    dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits
      (BitVec.ofInt 64 0) = true ∧
    dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits
      (BitVec.ofInt 64 1) = true ∧
    dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits
      (BitVec.ofInt 64 I64_MAX) = true := by
  have hd : rustDagOffsetMaxDefs = rustDagOffset0Defs := by decide
  have hw : rustDagOffsetMaxWordLits = rustDagOffset0WordLits := by decide
  have hc : rustDagOffsetMaxCondLits = rustDagOffset0CondLits := by decide
  refine ⟨hd, hw, hc, ?_⟩
  rw [hd, hw, hc]
  exact rust_dag_five_points_offset0

end ExportedBridge
""",
    ]
    return "".join(parts)


def build_recipe() -> dict:
    return {
        "schema": "lean-kernel-recipe/v1",
        "tool": "tool:lean-4.36.0",
        "policy": "foundational-v1",
        "id": RECIPE_ID,
        "algorithm": "jvmcontract-blaster-cycled",
        "property": (
            "64-bit signed cycle encoding coverage, uniqueness, refusal guards, scaled-origin fallback, "
            "unguarded mutation impossibility, and five-point source-bound Rust gate-DAG correspondence "
            "for Blaster::cycled"
        ),
        "parameters": {
            "width": 64,
            "cycleSize": 3,
            "unitSize": 2,
            "unitConstant": 0,
            "offsets": [0, "9223372036854775807"],
            "trialRevision": TRIAL_REVISION,
        },
        "modules": [
            {
                "name": "CycleEncoding",
                "source": "verification/experiments/lean-trial-lean/CycleEncoding.lean",
                "sha256": sha256_file(CYCLE_LEAN_PATH),
                "imports": [],
                "open": ["CycleEncoding"],
            },
            {
                "name": "ExportedBridge",
                "source": "verification/experiments/lean-trial-lean/ExportedBridge.lean",
                "sha256": sha256_file(BRIDGE_LEAN_PATH),
                "imports": ["CycleEncoding"],
                "open": ["CycleEncoding", "ExportedBridge"],
            },
        ],
        "declarations": [
            {
                "name": "CycleEncoding.offset0_branch_and_origin",
                "module": "CycleEncoding",
                "type": "specOffset0.branch = BranchOutcome.ordinary ∧ specOffset0.scaledOrigin = 0 ∧ specOffset0.circuit = zeroOffsetCircuit",
            },
            {
                "name": "CycleEncoding.offsetMax_branch_and_fallback",
                "module": "CycleEncoding",
                "type": "specOffsetMax.rawFirst = -4611686018427387904 ∧ specOffsetMax.rawLast = -1537228672809129302 ∧ within64 specOffsetMax.rawFirst specOffsetMax.rawLast = true ∧ specOffsetMax.scaledOrigin = 18446744073709551614 ∧ within64 specOffsetMax.scaledOrigin specOffsetMax.scaledOrigin = false ∧ specOffsetMax.branch = BranchOutcome.fallbackZeroOrigin false true false ∧ specOffsetMax.circuit = zeroOffsetCircuit",
            },
            {
                "name": "CycleEncoding.refusal_cases_characterized",
                "module": "CycleEncoding",
                "type": "hasRoomFor 3 0 false false = true ∧ hasRoomFor 2 0 false false = false ∧ hasRoomFor (POSITIONS + 1) 0 false false = false ∧ hasRoomFor 3 PLACES false false = false ∧ hasRoomFor 3 0 true false = false ∧ hasRoomFor 3 0 false true = false ∧ inCyclesAccepts 3 6 0 0 0 false false false = true ∧ inCyclesAccepts 3 6 0 0 0 false true false = false ∧ inCyclesAccepts 3 I64_MAX 0 0 0 false false false = false ∧ inCyclesAccepts 3 6 (I64_MAX + 1) 0 0 false false false = false ∧ inCyclesAccepts 3 6 0 0 MAX_CYCLED_INPUTS false false false = false ∧ inCyclesAccepts 3 6 0 0 0 false false true = false",
            },
            {
                "name": "CycleEncoding.offset0_preserves_all_signed64",
                "module": "CycleEncoding",
                "type": "PreservesAllSigned64 specOffset0",
            },
            {
                "name": "CycleEncoding.offsetMax_preserves_all_signed64",
                "module": "CycleEncoding",
                "type": "PreservesAllSigned64 specOffsetMax",
            },
            {
                "name": "CycleEncoding.zeroOffsetCircuit_encoding_unique",
                "module": "CycleEncoding",
                "type": "∀ (x : BitVec 64) (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), CircuitConditionsHold zeroOffsetCircuit c p r = true → CircuitReconstruct64 zeroOffsetCircuit c p r = x → (c, p, r) = witness62 x",
            },
            {
                "name": "CycleEncoding.explicit_five_points",
                "module": "CycleEncoding",
                "type": "checkPointZero (BitVec.ofInt 64 I64_MIN) (-1537228672809129302) 2 0 = true ∧ checkPointZero (BitVec.ofInt 64 (-1)) (-1) 2 1 = true ∧ checkPointZero (BitVec.ofInt 64 0) 0 0 0 = true ∧ checkPointZero (BitVec.ofInt 64 1) 0 0 1 = true ∧ checkPointZero (BitVec.ofInt 64 I64_MAX) 1537228672809129301 0 1 = true ∧ CircuitConditionsHold zeroOffsetCircuit (BitVec.ofInt 62 (-1537228672809129302)) 0 0 = false ∧ CircuitReconstruct64 zeroOffsetCircuit (BitVec.ofInt 62 (-1537228672809129302)) 0 0 = BitVec.ofInt 64 (I64_MAX - 3)",
            },
            {
                "name": "CycleEncoding.unguardedMaxCircuit_no_encoding_exists",
                "module": "CycleEncoding",
                "type": "∀ (c : BitVec 63) (p : BitVec 2) (r : BitVec 1), CircuitConditionsHold unguardedMaxCircuit c p r = false",
            },
            {
                "name": "CycleEncoding.unguardedMaxCircuit_loses_every_signed64",
                "module": "CycleEncoding",
                "type": "∀ (x : BitVec 64), ¬ ∃ (c : BitVec 63) (p : BitVec 2) (r : BitVec 1), CircuitConditionsHold unguardedMaxCircuit c p r = true ∧ CircuitReconstruct64 unguardedMaxCircuit c p r = x",
            },
            {
                "name": "CycleEncoding.unguarded_offsetMax_not_preserved",
                "module": "CycleEncoding",
                "type": "¬ PreservesAllSigned64 specOffsetMaxUnguarded",
            },
            {
                "name": "CycleEncoding.excluding_neg1_control_loses_neg1",
                "module": "CycleEncoding",
                "type": "(∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1), ¬ (ConditionsExcludingNeg1 c p r = true ∧ CircuitReconstruct64 zeroOffsetCircuit c p r = (-1 : BitVec 64))) ∧ (let (c, p, r) := witness62 0; ConditionsExcludingNeg1 c p r = true ∧ CircuitReconstruct64 zeroOffsetCircuit c p r = 0)",
            },
            {
                "name": "ExportedBridge.rust_export_offset0_matches_model",
                "module": "ExportedBridge",
                "type": "rustExportedOffset0 = specOffset0.circuit",
            },
            {
                "name": "ExportedBridge.rust_export_offsetMax_matches_fallback_model",
                "module": "ExportedBridge",
                "type": "rustExportedOffsetMax = specOffsetMax.circuit ∧ rustExportedOffsetMax ≠ specOffsetMaxUnguarded.circuit",
            },
            {
                "name": "ExportedBridge.rust_export_offset0_preserves_all_signed64",
                "module": "ExportedBridge",
                "type": "CircuitPreservesAllSigned64 rustExportedOffset0",
            },
            {
                "name": "ExportedBridge.rust_export_offsetMax_preserves_all_signed64",
                "module": "ExportedBridge",
                "type": "CircuitPreservesAllSigned64 rustExportedOffsetMax",
            },
            {
                "name": "ExportedBridge.rust_export_refusals_agree_with_model",
                "module": "ExportedBridge",
                "type": "rustRefusalObservations = [hasRoomFor 3 0 false false, !hasRoomFor 2 0 false false, !hasRoomFor (POSITIONS + 1) 0 false false, !hasRoomFor 3 0 false true, !hasRoomFor 3 0 true false, !hasRoomFor 3 PLACES false false] ∧ rustRefusalObservations.all id = true",
            },
            {
                "name": "ExportedBridge.rust_dag_five_points_offset0",
                "module": "ExportedBridge",
                "type": "dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 I64_MIN) = true ∧ dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 (-1)) = true ∧ dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 0) = true ∧ dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 1) = true ∧ dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits (BitVec.ofInt 64 I64_MAX) = true",
            },
            {
                "name": "ExportedBridge.rust_dag_five_points_offsetMax",
                "module": "ExportedBridge",
                "type": "rustDagOffsetMaxDefs = rustDagOffset0Defs ∧ rustDagOffsetMaxWordLits = rustDagOffset0WordLits ∧ rustDagOffsetMaxCondLits = rustDagOffset0CondLits ∧ dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits (BitVec.ofInt 64 I64_MIN) = true ∧ dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits (BitVec.ofInt 64 (-1)) = true ∧ dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits (BitVec.ofInt 64 0) = true ∧ dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits (BitVec.ofInt 64 1) = true ∧ dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits (BitVec.ofInt 64 I64_MAX) = true",
            },
        ],
        "control": {
            "module": "CycleEncoding",
            "proposition": (
                "CycleEncoding.CircuitReconstruct64 CycleEncoding.zeroOffsetCircuit "
                "(-1 : BitVec 62) (2 : BitVec 2) (0 : BitVec 1) = (-1 : BitVec 64)"
            ),
        },
    }


def validate_recipe_matches_expected(recipe: dict) -> None:
    """Require the loaded recipe on disk to match `build_recipe()` exactly so an omitted
    declaration, weakened type, or altered negative control cannot quietly shrink what is checked."""
    expected = build_recipe()
    exp_names = [d["name"] for d in expected["declarations"]]
    got_names = [d.get("name") for d in recipe.get("declarations", [])]
    if got_names != exp_names:
        missing = [n for n in exp_names if n not in got_names]
        extra = [n for n in got_names if n not in exp_names]
        raise RuntimeError(
            f"recipe declaration list mismatch (expected {len(exp_names)}, got {len(got_names)}; "
            f"missing={missing}, extra={extra})"
        )
    require(
        recipe.get("declarations") == expected["declarations"],
        "recipe declaration statements or modules differ from expected build_recipe()",
    )
    require(
        recipe.get("control") == expected["control"],
        "recipe negative control differs from expected build_recipe()",
    )
    require(recipe == expected, "recipe metadata or module pins differ from expected build_recipe()")


def check_omitted_recipe_declaration_rejected() -> dict:
    """Negative control: removing a required obligation (e.g. `offsetMax_preserves_all_signed64`)
    from the recipe JSON must be rejected before `lean_kernel.check` runs."""
    shrunk = build_recipe()
    shrunk["declarations"] = [
        d
        for d in shrunk["declarations"]
        if d["name"] != "CycleEncoding.offsetMax_preserves_all_signed64"
    ]
    try:
        validate_recipe_matches_expected(shrunk)
    except RuntimeError as exc:
        msg = str(exc)
        require(
            "CycleEncoding.offsetMax_preserves_all_signed64" in msg,
            f"shrunk recipe failed for unexpected reason: {msg}",
        )
        return {
            "status": "omitted recipe declaration rejected",
            "omittedDeclaration": "CycleEncoding.offsetMax_preserves_all_signed64",
            "error": msg,
        }
    raise RuntimeError("validate_recipe_matches_expected unexpectedly accepted a 17-declaration recipe")


def run_lean_kernel_and_controls(
    recipe: dict,
    *,
    dirty_pin_control: dict,
    scratch_guard_control: dict,
    omitted_decl_control: dict,
    rust_suite: dict | None = None,
    measure_repeats: bool = False,
) -> dict:
    lean_exe, tool_info = kernel.resolve()
    installation = (lean_exe, tool_info)

    one_shot_code = (
        "import json, sys; from pathlib import Path; "
        f"sys.path.insert(0, {str(ROOT / 'lib/python')!r}); "
        f"sys.path.insert(0, {str(ROOT / 'jobs')!r}); "
        "import lean_kernel as k; "
        "rec = json.loads(Path(sys.argv[1]).read_text()); "
        "m = k.check(rec, Path(sys.argv[2])); "
        "(Path(sys.argv[2]) / 'result-summary.json').write_text(json.dumps(m))"
    )
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="lean-check-") as td:
        rec_tmp = Path(td) / "recipe.json"
        rec_tmp.write_text(json.dumps(recipe))
        dest1 = Path(td) / "attempt1"
        sub_env = {**os.environ, "TMPDIR": str(scratch_base())}
        cold_sub = run_measured(
            [sys.executable, "-c", one_shot_code, str(rec_tmp), str(dest1)], cwd=ROOT, env=sub_env
        )
        if cold_sub["exit"] != 0:
            raise RuntimeError(f"initial lean_kernel subprocess failed:\n{cold_sub['stderr']}")
        model1 = json.loads((dest1 / "result-summary.json").read_text())
        wall1 = cold_sub["wallSeconds"]
        peak1 = cold_sub["peakKiB"]
        if model1["run"] != "completed" or model1["firstBlocker"] is not None:
            raise RuntimeError(f"lean_kernel.check failed: {json.dumps(model1, indent=2)}")
        require(
            all(d["status"] == "checked" for d in model1["declarations"]),
            "not all declarations checked in model1",
        )
        require(
            model1["control"]["status"] == "false proposition rejected",
            f"unexpected control status: {model1['control']}",
        )

        wall2 = None
        peak2 = None
        warm_inspect_wall = None
        warm_inspect_peak = None

        warm_dir = Path(td) / "warm"
        warm_dir.mkdir()
        lean_env = {
            "HOME": str(warm_dir),
            "PATH": f"{lean_exe.parent}:/usr/bin:/bin",
            "LEAN_PATH": str(warm_dir),
            "LEAN_SYSROOT": str(lean_exe.parents[1]),
            "LC_ALL": "C.UTF-8",
        }

        if measure_repeats:
            dest2 = Path(td) / "attempt2"
            rep_sub = run_measured(
                [sys.executable, "-c", one_shot_code, str(rec_tmp), str(dest2)], cwd=ROOT, env=sub_env
            )
            if rep_sub["exit"] != 0:
                raise RuntimeError(f"repeat lean_kernel subprocess failed:\n{rep_sub['stderr']}")
            model2 = json.loads((dest2 / "result-summary.json").read_text())
            wall2 = rep_sub["wallSeconds"]
            peak2 = rep_sub["peakKiB"]
            require(
                model2["modelId"] == model1["modelId"] and model2["firstBlocker"] is None,
                "repeat lean_kernel.check disagreed with initial run",
            )

        if measure_repeats or rust_suite is not None:
            shutil.copy2(CYCLE_LEAN_PATH, warm_dir / "CycleEncoding.lean")
            res_ce = run_measured(
                [str(lean_exe), "-j1", "-o", "CycleEncoding.olean", "CycleEncoding.lean"],
                cwd=warm_dir,
                env=lean_env,
            )
            require(res_ce["exit"] == 0, f"failed to compile CycleEncoding.olean:\n{res_ce['stderr']}")

        if measure_repeats:
            shutil.copy2(ROOT / "lib/lean/Inspect.lean", warm_dir / "Inspect.lean")
            shutil.copy2(BRIDGE_LEAN_PATH, warm_dir / "ExportedBridge.lean")
            for src, olean in [
                ("Inspect.lean", "Inspect.olean"),
                ("ExportedBridge.lean", "ExportedBridge.olean"),
            ]:
                res = run_measured([str(lean_exe), "-j1", "-o", olean, src], cwd=warm_dir, env=lean_env)
                require(res["exit"] == 0, f"failed to compile {olean}:\n{res['stderr']}")
            shutil.copy2(dest1 / "query-ExportedBridge.lean", warm_dir / "QueryBridge.lean")
            warm_inspect = run_measured(
                [str(lean_exe), "-j1", "QueryBridge.lean"], cwd=warm_dir, env=lean_env
            )
            require(warm_inspect["exit"] == 0, f"QueryBridge.lean failed:\n{warm_inspect['stderr']}")
            warm_inspect_wall = warm_inspect["wallSeconds"]
            warm_inspect_peak = warm_inspect["peakKiB"]

        # Negative Control A: Malformed import in negative control MUST fail with "missing import",
        # never satisfy falsification!
        bad_import_recipe = {
            **recipe,
            "id": RECIPE_ID + "-bad-import",
            "modules": [recipe["modules"][0]],
            "declarations": [d for d in recipe["declarations"] if d["module"] == "CycleEncoding"],
            "control": {**recipe["control"], "imports": ["MalformedNonExistentImport"]},
        }
        bad_import_model = kernel.check(
            bad_import_recipe, Path(td) / "bad-import", installation=installation
        )
        require(
            bad_import_model["control"]["status"] == "missing import",
            f"malformed import control expected 'missing import', got {bad_import_model['control']}",
        )
        require(bad_import_model["firstBlocker"] is not None, "malformed import control had no blocker")

        # Negative Control B: Proof hole (`sorry`) MUST be flagged as `"proof hole"` (`additional dependency`).
        hole_root = Path(td) / "hole-root"
        (hole_root / "hole").mkdir(parents=True)
        hole_lean = hole_root / "hole/HoleControl.lean"
        hole_lean.write_text(
            "namespace HoleControl\ntheorem fake : (1 : Int) = 2 := by sorry\nend HoleControl\n"
        )
        hole_recipe = {
            "schema": "lean-kernel-recipe/v1",
            "tool": "tool:lean-4.36.0",
            "policy": "foundational-v1",
            "id": "q114-hole-control/v1",
            "algorithm": "control",
            "property": "control",
            "parameters": {},
            "modules": [
                {
                    "name": "HoleControl",
                    "source": "hole/HoleControl.lean",
                    "sha256": sha256_file(hole_lean),
                    "imports": [],
                    "open": [],
                }
            ],
            "declarations": [
                {"name": "HoleControl.fake", "module": "HoleControl", "type": "(1 : Int) = 2"}
            ],
            "control": {"module": "HoleControl", "proposition": "(1 : Int) = 2"},
        }
        hole_model = kernel.check(
            hole_recipe, Path(td) / "hole-out", root=hole_root, installation=installation
        )
        require(
            hole_model["declarations"][0]["status"] == "additional dependency"
            and hole_model["declarations"][0]["dependencies"] == {"sorryAx": "proof hole"},
            f"proof hole control unexpected result: {hole_model['declarations'][0]}",
        )

        # Negative Control C: Native evaluation (`native_decide` / `_native`) MUST be flagged
        # as `"native evaluation"` (`additional dependency`) under `foundational-v1`.
        nat_lean = hole_root / "hole/NativeControl.lean"
        nat_lean.write_text(
            "namespace NativeControl\n"
            "theorem bv : ((1 : BitVec 8) + 1 == 2) = true := by native_decide\nend NativeControl\n"
        )
        nat_recipe = {
            "schema": "lean-kernel-recipe/v1",
            "tool": "tool:lean-4.36.0",
            "policy": "foundational-v1",
            "id": "q114-native-control/v1",
            "algorithm": "control",
            "property": "control",
            "parameters": {},
            "modules": [
                {
                    "name": "NativeControl",
                    "source": "hole/NativeControl.lean",
                    "sha256": sha256_file(nat_lean),
                    "imports": [],
                    "open": [],
                }
            ],
            "declarations": [
                {
                    "name": "NativeControl.bv",
                    "module": "NativeControl",
                    "type": "((1 : BitVec 8) + 1 == 2) = true",
                }
            ],
            "control": {"module": "NativeControl", "proposition": "(1 : BitVec 8) = 0"},
        }
        nat_model = kernel.check(
            nat_recipe, Path(td) / "nat-out", root=hole_root, installation=installation
        )
        require(
            nat_model["declarations"][0]["status"] == "additional dependency"
            and "native evaluation" in nat_model["declarations"][0]["dependencies"].values(),
            f"native_decide control unexpected result: {nat_model['declarations'][0]}",
        )

        # Negative Control D: Stale source digest on `ExportedBridge.lean` MUST be refused as `missing inputs`.
        stale_recipe = {
            **recipe,
            "modules": [
                recipe["modules"][0],
                {**recipe["modules"][1], "sha256": "0" * 64},
            ],
        }
        stale_model = kernel.check(stale_recipe, Path(td) / "stale-out", installation=installation)
        require(
            stale_model["run"] == "missing inputs"
            and "ExportedBridge.lean" in (stale_model["firstBlocker"] or ""),
            f"stale digest control unexpected result: {stale_model}",
        )

        # Negative Control E: Missing declaration in a Lean module MUST fail inspection cleanly.
        missing_decl_recipe = {
            "schema": "lean-kernel-recipe/v1",
            "tool": "tool:lean-4.36.0",
            "policy": "foundational-v1",
            "id": "q114-missing-decl-control/v1",
            "algorithm": "control",
            "property": "control",
            "parameters": {},
            "modules": hole_recipe["modules"],
            "declarations": [
                {
                    "name": "HoleControl.missing_theorem",
                    "module": "HoleControl",
                    "type": "(1 : Int) = 1",
                }
            ],
            "control": {"module": "HoleControl", "proposition": "(1 : Int) = 2"},
        }
        missing_decl_model = kernel.check(
            missing_decl_recipe, Path(td) / "missing-decl-out", root=hole_root, installation=installation
        )
        require(
            missing_decl_model["declarations"][0]["status"] == "missing statement"
            and missing_decl_model["firstBlocker"] == "HoleControl.missing_theorem: missing statement",
            f"missing Lean declaration control unexpected result: {missing_decl_model}",
        )

        mutation_lean_checks = None
        if rust_suite is not None:
            mut1_exp = rust_suite["mutationRemoveScaledOriginGuard"]["export"]
            mut2_exp = rust_suite["mutationExcludeNeg1"]["export"]

            # Semantic Lean check on Mutation 1 (keeping intended theorem `CircuitPreservesAllSigned64` fixed!):
            mut1_check_src = (
                "import CycleEncoding\nopen CycleEncoding\n"
                + render_circuit_lean("mut1Offset0", mut1_exp["offset0"], "(0 : BitVec 64)")
                + render_circuit_lean("mut1OffsetMax", mut1_exp["offsetMax"], "BitVec.ofInt 64 I64_MAX")
                + "\n-- 1. Pure model theorem `offsetMax_preserves_all_signed64` still holds of the old spec,\n"
                + "--    showing why an unbound mathematical theorem alone would miss the Rust mutation:\n"
                + "example : PreservesAllSigned64 specOffsetMax := offsetMax_preserves_all_signed64\n"
                + "-- 2. Request A (offset = 0) still satisfies the intended property:\n"
                + "example : mut1Offset0 = zeroOffsetCircuit := by decide\n"
                + "-- 3. Fixed intended equivalence/coverage claim on Request B FAILS semantically:\n"
                + "theorem mut1_intended_must_fail : mut1OffsetMax = zeroOffsetCircuit := by decide\n"
            )
            (warm_dir / "Mut1SemanticFail.lean").write_text(mut1_check_src)
            mut1_fail_res = run_measured(
                [str(lean_exe), "-j1", "Mut1SemanticFail.lean"], cwd=warm_dir, env=lean_env
            )
            require(
                mut1_fail_res["exit"] == 1
                and "Tactic `decide` proved that the proposition"
                in (mut1_fail_res["stdout"] + mut1_fail_res["stderr"]),
                f"Mut1SemanticFail.lean did not fail semantically via decide:\n{mut1_fail_res}",
            )

            # Kernel-checked universal impossibility proof on the actual exported `mut1OffsetMax`:
            mut1_imposs_src = (
                "import CycleEncoding\nopen CycleEncoding\n"
                + render_circuit_lean("mut1OffsetMax", mut1_exp["offsetMax"], "BitVec.ofInt 64 I64_MAX")
                + "theorem mut1_export_matches_unguarded : mut1OffsetMax = unguardedMaxCircuit := by decide\n"
                + "theorem mut1_export_loses_every_signed64 (x : BitVec 64) :\n"
                + "    ¬ ∃ (c : BitVec 63) (p : BitVec 2) (r : BitVec 1),\n"
                + "      CircuitConditionsHold mut1OffsetMax c p r = true ∧\n"
                + "      CircuitReconstruct64 mut1OffsetMax c p r = x := by\n"
                + "  have h : mut1OffsetMax = unguardedMaxCircuit := mut1_export_matches_unguarded\n"
                + "  rw [h]\n"
                + "  exact unguardedMaxCircuit_loses_every_signed64 x\n"
            )
            (warm_dir / "Mut1Impossibility.lean").write_text(mut1_imposs_src)
            mut1_imposs_res = run_measured(
                [str(lean_exe), "-j1", "Mut1Impossibility.lean"], cwd=warm_dir, env=lean_env
            )
            require(
                mut1_imposs_res["exit"] == 0,
                f"Mut1Impossibility.lean failed:\n{mut1_imposs_res['stdout']}\n{mut1_imposs_res['stderr']}",
            )

            # Semantic Lean gate-DAG check on Mutation 2 (deliberately excluding `-1`):
            mut2_dag_src = (
                "import CycleEncoding\nopen CycleEncoding\nset_option maxRecDepth 16384\n"
                + render_dag_lean("mut2Dag0", mut2_exp["offset0"])
                + "theorem mut2_keeps_other_four :\n"
                + "    dagAcceptsWitness mut2Dag0Defs mut2Dag0WordLits mut2Dag0CondLits (BitVec.ofInt 64 I64_MIN) = true ∧\n"
                + "    dagAcceptsWitness mut2Dag0Defs mut2Dag0WordLits mut2Dag0CondLits (BitVec.ofInt 64 0) = true ∧\n"
                + "    dagAcceptsWitness mut2Dag0Defs mut2Dag0WordLits mut2Dag0CondLits (BitVec.ofInt 64 1) = true ∧\n"
                + "    dagAcceptsWitness mut2Dag0Defs mut2Dag0WordLits mut2Dag0CondLits (BitVec.ofInt 64 I64_MAX) = true ∧\n"
                + "    dagAcceptsWitness mut2Dag0Defs mut2Dag0WordLits mut2Dag0CondLits (BitVec.ofInt 64 (-1)) = false := by\n"
                + "  decide\n"
            )
            (warm_dir / "Mut2ExcludeNeg1.lean").write_text(mut2_dag_src)
            mut2_dag_res = run_measured(
                [str(lean_exe), "-j1", "Mut2ExcludeNeg1.lean"], cwd=warm_dir, env=lean_env
            )
            require(
                mut2_dag_res["exit"] == 0,
                f"Mut2ExcludeNeg1.lean failed:\n{mut2_dag_res['stdout']}\n{mut2_dag_res['stderr']}",
            )

            mutation_lean_checks = {
                "removeScaledOriginGuard": {
                    "pureModelStillPassesIfUnbound": True,
                    "sourceBoundFixedClaimRejectedSemantically": True,
                    "rejectionExitCode": mut1_fail_res["exit"],
                    "rejectionWallSeconds": mut1_fail_res["wallSeconds"],
                    "exportedCircuitProvedUnsatisfiableForAllSigned64": True,
                    "impossibilityProofWallSeconds": mut1_imposs_res["wallSeconds"],
                    "impossibilityProofPeakKiB": mut1_imposs_res["peakKiB"],
                },
                "deliberatelyExcludeNeg1": {
                    "otherFourBoundaryPointsAcceptedByDag": True,
                    "neg1RejectedByExportedDag": True,
                    "dagCheckWallSeconds": mut2_dag_res["wallSeconds"],
                    "dagCheckPeakKiB": mut2_dag_res["peakKiB"],
                },
            }

    return {
        "tool": tool_info,
        "policy": kernel.load(ROOT / "lib/lean/foundational-v1.json"),
        "modelId": model1["modelId"],
        "registrationSha256": model1["registrationSha256"],
        "checkedCount": len(model1["declarations"]),
        "declarations": [
            {
                "name": d["name"],
                "module": d["module"],
                "status": d["status"],
                "dependencies": d["dependencies"],
            }
            for d in model1["declarations"]
        ],
        "negativeControls": {
            "registeredFalseProposition": {
                "proposition": model1["control"]["proposition"],
                "status": model1["control"]["status"],
            },
            "malformedImportRejected": {
                "status": bad_import_model["control"]["status"],
                "firstBlocker": bad_import_model["firstBlocker"],
            },
            "proofHoleDetected": {
                "status": hole_model["declarations"][0]["status"],
                "dependencies": hole_model["declarations"][0]["dependencies"],
            },
            "nativeEvaluationDetected": {
                "status": nat_model["declarations"][0]["status"],
                "dependencies": nat_model["declarations"][0]["dependencies"],
            },
            "staleDigestDetected": {
                "run": stale_model["run"],
                "firstBlocker": stale_model["firstBlocker"],
            },
            "missingLeanDeclarationDetected": {
                "status": missing_decl_model["declarations"][0]["status"],
                "firstBlocker": missing_decl_model["firstBlocker"],
            },
            "omittedRecipeDeclarationRejected": omitted_decl_control,
            "dirtyLocalInputRejected": dirty_pin_control,
            "preExistingScratchPreserved": scratch_guard_control,
        },
        "costs": {
            "initialFullKernelCheckSeconds": wall1,
            "initialFullKernelCheckPeakKiB": peak1,
            "repeatFullKernelCheckSeconds": wall2,
            "repeatFullKernelCheckPeakKiB": peak2,
            "warmPrecompiledInspectSeconds": warm_inspect_wall,
            "warmPrecompiledInspectPeakKiB": warm_inspect_peak,
        },
        "mutationLeanChecks": mutation_lean_checks,
    }


def merge_updated_results(stored: dict, lean_results: dict) -> dict:
    """Update `lean.costs` and `lean.negativeControls` in an existing `results.json` ONLY when
    both `modelId` and `registrationSha256` already match, preventing mixed-model records."""
    old_lean = stored.get("lean", {})
    require(
        old_lean.get("modelId") == lean_results["modelId"],
        f"refusing --update-results: stored modelId {old_lean.get('modelId')!r} "
        f"differs from checked modelId {lean_results['modelId']!r}; run --generate instead",
    )
    require(
        old_lean.get("registrationSha256") == lean_results["registrationSha256"],
        f"refusing --update-results: stored registrationSha256 {old_lean.get('registrationSha256')!r} "
        f"differs from checked registrationSha256 {lean_results['registrationSha256']!r}; run --generate instead",
    )
    updated = json.loads(json.dumps(stored))
    updated["lean"]["negativeControls"] = lean_results["negativeControls"]
    for k, v in lean_results["costs"].items():
        if v is not None:
            updated["lean"]["costs"][k] = v
    return updated


def check_mismatched_results_update_rejected(lean_results: dict) -> dict:
    """Negative control: `--update-results` must refuse to mix new costs into a `results.json`
    from a different `modelId` or `registrationSha256`."""
    bad_model = {"lean": {"modelId": "0" * 64, "registrationSha256": lean_results["registrationSha256"], "costs": {}}}
    bad_reg = {"lean": {"modelId": lean_results["modelId"], "registrationSha256": "f" * 64, "costs": {}}}
    for label, candidate in (("modelId", bad_model), ("registrationSha256", bad_reg)):
        try:
            merge_updated_results(candidate, lean_results)
        except RuntimeError as exc:
            require(f"stored {label}" in str(exc), f"unexpected error for {label}: {exc}")
        else:
            raise RuntimeError(f"merge_updated_results unexpectedly accepted mismatched {label}")
    return {"status": "mismatched modelId and registrationSha256 updates rejected"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--generate",
        action="store_true",
        help="Regenerate ExportedBridge.lean, recipe, and results.json (with repeat benchmarks)",
    )
    ap.add_argument(
        "--verify",
        action="store_true",
        help="Verify working-tree & Git trial pins, Lean kernel recipe, and negative controls",
    )
    ap.add_argument(
        "--with-rust-mutations",
        action="store_true",
        help="Also run isolated disposable Rust export & mutation checks",
    )
    ap.add_argument(
        "--measure-repeats",
        action="store_true",
        help="Measure repeat full-kernel and warm precompiled inspection timings (and update results.json if --update-results is passed)",
    )
    ap.add_argument(
        "--update-results",
        action="store_true",
        help="Update results.json lean.costs with measured repeat/warm timings when used with --measure-repeats",
    )
    args = ap.parse_args()
    if not args.generate and not args.verify:
        args.verify = True

    rev_info = verify_trial_revision()
    dirty_pin_control = check_dirty_local_input_rejected()
    scratch_guard_control = check_preexisting_scratch_preserved()
    cycles_sha = rev_info["sourceSha256"]["lib/src/bmc/bits/cycles.rs"]

    rust_suite = None
    if args.generate or args.with_rust_mutations:
        rust_suite = run_disposable_rust_suite()
        rendered_bridge = render_exported_bridge(rust_suite["uninstrumented"]["export"], cycles_sha)
        if args.generate:
            BRIDGE_LEAN_PATH.write_text(rendered_bridge)
        else:
            existing = BRIDGE_LEAN_PATH.read_text()
            require(
                existing == rendered_bridge,
                "ExportedBridge.lean differs from fresh uninstrumented Rust export",
            )
    verify_bridge_source_pin(cycles_sha)

    if args.generate:
        recipe = build_recipe()
        RECIPE_PATH.write_text(json.dumps(recipe, indent=2, ensure_ascii=False) + "\n")
    else:
        recipe = kernel.load(RECIPE_PATH)
        validate_recipe_matches_expected(recipe)
    omitted_decl_control = check_omitted_recipe_declaration_rejected()

    lean_results = run_lean_kernel_and_controls(
        recipe,
        dirty_pin_control=dirty_pin_control,
        scratch_guard_control=scratch_guard_control,
        omitted_decl_control=omitted_decl_control,
        rust_suite=rust_suite,
        measure_repeats=args.measure_repeats,
    )
    lean_results["negativeControls"]["mismatchedResultsUpdateRejected"] = (
        check_mismatched_results_update_rejected(lean_results)
    )

    summary = {
        "schema": "q114-lean-trial-results/v1",
        "trial": "Q114 · Lean",
        "revision": rev_info,
        "lean": lean_results,
    }
    if rust_suite is not None:
        # Omit the raw 803-entry gate arrays from results.json since ExportedBridge.lean stores them verbatim.
        slim_rust = json.loads(json.dumps(rust_suite))
        for key in ("uninstrumented", "mutationRemoveScaledOriginGuard", "mutationExcludeNeg1"):
            for req in ("offset0", "offsetMax"):
                row = slim_rust[key]["export"][req]
                row["gatesCount"] = len(row.pop("gates"))
                row["wordLitsCount"] = len(row.pop("wordLits"))
                row["condLitsCount"] = len(row.pop("condLits"))
        for req in ("offset0", "offsetMax"):
            b_row = slim_rust["branchProbe"]["observations"][req]
            b_row["gatesCount"] = len(b_row.pop("gates"))
            b_row["wordLitsCount"] = len(b_row.pop("wordLits"))
            b_row["condLitsCount"] = len(b_row.pop("condLits"))
        summary["disposableRust"] = slim_rust

    if args.generate:
        RESULTS_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    elif args.update_results and RESULTS_PATH.is_file():
        stored = json.loads(RESULTS_PATH.read_text())
        merged = merge_updated_results(stored, lean_results)
        RESULTS_PATH.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n")

    print(
        json.dumps(
            {
                "status": "ok",
                "mode": "generate"
                if args.generate
                else ("verify+rust" if args.with_rust_mutations else "verify"),
                "trialRevisionMatched": rev_info["allObjectsMatch"],
                "workingTreeBytesVerified": rev_info["workingTreeBytesVerified"],
                "dirtyLocalInputControl": dirty_pin_control["status"],
                "checkedDeclarations": lean_results["checkedCount"],
                "modelId": lean_results["modelId"],
                "initialFullKernelCheckSeconds": lean_results["costs"][
                    "initialFullKernelCheckSeconds"
                ],
                "repeatFullKernelCheckSeconds": lean_results["costs"][
                    "repeatFullKernelCheckSeconds"
                ],
                "warmPrecompiledInspectSeconds": lean_results["costs"][
                    "warmPrecompiledInspectSeconds"
                ],
                "rustMutationsChecked": rust_suite is not None,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
