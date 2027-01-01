#!/usr/bin/env python3
"""Bounded offline three-arm comparison of multi-parent watcher landings (Q170).

Compares:
  1. Arm 1 (`arm1_sequential_baseline`): Sequential two-parent one-head
     admissions (`land_candidate` / `merge_candidate` / `submit`) with shared
     orchestration and per-landing projection scheduling & execution.
  2. Arm 2 (`arm2_sequential_coalesced`): Sequential two-parent one-head
     admissions preserving per-member checks, receipts, causal links, and facts,
     while coalescing genuinely redundant post-admission projection renders
     across a burst (charging honestly for failed, stale, and repeated work).
  3. Arm 3 (`arm3_multiparent_prototype`): Disposable multi-parent prototype
     (`parents = [old, h_1, ..., h_k]`) confined strictly to isolated scratch
     folders, giving each member an independent disposition and lookup in one
     atomic ref transaction, and running unmodified production readers against
     the resulting commits and refs to measure tree parity, resource usage,
     conflict-isolation rebuilds, and concrete reader incompatibilities.

No production code, history formats, or live dark-run/journal state are touched.
Before importing or invoking any repository tools, process environment variables
are replaced by a strict minimal allowlist plus disposable scratch paths (honoring
an existing non-`/tmp`, non-checkout `TMPDIR` or allocating under
`~/.cache/in-the-loop/`).
"""
from __future__ import annotations

import argparse
import contextlib
from dataclasses import dataclass, field
import gzip
import io
import json
import os
from pathlib import Path
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Callable
from unittest import mock
import uuid

REPO_ROOT = Path(__file__).resolve().parents[3]
HOST_HOME = Path(os.environ.get("HOME") or str(Path.home())).resolve()
HOST_CACHE_ROOT = Path(os.environ.get("XDG_CACHE_HOME") or str(HOST_HOME / ".cache")).resolve() / "in-the-loop"
HOST_CASE_SECONDS = HOST_CACHE_ROOT / "python-case-seconds.json"
HOST_ITL_BIN = shutil.which("itl") or str(HOST_HOME / ".local/bin/itl")

# Only safe system/locale/execution keys are retained from the caller environment.
# All home, XDG, ITL, Git, jj, transfer, test-run, and credential variables are reset.
SAFE_ENV_ALLOWLIST = (
    "PATH",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TERM",
    "TZ",
    "PYTHONHASHSEED",
    "Q170_KEEP_SCRATCH",
)


def create_scratch_root(prefix: str = "q170-watcher-topology-") -> Path:
    """Honor an existing valid TMPDIR (outside /tmp and checkout), else allocate under ~/.cache/in-the-loop/."""
    given_tmp = os.environ.get("TMPDIR")
    base_dir: Path | None = None
    if given_tmp:
        cand = Path(given_tmp).expanduser().resolve()
        if cand.is_dir() and not cand.is_relative_to(Path("/tmp")) and not cand.is_relative_to(REPO_ROOT):
            base_dir = cand
    if base_dir is None:
        HOST_CACHE_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
        base_dir = HOST_CACHE_ROOT
    scratch = Path(tempfile.mkdtemp(prefix=f"{prefix}{os.getpid()}-", dir=base_dir)).resolve()
    if scratch.is_relative_to(Path("/tmp")) or scratch.is_relative_to(REPO_ROOT):
        raise RuntimeError(f"unsafe scratch location: {scratch}")
    return scratch


def isolate_process_environment(scratch: Path) -> dict[str, object]:
    """Replace os.environ with a small allowlist + explicit scratch paths before first check."""
    dirs = {
        "home": scratch / "home",
        "config": scratch / "config",
        "state": scratch / "state",
        "cache": scratch / "cache",
        "data": scratch / "data",
        "tmp": scratch / "tmp",
        "originals_home": scratch / "originals-home",
        "originals_cache": scratch / "originals-cache",
        "originals_store": scratch / "originals-store",
        "transfers_home": scratch / "transfers-home",
        "test_runs": scratch / "test-runs",
    }
    for folder in dirs.values():
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    gitconfig = dirs["config"] / "gitconfig"
    gitconfig.write_text("[user]\n\tname = Made Up\n\temail = made-up@example.com\n")
    jjconfig = dirs["config"] / "jj-config.toml"
    jjconfig.write_text('[user]\nname = "Made Up"\nemail = "made-up@example.com"\n')

    preserved = {k: os.environ[k] for k in SAFE_ENV_ALLOWLIST if k in os.environ}
    dropped_count = len(set(os.environ) - set(preserved))

    isolated_vars = {
        "HOME": str(dirs["home"]),
        "XDG_CONFIG_HOME": str(dirs["config"]),
        "XDG_STATE_HOME": str(dirs["state"]),
        "XDG_CACHE_HOME": str(dirs["cache"]),
        "XDG_DATA_HOME": str(dirs["data"]),
        "TMPDIR": str(dirs["tmp"]),
        "ITL_ORIGINALS_HOME": str(dirs["originals_home"]),
        "ITL_ORIGINALS_CACHE": str(dirs["originals_cache"]),
        "ITL_ORIGINALS_STORE": f"dir:{dirs['originals_store']}",
        "ITL_ORIGINALS_RESERVE": "0",
        "ITL_ORIGINALS_UPLOAD": "manual",
        "ITL_TRANSFERS_HOME": str(dirs["transfers_home"]),
        "ITL_TEST_RUNS": str(dirs["test_runs"]),
        "ITL_LANDING_RELAY": "off",
        "ITL_HOOKS": "off",
        "VERIFY_MACHINE_CONFIG": "",
        "GIT_CONFIG_GLOBAL": str(gitconfig),
        "GIT_CONFIG_NOSYSTEM": "1",
        "JJ_CONFIG": str(jjconfig),
        "JJ_USER": "Made Up",
        "JJ_EMAIL": "made-up@example.com",
        "GIT_AUTHOR_NAME": "Made Up",
        "GIT_AUTHOR_EMAIL": "made-up@example.com",
        "GIT_COMMITTER_NAME": "Made Up",
        "GIT_COMMITTER_EMAIL": "made-up@example.com",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    os.environ.clear()
    os.environ.update(preserved)
    os.environ.update(isolated_vars)

    for var_name in (
        "HOME",
        "XDG_CONFIG_HOME",
        "XDG_STATE_HOME",
        "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
        "TMPDIR",
        "ITL_ORIGINALS_HOME",
        "ITL_ORIGINALS_CACHE",
        "ITL_TRANSFERS_HOME",
        "ITL_TEST_RUNS",
        "GIT_CONFIG_GLOBAL",
        "JJ_CONFIG",
    ):
        resolved = Path(os.environ[var_name]).resolve()
        if not resolved.is_relative_to(scratch):
            raise RuntimeError(f"{var_name} escaped scratch root: {resolved}")
    if not os.environ["ITL_ORIGINALS_STORE"].startswith(f"dir:{scratch}"):
        raise RuntimeError("ITL_ORIGINALS_STORE escaped scratch root")

    return {
        "scratchParent": scratch.parent.name,
        "outsideTmp": not scratch.is_relative_to(Path("/tmp")),
        "outsideCheckout": not scratch.is_relative_to(REPO_ROOT),
        "retainedAllowlistKeys": sorted(preserved),
        "isolatedEnvKeys": sorted(isolated_vars),
        "droppedInheritedEnvCount": dropped_count,
        "originalsStoreScheme": "dir",
        "liveHomeUntouched": Path(os.environ["HOME"]).resolve() != HOST_HOME,
    }


def _bootstrap_imports() -> None:
    for extra in (REPO_ROOT, REPO_ROOT / "llm-dlc/tools", REPO_ROOT / "lib/tools", REPO_ROOT / "jobs"):
        text = str(extra)
        if text not in sys.path:
            sys.path.insert(0, text)


def _dir_bytes(folder: Path) -> int:
    total = 0
    if not folder.exists():
        return 0
    for root_dir, _, files in os.walk(folder):
        base = Path(root_dir)
        for name in files:
            target = base / name
            try:
                if not target.is_symlink():
                    total += target.lstat().st_size
            except OSError:
                continue
    return total


def _proc_wchar() -> int | None:
    try:
        for line in Path("/proc/self/io").read_text().splitlines():
            if line.startswith("wchar:"):
                return int(line.split(":", 1)[1].strip())
    except OSError:
        return None
    return None


def _total_rusage_cpu() -> tuple[float, float]:
    self_ru = resource.getrusage(resource.RUSAGE_SELF)
    child_ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    return self_ru.ru_utime + self_ru.ru_stime, child_ru.ru_utime + child_ru.ru_stime


def _cumulative_process_maxrss_kb() -> int:
    self_ru = resource.getrusage(resource.RUSAGE_SELF)
    child_ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    return max(int(self_ru.ru_maxrss), int(child_ru.ru_maxrss))


def inspect_execution_caps(elapsed_seconds: float) -> dict[str, object]:
    """Distinguish required CLAUDE.md inline probe settings from inspected /proc and /sys/fs/cgroup runtime facts."""
    required_mem_bytes = 4 * 1024**3
    cgroup_rel = ""
    mem_max_raw = "unavailable"
    swap_max_raw = "unavailable"
    mem_peak_raw = "unavailable"
    mem_max_bytes: int | None = None
    swap_max_bytes: int | None = None
    oom_score_adj: int | None = None

    with contextlib.suppress(OSError):
        for line in Path("/proc/self/cgroup").read_text().splitlines():
            parts = line.split(":", 2)
            if len(parts) == 3 and parts[0] == "0":
                cgroup_rel = parts[2].strip()
                break
    if cgroup_rel.startswith("/"):
        cg_dir = Path("/sys/fs/cgroup") / cgroup_rel.lstrip("/")
        with contextlib.suppress(OSError):
            mem_max_raw = (cg_dir / "memory.max").read_text().strip()
            if mem_max_raw.isdigit():
                mem_max_bytes = int(mem_max_raw)
        with contextlib.suppress(OSError):
            swap_max_raw = (cg_dir / "memory.swap.max").read_text().strip()
            if swap_max_raw.isdigit():
                swap_max_bytes = int(swap_max_raw)
        with contextlib.suppress(OSError):
            if (cg_dir / "memory.peak").is_file():
                mem_peak_raw = (cg_dir / "memory.peak").read_text().strip()

    with contextlib.suppress(OSError, ValueError):
        oom_score_adj = int(Path("/proc/self/oom_score_adj").read_text().strip())

    cgroup_4g_active = mem_max_bytes == required_mem_bytes and swap_max_bytes == 0
    choom_500_active = oom_score_adj is not None and oom_score_adj >= 500
    rlimit_as = list(resource.getrlimit(resource.RLIMIT_AS))

    return {
        "requiredInlineProbeSettings": {
            "prescribedCommandWrapper": "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300",
            "requiredWallTimeoutSeconds": 300,
            "requiredCgroupMemoryMaxBytes": required_mem_bytes,
            "requiredCgroupMemorySwapMaxBytes": 0,
            "requiredOomScoreAdj": 500,
        },
        "observedRuntimeEnvironment": {
            "cgroupV2ScopeUnit": Path(cgroup_rel).name if cgroup_rel else "unavailable",
            "cgroupMemoryMaxRaw": mem_max_raw,
            "cgroupMemorySwapMaxRaw": swap_max_raw,
            "cgroupMemoryPeakRaw": mem_peak_raw,
            "cgroupFourGiBCapActive": cgroup_4g_active,
            "oomScoreAdj": oom_score_adj,
            "choom500Active": choom_500_active,
            "rlimitAddressSpaceBytes": rlimit_as,
            "observedElapsedSeconds": elapsed_seconds,
            "within300sWallBudget": elapsed_seconds <= 300.0,
            "observedCumulativeMaxRssKb": _cumulative_process_maxrss_kb(),
            "qualification": (
                "Prescribed 4 GiB MemoryMax and 0 MemorySwapMax cgroup v2 scope verified active via /sys/fs/cgroup."
                if cgroup_4g_active
                else (
                    "4 GiB cgroup v2 scope was NOT active in this process environment "
                    f"(memory.max={mem_max_raw!r}, memory.swap.max={swap_max_raw!r}; user D-Bus scope unavailable in "
                    "container sandbox). Direct timeout or observed RSS does not substitute for the required 4 GiB "
                    "cgroup scope; verify with the prescribed systemd-run --user wrapper in a host/reviewer session."
                )
            ),
        },
    }


@dataclass
class ProducerMember:
    name: str
    rev: str
    branch_base: str
    depends_on: list[str] = field(default_factory=list)
    arrival_offset_ms: float = 0.0
    expected_disposition: str | tuple[str, ...] = "accepted"
    notes: str = ""

    def matches_disposition(self, actual_state: str) -> bool:
        if isinstance(self.expected_disposition, tuple):
            return actual_state in self.expected_disposition
        return actual_state == self.expected_disposition


@dataclass
class ArmOutcome:
    arm: str
    cache_mode: str
    final_line: str
    final_tree: str
    post_landing_line: str
    post_landing_tree: str
    admitted_merge_parents: list[str]
    member_dispositions: dict[str, dict[str, object]]
    metrics: dict[str, object]
    projection_summary: dict[str, object]
    notes: list[str] = field(default_factory=list)


class StudyArena:
    """Manages the disposable base template and per-arm isolated repositories."""

    def __init__(self, scratch_root: Path):
        self.scratch_root = scratch_root
        self.template_dir = scratch_root / "template"
        self.runs_dir = scratch_root / "runs"
        self.runs_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.base_sha = ""
        self._build_template()

    def _run_cmd(self, cwd: Path, env: dict[str, str], *args: str) -> str:
        done = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True)
        if done.returncode != 0:
            raise RuntimeError(f"command {' '.join(args)} failed in {cwd}: {done.stderr or done.stdout}")
        return done.stdout.strip()

    def _build_template(self) -> None:
        from factory.briefs import durable_brief

        self.template_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        root = self.template_dir / "root"
        remote = self.template_dir / "remote.git"
        root.mkdir(mode=0o700)
        env = dict(os.environ)

        self._run_cmd(root, env, "git", "init", "-q", "--bare", str(remote))
        self._run_cmd(root, env, "jj", "--quiet", "git", "init", "--colocate")
        self._run_cmd(root, env, "git", "remote", "add", "origin", str(remote))

        lib_tools_dir = REPO_ROOT / "lib/tools"
        copied_paths = [
            *(
                f"{place}/{p.name}"
                for place in ("lib/tools", "build/checks")
                for p in sorted(lib_tools_dir.glob("*.py"))
                if p.name == "test_costs.py"
                or (not p.name.startswith("test_") and p.name != "tests_leave_nothing.py")
            ),
            "llm-dlc/tools/git_objects.py", "llm-dlc/tools/measure.py",
            *(name for name in ("build/libs/git_objects.py", "build/libs/measure.py") if (REPO_ROOT / name).is_file()),
            "verification/layout.py",
            "jobs/immutable.py",
            "jobs/script_inventory.py",
            "jobs/factory/__init__.py",
            "factory/base/__init__.py",
            "factory/base/person.py",
            "build/__init__.py",
            "build/libs/__init__.py",
            "build/libs/person.py",
            "factory/briefs/__init__.py",
            "factory/briefs/regression_record.py",
            ".itl/events/landings.toml",
            ".itl/events/pairs.toml",
            ".itl/events/pair-dispatch.toml",
            *(
                f"build/checks/test_guards/{p.name}"
                for p in (REPO_ROOT / "build/checks/test_guards").iterdir()
                if p.is_file()
            ),
        ]
        for rel in copied_paths:
            src = REPO_ROOT / rel
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        brief_doc = durable_brief.build(
            brief_id="study-brief-q170",
            body="# Study durable brief\n\nInvented durable brief fixture for Q170 merge reconciliation.\n",
            flat_settings={"kind": "product", "review": "none"},
            origins={},
            embed_templates=False,
        )
        baseline_payload = {
            "schema": "test-cost-baseline/v1",
            "revision": "000000000000",
            "read": {
                "jobs": [],
                "left_out_loops": [],
                "session_logs": [],
                "sessions_without_a_log_here": [],
            },
            "evidence": {"python": {}, "rust": {}},
            "exceptions": {"python": [], "rust": []},
        }
        baseline_gz = gzip.compress(json.dumps(baseline_payload, sort_keys=True).encode(), mtime=0)

        files: dict[str, bytes | str] = {
            ".gitignore": "llm-dlc/traces/*/logs/\nllm-dlc/loop-summaries/\n__pycache__/\n/lib/target/\n",
            "lib/Cargo.toml": (
                '[package]\nname = "q170-study-standin"\nversion = "0.1.0"\nedition = "2021"\n'
                '[profile.test-fast]\ninherits = "dev"\n'
            ),
            "lib/src/lib.rs": "pub fn baseline_value() -> i32 { 7 }\n",
            "checks/dep_input.py": "FEATURE_VALUE = 4\n",
            "checks/test_slice.py": (
                "import unittest\n"
                "import dep_input\n\n"
                "class SliceCheck(unittest.TestCase):\n"
                "    def test_baseline(self):\n"
                "        self.assertEqual(dep_input.FEATURE_VALUE, 4)\n"
            ),
            "lib/tests/costs.json": json.dumps(
                {
                    "rust": [],
                    "python": [
                        {
                            "file": "checks/test_slice.py",
                            "name": "SliceCheck.test_baseline",
                            "tier": "unit",
                            "cost": {},
                        }
                    ],
                },
                indent=2,
            )
            + "\n",
            "verification/test-costs/baseline.json.gz": baseline_gz,
            "verification/findings.md": (
                "# Verification Findings\n\n"
                "## VF-001: Baseline study entry\n\n"
                "Baseline finding entry in the disposable fixture.\n\n"
                "## VF-065: Review candidates register\n\n"
                "Register anchor for candidate-page projection.\n"
            ),
            "verification/finding-ids.json": json.dumps({"schema": "finding-ids/v1", "numbered": {}}, indent=1) + "\n",
            "verification/review-candidates.json": json.dumps(
                {"schema": "review-candidates/v1", "decisions": {}}, indent=2
            )
            + "\n",
            "verification/review-candidates.md": "# Review candidates\n",
            "verification/sample_tool.py": "#!/usr/bin/env python3\nprint('sample-tool-v1')\n",
            "llm-dlc/allowlist.json": json.dumps({"approved": {}, "proposals": {}}, indent=2) + "\n",
            "llm-dlc/reviewed-findings.json": json.dumps({"reviewed": {}}, indent=2) + "\n",
            "llm-dlc/loops/queue.jsonl": (
                '{"time":"2026-12-27T00:00:01Z","event":"seeded","entry":"base-1"}\n'
                '{"time":"2026-12-27T00:00:02Z","event":"seeded","entry":"base-2"}\n'
            ),
            "briefs/accepted/study-brief.md": brief_doc["raw"],
            "docs/old_guide.md": "# Guide\n\nLine one of the guide.\nLine two of the guide.\n",
            "src/shared.py": "VALUE = 'baseline'\n",
            "src/lib_mod.py": (
                "def parse_entry_v1(text: str) -> str:\n"
                "    return text.strip().upper()\n\n"
                "def existing_caller(raw: str) -> str:\n"
                "    return parse_entry_v1(raw)\n"
            ),
        }
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                path.write_bytes(content)
            else:
                path.write_text(content)

        self._run_cmd(root, env, "jj", "--quiet", "commit", "-m", "Install Q170 study baseline")
        self.base_sha = self._run_cmd(root, env, "jj", "--quiet", "log", "--no-graph", "-r", "@-", "-T", "commit_id")
        self._run_cmd(root, env, "jj", "--quiet", "bookmark", "set", "main", "-r", self.base_sha)
        self._run_cmd(root, env, "jj", "--quiet", "bookmark", "set", "develop", "-r", self.base_sha)
        self._run_cmd(root, env, "jj", "--quiet", "git", "push", "--bookmark", "main", "--remote", "origin")
        self._run_cmd(root, env, "jj", "--quiet", "git", "push", "--bookmark", "develop", "--remote", "origin")

    def instantiate(self, label: str) -> dict[str, Path]:
        """Clone the prepared template into a fresh per-scenario directory."""
        box = self.runs_dir / f"{label}-{uuid.uuid4().hex[:8]}"
        box.mkdir(mode=0o700, parents=True, exist_ok=True)
        root = box / "root"
        remote = box / "remote.git"
        shutil.copytree(self.template_dir / "root", root, symlinks=True)
        shutil.copytree(self.template_dir / "remote.git", remote, symlinks=True)
        subprocess.run(["git", "-C", str(root), "remote", "set-url", "origin", str(remote)], check=True)
        for sub in ("state", "cache", "data", "tmp", "originals-home", "originals-cache", "originals-store"):
            (box / sub).mkdir(mode=0o700, parents=True, exist_ok=True)
        return {
            "box": box,
            "root": root,
            "remote": remote,
            "state": box / "state",
            "cache": box / "cache",
            "data": box / "data",
            "tmp": box / "tmp",
            "originals_home": box / "originals-home",
            "originals_cache": box / "originals-cache",
            "originals_store": box / "originals-store",
        }

    def fork_prepared_box(self, prepared: dict[str, Path], arm_label: str, *, warm_caches: bool = False) -> dict[str, Path]:
        """Copy a scenario's prepared history identically for one arm so SHAs and inputs match bit-for-bit."""
        box = self.runs_dir / f"{arm_label}-{uuid.uuid4().hex[:8]}"
        box.mkdir(mode=0o700, parents=True, exist_ok=True)
        for name in ("root", "remote.git", "originals-home", "originals-store"):
            src = prepared["box"] / name
            dst = box / name
            if src.exists():
                shutil.copytree(src, dst, symlinks=True)
            else:
                dst.mkdir(mode=0o700, parents=True, exist_ok=True)
        subprocess.run(["git", "-C", str(box / "root"), "remote", "set-url", "origin", str(box / "remote.git")], check=True)
        for cache_dir in ("state", "cache", "originals-cache"):
            dst = box / cache_dir
            src = prepared["box"] / cache_dir
            if warm_caches and src.exists():
                shutil.copytree(src, dst, symlinks=True)
            else:
                dst.mkdir(mode=0o700, parents=True, exist_ok=True)
        for sub in ("data", "tmp"):
            (box / sub).mkdir(mode=0o700, parents=True, exist_ok=True)
        return {
            "box": box,
            "root": box / "root",
            "remote": box / "remote.git",
            "state": box / "state",
            "cache": box / "cache",
            "data": box / "data",
            "tmp": box / "tmp",
            "originals_home": box / "originals-home",
            "originals_cache": box / "originals-cache",
            "originals_store": box / "originals-store",
        }


@contextlib.contextmanager
def bind_box_context(box_paths: dict[str, Path]):
    """Point sync, artifacts, CaptureStore, writer scratch, and XDG directories at one disposable box."""
    from factory.older import sync
    from factory.base import places

    root = box_paths["root"]
    state = box_paths["state"]
    changes = root / "llm-dlc"
    env_patch = {
        "XDG_STATE_HOME": str(state),
        "XDG_CACHE_HOME": str(box_paths["cache"]),
        "XDG_DATA_HOME": str(box_paths["data"]),
        "TMPDIR": str(box_paths["tmp"]),
        "ITL_ORIGINALS_HOME": str(box_paths["originals_home"]),
        "ITL_ORIGINALS_CACHE": str(box_paths["originals_cache"]),
        "ITL_ORIGINALS_STORE": f"dir:{box_paths['originals_store']}",
        "ITL_ORIGINALS_RESERVE": "0",
        "ITL_ORIGINALS_UPLOAD": "manual",
        "ITL_LANDING_RELAY": "off",
        "ITL_HOOKS": "off",
    }
    sync_patches = {
        "REPO": root,
        "STATE": state,
        "CHECK_CACHE": state / "checked-commits.json",
        "SCAN_CACHE": state / "scanned-blobs.json",
        "PERF_LOG": state / "perf.jsonl",
        "CHANGES": changes,
        "TRACES": changes / "traces",
        "INDEX": changes / "index.json",
        "CHANGES_README": changes / "README.md",
        "ALLOWLIST": changes / "allowlist.json",
        "REVIEWED": changes / "reviewed-findings.json",
        "jj": lambda *args: subprocess.run([sync.JJ, "--quiet", *args], cwd=root, capture_output=True, text=True),
    }
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.dict(os.environ, env_patch))
        for attr, val in sync_patches.items():
            if hasattr(sync, attr):
                stack.enter_context(mock.patch.object(sync, attr, val))
        yield sync.services(), places


def git_run(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "--no-replace-objects", *args], cwd=root, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def jj_run(root: Path, *args: str) -> str:
    done = subprocess.run(["jj", "--no-pager", "--quiet", *args], cwd=root, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def make_commit_on(
    root: Path,
    parent_rev: str,
    message: str,
    *,
    writes: dict[str, str | bytes] | None = None,
    deletes: tuple[str, ...] = (),
    renames: tuple[tuple[str, str], ...] = (),
    extra_parents: tuple[str, ...] = (),
) -> str:
    """Create an immutable producer commit on `parent_rev` via Git index plumbing without touching working copy @."""
    fd, idx_raw = tempfile.mkstemp(prefix="q170-idx-", dir=os.environ["TMPDIR"])
    os.close(fd)
    idx_path = Path(idx_raw)
    idx_path.unlink(missing_ok=True)
    env = {**os.environ, "GIT_INDEX_FILE": str(idx_path)}
    try:
        subprocess.run(
            ["git", "--no-replace-objects", "read-tree", parent_rev],
            cwd=root,
            env=env,
            check=True,
            capture_output=True,
        )
        for old_rel, new_rel in renames:
            ls_line = git_run(root, "ls-tree", parent_rev, "--", old_rel)
            if not ls_line:
                raise RuntimeError(f"rename source missing at {parent_rev}:{old_rel}")
            meta = ls_line.split("\t", 1)[0].split()
            mode, blob_oid = meta[0], meta[2]
            subprocess.run(
                ["git", "--no-replace-objects", "update-index", "--add", "--cacheinfo", f"{mode},{blob_oid},{new_rel}"],
                cwd=root,
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "--no-replace-objects", "update-index", "--force-remove", "--", old_rel],
                cwd=root,
                env=env,
                check=True,
                capture_output=True,
            )
        for rel in deletes:
            subprocess.run(
                ["git", "--no-replace-objects", "update-index", "--force-remove", "--", rel],
                cwd=root,
                env=env,
                check=True,
                capture_output=True,
            )
        for rel, content in (writes or {}).items():
            raw = content if isinstance(content, bytes) else content.encode()
            blob_oid = subprocess.run(
                ["git", "--no-replace-objects", "hash-object", "-w", "--stdin"],
                cwd=root,
                env=env,
                input=raw,
                check=True,
                capture_output=True,
            ).stdout.decode().strip()
            subprocess.run(
                ["git", "--no-replace-objects", "update-index", "--add", "--cacheinfo", f"100644,{blob_oid},{rel}"],
                cwd=root,
                env=env,
                check=True,
                capture_output=True,
            )
        tree_oid = subprocess.run(
            ["git", "--no-replace-objects", "write-tree"],
            cwd=root,
            env=env,
            check=True,
            capture_output=True,
        ).stdout.decode().strip()
        parent_args = [arg for p in (parent_rev, *extra_parents) for arg in ("-p", p)]
        commit_sha = subprocess.run(
            ["git", "--no-replace-objects", "commit-tree", tree_oid, *parent_args],
            cwd=root,
            env=env,
            input=message.encode(),
            check=True,
            capture_output=True,
        ).stdout.decode().strip()
        git_run(root, "update-ref", f"refs/heads/q170-p-{commit_sha[:12]}-{uuid.uuid4().hex[:6]}", commit_sha)
        jj_run(root, "--ignore-working-copy", "git", "import")
        return commit_sha
    finally:
        idx_path.unlink(missing_ok=True)


def seal_trace_cut(
    box_paths: dict[str, Path],
    session_id: str,
    messages: list[str],
    *,
    ended: str,
    change_id: str,
    summary: str,
) -> tuple[str, dict[str, object]]:
    """Create a real CaptureStore redacted cut and return (cut_sha256, manifest_dict)."""
    from capture_store import CaptureStore
    from factory.older import sync

    with bind_box_context(box_paths) as (services, _):
        src_jsonl = box_paths["box"] / f"{session_id}.jsonl"
        rows = [
            json.dumps(
                {
                    "type": "user",
                    "timestamp": ended,
                    "message": {"role": "user", "content": msg},
                }
            )
            for msg in messages
        ]
        src_jsonl.write_text("\n".join(rows) + "\n")
        redact = services.state.Redactor(at=git_run(box_paths["root"], "rev-parse", "HEAD"))
        _, log_meta = CaptureStore().snapshot(src_jsonl, session_id, f"stream-{session_id}", redact)
        cut_sha = log_meta["sha256"]
        manifest = {
            "schema": sync.SCHEMA,
            "session_id": session_id,
            "started": "2026-12-27T00:00:00Z",
            "ended": ended,
            "redaction_policy": services.state.REDACTION_POLICY,
            "log": dict(log_meta),
            "subagents": [],
            "commits": [
                {
                    "change_id": change_id,
                    "commit_id": None,
                    "immutable": False,
                    "summary": summary,
                    "body": "",
                    "log_sha256": cut_sha,
                }
            ],
            "logs": {
                cut_sha: {
                    "bytes": log_meta["bytes"],
                    "lines": log_meta["lines"],
                    "gzip_bytes": None,
                    "url": None,
                    "cutId": log_meta["cutId"],
                    "stream": log_meta["stream"],
                    "generation": log_meta["generation"],
                }
            },
        }
        return cut_sha, manifest


def warm_box_caches(box_paths: dict[str, Path], candidate_revs: list[str]) -> None:
    """Populate ScanCache and CheckCache on the box before running a warm-cache measurement."""
    import checkpoint
    from factory.landing.commit_writer import Authority, LINE

    with bind_box_context(box_paths) as (services, _):
        authority = Authority(box_paths["root"])
        tip = authority.ref(LINE)
        redact = services.state.Redactor(at=tip)
        for rev in candidate_revs:
            if authority.ancestor(rev, tip):
                continue
            commits, blobs = checkpoint.outgoing(services, rev, [tip])
            checkpoint.scan(services, redact, commits, blobs, rev, [tip], landing_root=authority.root)


IMMEDIATE_PROJECTIONS = ("finding-numbers", "test-costs", "script-inventory", "candidate-page")


class Instrumentation:
    """Measures CPU, wall time, disk footprint proxies, writer scratch snapshots, checks, renders, and latencies."""

    def __init__(self, box_paths: dict[str, Path]):
        self.box_paths = box_paths
        self.verification_checks = 0
        self.combined_gate_checks = 0
        self.renderer_attempts: dict[str, int] = {}
        self.renderer_executed: dict[str, int] = {}
        self.renderer_covered: dict[str, int] = {}
        self.renderer_failed: dict[str, int] = {}
        self.peak_single_scratch_dir_bytes = 0
        self.exited_scratch_bytes_sum = 0
        self.retries = 0
        self.rebuilds = 0
        self._t0 = 0.0
        self._cpu0 = (0.0, 0.0)
        self._disk0 = 0
        self._wchar0: int | None = None
        self._git_objs0 = 0

    def _count_git_objects(self) -> int:
        out = git_run(self.box_paths["root"], "rev-list", "--all", "--objects")
        return len(out.splitlines()) if out else 0

    @contextlib.contextmanager
    def active(self):
        from factory.base import places
        from factory.landing import writer_checks
        import writer_projections

        real_scratch = places.scratch
        real_evaluate = writer_checks.Evidence.evaluate
        real_render = writer_projections.render

        @contextlib.contextmanager
        def tracked_scratch(prefix: str):
            with real_scratch(prefix) as tmp_str:
                try:
                    yield tmp_str
                finally:
                    used = _dir_bytes(Path(tmp_str))
                    self.exited_scratch_bytes_sum += used
                    if used > self.peak_single_scratch_dir_bytes:
                        self.peak_single_scratch_dir_bytes = used

        def tracked_evaluate(ev_self, request, satisfied):
            self.verification_checks += 1
            return real_evaluate(ev_self, request, satisfied)

        def tracked_render(services, authority, event, acts=lambda: True):
            handler = event["handler"]
            self.renderer_attempts[handler] = self.renderer_attempts.get(handler, 0) + 1
            try:
                res = real_render(services, authority, event, acts)
            except Exception:
                self.renderer_failed[handler] = self.renderer_failed.get(handler, 0) + 1
                raise
            if isinstance(res, dict) and res.get("state") in ("covered", "not-applicable"):
                self.renderer_covered[handler] = self.renderer_covered.get(handler, 0) + 1
            else:
                self.renderer_executed[handler] = self.renderer_executed.get(handler, 0) + 1
            return res

        self._disk0 = sum(
            _dir_bytes(self.box_paths[k])
            for k in ("root", "state", "cache", "originals_home", "originals_cache", "originals_store")
        )
        self._wchar0 = _proc_wchar()
        self._git_objs0 = self._count_git_objects()
        self._cpu0 = _total_rusage_cpu()
        self._t0 = time.perf_counter()

        with (
            mock.patch.object(places, "scratch", tracked_scratch),
            mock.patch("factory.landing.writer_commit.scratch", tracked_scratch),
            mock.patch("writer_projections.scratch", tracked_scratch),
            mock.patch.object(writer_checks.Evidence, "evaluate", tracked_evaluate),
            mock.patch.object(writer_projections, "render", tracked_render),
        ):
            yield

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self._t0) * 1000.0

    def finalize(
        self,
        *,
        authority,
        initial_journal: str,
        member_latencies_ms: dict[str, float],
    ) -> dict[str, object]:
        from factory.landing.commit_writer import JOURNAL

        wall_s = time.perf_counter() - self._t0
        batch_settled_ms = round(wall_s * 1000.0, 3)
        cpu_self1, cpu_child1 = _total_rusage_cpu()
        cpu_self = max(0.0, cpu_self1 - self._cpu0[0])
        cpu_child = max(0.0, cpu_child1 - self._cpu0[1])
        disk1 = sum(
            _dir_bytes(self.box_paths[k])
            for k in ("root", "state", "cache", "originals_home", "originals_cache", "originals_store")
        )
        wchar1 = _proc_wchar()
        wchar_delta = (
            max(0, wchar1 - self._wchar0)
            if (wchar1 is not None and self._wchar0 is not None)
            else None
        )
        net_footprint_plus_scratch = max(0, disk1 - self._disk0) + self.exited_scratch_bytes_sum
        git_objs_delta = max(0, self._count_git_objects() - self._git_objs0)

        # Classify every canonical descriptor added since initial_journal by its actual submission kind!
        final_journal = authority.ref(JOURNAL)
        new_j_oids = (
            git_run(self.box_paths["root"], "rev-list", "--reverse", "--first-parent", f"{initial_journal}..{final_journal}").split()
            if final_journal != initial_journal
            else []
        )
        adm_commits = 0
        proj_commits = 0
        interloper_commits = 0
        satisfied_descriptors = 0
        for _, desc in authority.descriptors(new_j_oids):
            sub = desc.get("submission", "")
            if desc.get("kind") == "SubmissionSatisfied":
                satisfied_descriptors += 1
            elif desc.get("kind") == "CommitLanded":
                if sub.startswith("projection/"):
                    proj_commits += 1
                elif sub.startswith("land-interloper/"):
                    interloper_commits += 1
                else:
                    adm_commits += 1

        # Also inspect LandingRequested records for projection/* to count causal `because` inputs per render commit!
        proj_because_counts: list[int] = []
        with contextlib.suppress(Exception):
            rec_rows = authority.record.read()["records"]
            landed_ids = {r["id"] for r in rec_rows if r["kind"] == "CommitLanded" and not r["data"].get("submission", "").startswith("projection/")}
            for r in rec_rows:
                if r["kind"] == "LandingRequested" and r["data"].get("submission", "").startswith("projection/"):
                    proj_because_counts.append(sum(1 for inp in r.get("inputs", ()) if inp in landed_ids))

        lat_values = list(member_latencies_ms.values())
        lat_summary = (
            {
                "count": len(lat_values),
                "first_ms": round(min(lat_values), 3),
                "mean_ms": round(statistics.mean(lat_values), 3),
                "p50_ms": round(statistics.median(lat_values), 3),
                "max_ms": round(max(lat_values), 3),
                "batch_settled_ms": batch_settled_ms,
                "by_member_ms": {k: round(v, 3) for k, v in member_latencies_ms.items()},
            }
            if lat_values
            else {
                "count": 0,
                "first_ms": None,
                "mean_ms": None,
                "p50_ms": None,
                "max_ms": None,
                "batch_settled_ms": batch_settled_ms,
                "by_member_ms": {},
            }
        )
        return {
            "wall_seconds": round(wall_s, 6),
            "cpu_self_seconds": round(cpu_self, 6),
            "cpu_children_seconds": round(cpu_child, 6),
            "cpu_total_seconds": round(cpu_self + cpu_child, 6),
            "net_footprint_plus_scratch_bytes": net_footprint_plus_scratch,
            "parent_proc_wchar_bytes": wchar_delta,
            "child_block_write_bytes": "unavailable (POSIX wait4 rusage omits per-child storage write byte counters)",
            "peak_single_scratch_dir_bytes": self.peak_single_scratch_dir_bytes,
            "exited_scratch_bytes_sum": self.exited_scratch_bytes_sum,
            "cumulative_process_maxrss_kb": _cumulative_process_maxrss_kb(),
            "verification_checks": self.verification_checks,
            "combined_gate_checks": self.combined_gate_checks,
            "renderer_attempts_total": sum(self.renderer_attempts.values()),
            "renderer_invocations_total": sum(self.renderer_executed.values()),
            "renderer_executed_by_kind": dict(sorted(self.renderer_executed.items())),
            "renderer_covered_by_kind": dict(sorted(self.renderer_covered.items())),
            "renderer_failed_by_kind": dict(sorted(self.renderer_failed.items())),
            "admission_commits_on_line": adm_commits,
            "projection_commits_on_line": proj_commits,
            "injected_interloper_commits": interloper_commits,
            "satisfied_descriptors": satisfied_descriptors,
            "total_commits_on_line": adm_commits + proj_commits + interloper_commits,
            "projection_causal_because_counts": proj_because_counts,
            "git_objects_created": git_objs_delta,
            "retries": self.retries,
            "rebuilds": self.rebuilds,
            "per_member_admission_latency_ms": lat_summary,
        }


def _schedule_new_landings(authority, scheduled_ids: set[str]) -> list[dict]:
    """Reconcile new CommitLanded descriptors and call writer_projections.schedule once per event."""
    import writer_projections

    with authority.ledger() as ledger:
        authority.reconcile(ledger)
        rows = ledger.db.execute(
            "SELECT id, payload FROM events WHERE kind='CommitLanded' ORDER BY seq ASC"
        ).fetchall()
    scheduled = []
    for row in rows:
        ev_id = row[0]
        if ev_id in scheduled_ids:
            continue
        scheduled_ids.add(ev_id)
        event = json.loads(row[1])
        res = writer_projections.schedule(authority, event)
        scheduled.append({"event": ev_id, "after": event["after"], **res})
    return scheduled


def _due_immediate_projections(authority) -> list[str]:
    placeholders = ",".join("?" for _ in IMMEDIATE_PROJECTIONS)
    now = time.time()
    with authority.ledger() as ledger:
        rows = ledger.db.execute(
            f"""SELECT DISTINCT consumer FROM deliveries
            WHERE consumer IN ({placeholders})
            AND state IN ('pending', 'retry') AND due <= ?""",
            (*IMMEDIATE_PROJECTIONS, now),
        ).fetchall()
    due_set = {row[0] for row in rows}
    return [name for name in IMMEDIATE_PROJECTIONS if name in due_set]


def _drain_projections_arm1(services, authority) -> list[dict]:
    """Arm 1: standard immediate projection consumption after each landing."""
    from factory.landing import writer_effects

    receipts = []
    seen_landings: set[str] = set()
    while True:
        due = _due_immediate_projections(authority)
        if not due:
            break
        for name in due:
            batch = writer_effects.consume(services, authority, name, 32)
            for item in batch:
                if item["state"] != "done":
                    raise RuntimeError(f"projection {name} failed in Arm 1: {item}")
            receipts.extend(batch)
        _schedule_new_landings(authority, seen_landings)
        if not _due_immediate_projections(authority):
            break
    return receipts


def _drain_projections_coalesced(services, authority) -> list[dict]:
    """Arm 2: coalesce pending immediate projections across a burst while preserving causal `because` links."""
    import writer_projections
    from factory.landing import writer_outputs
    from factory.landing.commit_writer import LINE

    receipts = []
    seen_landings: set[str] = set()
    while True:
        due = _due_immediate_projections(authority)
        if not due:
            break
        for name in due:
            while True:
                with authority.effect_lock(), authority.ledger() as ledger:
                    authority.reconcile(ledger)
                    pending = ledger.db.execute(
                        """SELECT d.event, e.payload
                        FROM deliveries d JOIN events e ON e.id = d.event
                        WHERE d.consumer = ? AND d.state IN ('pending', 'retry') AND d.due <= ?
                        ORDER BY e.seq ASC""",
                        (name, time.time()),
                    ).fetchall()
                    if not pending:
                        break
                    lease = ledger.claim(name, seconds=300, event=pending[0][0])
                    if not lease:
                        break
                    before = authority.ref(LINE)
                    mapping = authority.replacements()
                    covered_rows = []
                    covered_revisions = {lease["event"]["revision"]}
                    for ev_id, payload_raw in pending[1:]:
                        doc = json.loads(payload_raw)
                        rev = doc["revision"]
                        if authority.ancestor(mapping.get(rev, rev), before):
                            covered_rows.append(ev_id)
                            covered_revisions.add(rev)

                    real_publish = writer_outputs.publish

                    def coalesced_publish(auth, svc, sub, bef, files, msg, **kw):
                        merged_because = set(kw.get("because") or ()) | covered_revisions
                        kw["because"] = merged_because
                        return real_publish(auth, svc, sub, bef, files, msg, **kw)

                    with mock.patch.object(writer_outputs, "publish", coalesced_publish):
                        result = writer_projections.render(services, authority, lease["event"])
                    with ledger.transaction():
                        ledger.settle(lease, "done", result, delay=0)
                        for cov_id in covered_rows:
                            ledger.cover(cov_id, name, {"state": "covered", "revision": before})
                    receipts.append(
                        {
                            "consumer": name,
                            "event": lease["event"]["id"],
                            "state": "done",
                            "coveredCount": len(covered_rows),
                            "becauseRevisions": sorted(covered_revisions),
                            "result": result,
                        }
                    )
        _schedule_new_landings(authority, seen_landings)
        if not _due_immediate_projections(authority):
            break
    return receipts


def _projection_ledger_summary(authority) -> dict[str, object]:
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
        counts = ledger.db.execute(
            "SELECT consumer, state, count(*) FROM deliveries GROUP BY consumer, state ORDER BY consumer, state"
        ).fetchall()
        views = ledger.db.execute(
            "SELECT aggregate, payload FROM views ORDER BY aggregate"
        ).fetchall()
        review_facts = ledger.db.execute(
            "SELECT count(*) FROM events WHERE kind='ReviewEvidenceAvailable'"
        ).fetchone()[0]
    return {
        "deliveries": [
            {"consumer": row[0], "state": row[1], "count": row[2]}
            for row in counts
        ],
        "publishedViews": {row[0]: json.loads(row[1]).get("files", {}) for row in views},
        "reviewEvidenceFacts": review_facts,
    }


@contextlib.contextmanager
def _optional_combined_gate(
    authority,
    inst: Instrumentation,
    combined_check: Callable[[Path, str], str | None] | None,
):
    from factory.landing import writer_checks
    from factory.landing.commit_writer import WriterError

    if combined_check is None:
        yield
        return

    current_eval = writer_checks.Evidence.evaluate

    def gated_eval(ev_self, request, satisfied):
        out = current_eval(ev_self, request, satisfied)
        if not satisfied:
            inst.combined_gate_checks += 1
            problem = combined_check(authority.root, request["candidate"])
            if problem:
                raise WriterError(f"combined tree check failed: {problem}", reason="checks")
        return out

    with mock.patch.object(writer_checks.Evidence, "evaluate", gated_eval):
        yield


def run_sequential_arm(
    box_paths: dict[str, Path],
    members: list[ProducerMember],
    *,
    coalesce_projections: bool,
    cache_mode: str,
    run_projections: bool = True,
    combined_check: Callable[[Path, str], str | None] | None = None,
    stale_inject: Callable[[Path], None] | None = None,
) -> ArmOutcome:
    """Execute Arm 1 (per-landing projection drain) or Arm 2 (burst-coalesced projection drain)."""
    from factory.landing.commit_writer import Authority, JOURNAL, LINE, WriterError
    from factory.landing import writer_workspace
    from factory.older.sync_commands import writer as writer_cmd

    arm_name = "arm2_sequential_coalesced" if coalesce_projections else "arm1_sequential_baseline"
    with bind_box_context(box_paths) as (services, _):
        authority = Authority(box_paths["root"])
        initial_journal = authority.ref(JOURNAL)
        inst = Instrumentation(box_paths)
        dispositions: dict[str, dict[str, object]] = {}
        member_latencies_ms: dict[str, float] = {}
        isolated_names: set[str] = set()
        scheduled_ids: set[str] = set()
        notes: list[str] = []
        stale_fired = False
        last_admission_line = authority.ref(LINE)

        real_submit = writer_cmd.submit

        def hooked_submit(svc, auth, submission, expected, candidate, **kw):
            nonlocal stale_fired
            if stale_inject is not None and not stale_fired:
                stale_fired = True
                stale_inject(box_paths["root"])
            res = real_submit(svc, auth, submission, expected, candidate, **kw)
            if res.get("state") == "stale":
                inst.retries += 1
            return res

        with (
            inst.active(),
            _optional_combined_gate(authority, inst, combined_check),
            mock.patch.object(writer_cmd, "submit", hooked_submit),
        ):
            for member in members:
                if any(dep in isolated_names for dep in member.depends_on):
                    isolated_names.add(member.name)
                    dispositions[member.name] = {
                        "state": "isolated-dependant",
                        "rev": member.rev,
                        "blockedBy": [d for d in member.depends_on if d in isolated_names],
                    }
                    continue
                prior_receipt = authority.receipt("land-candidate/" + member.rev)
                journal_before = authority.ref(JOURNAL)
                try:
                    res = writer_workspace.land_candidate(
                        services,
                        authority,
                        member.rev,
                        message=[f"Merge {member.name}"],
                    )
                    journal_after = authority.ref(JOURNAL)
                    reused_prior = prior_receipt is not None and journal_after == journal_before
                    state = "reused-prior-receipt" if reused_prior else res["state"]
                    dispositions[member.name] = {
                        "state": state,
                        "rev": member.rev,
                        "submission": res.get("submission"),
                        "after": res.get("after"),
                        "descriptor": res.get("descriptor"),
                        "reusedPriorReceipt": reused_prior,
                        **({"reason": res.get("reason")} if res.get("reason") else {}),
                    }
                    if state in ("accepted", "satisfied", "reused-prior-receipt"):
                        if not reused_prior:
                            member_latencies_ms[member.name] = max(0.0, inst.elapsed_ms() - member.arrival_offset_ms)
                            last_admission_line = authority.ref(LINE)
                        if not coalesce_projections:
                            with contextlib.suppress(WriterError):
                                writer_workspace.refresh(authority)
                        _schedule_new_landings(authority, scheduled_ids)
                        if run_projections and not coalesce_projections:
                            _drain_projections_arm1(services, authority)
                    else:
                        isolated_names.add(member.name)
                except WriterError as exc:
                    isolated_names.add(member.name)
                    dispositions[member.name] = {
                        "state": "refused",
                        "rev": member.rev,
                        "reason": exc.reason or "conflict",
                        "detail": str(exc),
                    }

            post_landing_line = authority.ref(LINE) if coalesce_projections or not run_projections else last_admission_line
            if run_projections:
                if coalesce_projections:
                    _drain_projections_coalesced(services, authority)
                else:
                    _drain_projections_arm1(services, authority)
            with contextlib.suppress(WriterError):
                writer_workspace.refresh(authority)
            final_line = authority.ref(LINE)

        metrics = inst.finalize(
            authority=authority,
            initial_journal=initial_journal,
            member_latencies_ms=member_latencies_ms,
        )
        proj_summary = _projection_ledger_summary(authority)
        merge_parents = git_run(box_paths["root"], "show", "-s", "--format=%P", post_landing_line).split()
        return ArmOutcome(
            arm=arm_name,
            cache_mode=cache_mode,
            final_line=final_line,
            final_tree=git_run(box_paths["root"], "rev-parse", f"{final_line}^{{tree}}"),
            post_landing_line=post_landing_line,
            post_landing_tree=git_run(box_paths["root"], "rev-parse", f"{post_landing_line}^{{tree}}"),
            admitted_merge_parents=merge_parents,
            member_dispositions=dispositions,
            metrics=metrics,
            projection_summary=proj_summary,
            notes=notes,
        )


# ---------------------------------------------------------------------------
# Arm 3: Disposable Multi-Parent Prototype (isolated strictly to study scratch)
# ---------------------------------------------------------------------------


def batch_member_lookup(authority, submission: str) -> dict[str, object] | None:
    """Prototype lookup reading per-member disposition from one atomic multi-parent descriptor."""
    from factory.landing.commit_writer import PREFIX, identifier, key

    oid = authority.ref(PREFIX + "accepted/" + key(identifier(submission)))
    if not oid:
        return None
    doc, _ = authority.read(oid)
    if doc["submission"] == submission:
        return {**doc, "descriptor": oid}
    members = (doc.get("evidence") or {}).get("batchMembers") or {}
    if submission in members:
        return {
            "schema": doc["schema"],
            "batchSubmission": doc["submission"],
            "submission": submission,
            "descriptor": oid,
            "before": doc["before"],
            "after": doc["after"],
            "candidate": doc["candidate"],
            "member": members[submission],
        }
    return None


def _fold_structured_inputs_multiparent(authority, services, old: str, heads: list[str]) -> dict[str, str]:
    """Fold trace manifests, findings.md, queue.jsonl, and durable-brief deliveries across [old, h_1, ..., h_k]."""
    from factory.briefs import durable_brief
    from factory.landing import merge_resolution as resolver
    from factory.landing.commit_writer import WriterError
    from factory.landing.writer_checks import Evidence
    from factory.landing.writer_commit import merge_inputs
    from factory.landing.writer_workspace import RevisionPath

    parents = [old, *heads]
    checker = Evidence(authority, services)
    joined = merge_inputs(authority, checker, parents, set(), line=old)
    updates = {
        f"llm-dlc/traces/{sid}/manifest.json": json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
        for sid, doc in joined.items()
    }

    bases = authority.call("merge-base", "--all", "--octopus", *parents).decode().split()
    if len(bases) != 1:
        raise WriterError("a private merge needs one common base", reason="conflict")
    common_base = bases[0]

    def changed_briefs(rev: str) -> set[str]:
        raw = authority.call(
            "diff", "--name-only", "--no-renames", "-z", common_base, rev, "--", "briefs/accepted/*.md", "llm-dlc/loops/*.md"
        )
        return set(filter(None, raw.decode().split("\0")))

    brief_counts: dict[str, int] = {}
    for p in parents:
        for b_path in changed_briefs(p):
            brief_counts[b_path] = brief_counts.get(b_path, 0) + 1
    shared_briefs = sorted(p for p, cnt in brief_counts.items() if cnt >= 2)

    for path in (resolver.FINDINGS, resolver.queue_state.JOURNAL, *shared_briefs):
        def read_at(rev: str) -> bytes | None:
            member = RevisionPath(authority, rev) / path
            return member.read_bytes() if member.is_file() else None

        base_bytes = read_at(common_base)
        old_bytes = read_at(old)
        acc_bytes = old_bytes
        changed_sides = sum(1 for p in parents if read_at(p) != base_bytes)
        folded_parents = [old]
        for head in heads:
            candidate_bases: set[str] = set()
            for prev in folded_parents:
                candidate_bases.update(authority.call("merge-base", "--all", prev, head).decode().split())
            step_bases = (
                authority.call("merge-base", "--independent", *sorted(candidate_bases)).decode().split()
                if len(candidate_bases) > 1
                else list(candidate_bases)
            )
            if len(step_bases) != 1:
                raise WriterError(f"ambiguous step merge base for {path}", reason="conflict")
            step_base_bytes = read_at(step_bases[0])
            right_bytes = read_at(head)
            folded_parents.append(head)
            if right_bytes == step_base_bytes or right_bytes == acc_bytes:
                continue
            if acc_bytes == step_base_bytes:
                acc_bytes = right_bytes
                continue
            if path in shared_briefs:
                if not step_base_bytes or not durable_brief.is_durable_text(step_base_bytes.decode()):
                    continue
                if acc_bytes is None or right_bytes is None:
                    raise WriterError(f"competing deletion at {path}", reason="conflict")
                try:
                    merged_str = durable_brief.merge_deliveries(
                        step_base_bytes.decode(), acc_bytes.decode(), right_bytes.decode()
                    )
                except (durable_brief.Problem, ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise WriterError(f"cannot reconcile brief deliveries at {path}: {exc}", reason="conflict") from None
                acc_bytes = merged_str.encode()
                continue
            if acc_bytes is None or right_bytes is None:
                raise WriterError(f"competing deletion at {path}", reason="conflict")
            merged_str = resolver.MERGES[resolver.kind(path)](
                (step_base_bytes or b"").decode(), acc_bytes.decode(), right_bytes.decode()
            )
            if merged_str is None:
                raise WriterError(f"competing edits at {path}", reason="conflict")
            acc_bytes = merged_str.encode()
        if changed_sides >= 2 and acc_bytes is not None:
            updates[path] = acc_bytes.decode()
    return updates


def _build_multiparent_candidate(
    authority,
    services,
    old: str,
    heads: list[str],
    message: list[str],
) -> str:
    from factory.landing import merge_resolution as resolver
    from factory.landing.commit_writer import WriterError
    from factory.landing.writer_commit import preparation
    from factory.landing.writer_workspace import SourceConflict, _check_render, _write_inputs, jj

    if len(heads) == 1 and authority.ancestor(old, heads[0]):
        return heads[0]
    parents = [old, *heads]
    updates = _fold_structured_inputs_multiparent(authority, services, old, heads)
    with preparation(authority.root, parents, sparse=tuple(updates) or (resolver.FINDINGS,)) as folder:
        _write_inputs(folder, updates)
        conflicts = resolver.conflicted(folder)
        if conflicts:
            if manifests := [p for p in conflicts if resolver.MANIFEST.fullmatch(p)]:
                raise WriterError("unresolved trace bindings: " + ", ".join(manifests[:8]), reason="conflict")
            if decisions := set(conflicts).intersection(("llm-dlc/allowlist.json", "llm-dlc/reviewed-findings.json")):
                raise WriterError("redaction decisions require separate review: " + ", ".join(sorted(decisions)), reason="conflict")
            if source := [p for p in conflicts if resolver.kind(p) == "work"]:
                raise SourceConflict(source, updates)
            jj(folder, "sparse", "reset", snapshot=True)
            report = resolver.resolve(folder)
            if report["left"]:
                raise WriterError("unresolved generated files: " + ", ".join(report["left"][:8]), reason="conflict")
            if any("reason" in row for row in report["files"].values()):
                raise WriterError("a generated file renderer failed")
            _check_render(folder, updates)
        args = [arg for paragraph in message for arg in ("-m", paragraph)]
        jj(folder, "describe", *args, snapshot=True)
        return jj(folder, "log", "--no-graph", "-r", "@", "-T", "commit_id")


def _admit_multiparent_atomic(
    authority,
    services,
    old: str,
    candidate: str,
    active_members: list[ProducerMember],
    satisfied_members: list[ProducerMember],
    *,
    write_member_aliases: bool = True,
    attach_v1_integration_for_first_head: bool = False,
) -> dict[str, object]:
    """Perform one atomic multi-parent acceptance updating LINE, JOURNAL, checked/, and per-member accepted/ refs."""
    from factory.landing.commit_writer import CONTROL, FORMAT, JOURNAL, LINE, PREFIX, WriterError, key
    from factory.landing.writer_checks import Evidence

    member_subs = [f"land-candidate/{m.rev}" for m in active_members]
    batch_submission = (
        member_subs[0]
        if len(member_subs) == 1 and not satisfied_members
        else "land-batch/" + key([*member_subs, *(f"satisfied/{m.rev}" for m in satisfied_members)])
    )
    checker = Evidence(authority, services)
    tree, *parents = authority.call("show", "-s", "--format=%T %P", candidate).decode().strip().split()
    changed_paths = authority.changes(old, candidate)
    policy = checker.policy(candidate)

    request = {
        "schema": FORMAT,
        "kind": "SubmissionRecorded",
        "repository": authority.baseline()["repository"],
        "line": authority.baseline()["line"],
        "submission": batch_submission,
        "before": old,
        "candidate": candidate,
        "tree": tree,
        "parents": parents,
        "paths": changed_paths,
        "producer": None,
        "policy": policy,
        "phase": None,
    }
    request["attempt"] = key(request)
    evidence = checker.evaluate(request, candidate == old)

    batch_members_doc: dict[str, dict[str, object]] = {}
    for idx, m in enumerate(active_members, start=1):
        sub = f"land-candidate/{m.rev}"
        batch_members_doc[sub] = {
            "name": m.name,
            "incoming": m.rev,
            "parentIndex": idx,
            "state": "accepted",
            "paths": authority.changes(old, m.rev),
        }
    for m in satisfied_members:
        sub = f"land-candidate/{m.rev}"
        batch_members_doc[sub] = {
            "name": m.name,
            "incoming": m.rev,
            "parentIndex": None,
            "state": "satisfied",
            "paths": [],
        }
    evidence["batchMembers"] = batch_members_doc

    authorization = authority.mode()
    if authorization["mode"] != "active":
        raise WriterError("writer admission is paused", reason="paused")

    integration_meta = None
    if attach_v1_integration_for_first_head and active_members:
        first_inc = active_members[0].rev
        integration_meta = {
            "version": 1,
            "incoming": first_inc,
            "resolutions": [],
            "generated": candidate != first_inc,
            "candidate": candidate,
        }

    with authority.admission_lock():
        checked_ref = PREFIX + "checked/" + candidate
        accepted_batch_ref = PREFIX + "accepted/" + key(batch_submission)
        alias_refs = (
            sorted({PREFIX + "accepted/" + key(sub) for sub in batch_members_doc} - {accepted_batch_ref})
            if write_member_aliases
            else []
        )
        records = authority.record.step(request["attempt"], also=(LINE, CONTROL, checked_ref, accepted_batch_ref, *alias_refs))
        current = records.oid(LINE)
        if current != old:
            return {"state": "stale", "expected": old, "observed": current, "attempt": request["attempt"]}
        if records.oid(CONTROL) != authorization["ref"]:
            raise WriterError("writer generation changed during preparation", reason="generation")
        previous = records.journal
        satisfied_all = candidate == old
        doc = {
            "schema": FORMAT,
            "repository": request["repository"],
            "line": request["line"],
            "kind": "SubmissionSatisfied" if satisfied_all else "CommitLanded",
            "state": "satisfied" if satisfied_all else "accepted",
            "submission": batch_submission,
            "attempt": request["attempt"],
            "previous": previous,
            "before": old,
            "after": old if satisfied_all else candidate,
            "candidate": candidate,
            "tree": tree,
            "parents": parents,
            "paths": changed_paths,
            "producer": None,
            "phase": None,
            "policy": policy,
            "evidence": evidence,
        }
        oid = records.descriptor(doc, [previous])
        line_op = f"verify {LINE} {old}" if satisfied_all else f"update {LINE} {candidate} {old}"
        pin_op = [] if satisfied_all or records.oid(checked_ref) else [f"create {checked_ref} {oid}"]
        alias_ops = [f"create {ref_name} {oid}" for ref_name in alias_refs if not records.oid(ref_name)]
        records.journal = oid
        asked = records.add(
            "LandingRequested",
            batch_submission,
            request["attempt"],
            before=old,
            candidate=candidate,
            process={"pid": os.getpid(), "started": 1, "boot": "study", "host": "0" * 64, "space": 1},
            integration=integration_meta,
        )
        records.add(doc["kind"], batch_submission, request["attempt"], inputs=[asked["id"]], landing=oid, line=doc["after"])
        tx_lines = [
            line_op,
            *([] if records.oid(accepted_batch_ref) else [f"create {accepted_batch_ref} {oid}"]),
            *alias_ops,
            f"update {JOURNAL} {oid} {previous}",
            *pin_op,
            *records.lines(),
        ]
        authority.transaction(tx_lines)
    return {**doc, "descriptor": oid}


def run_multiparent_arm(
    box_paths: dict[str, Path],
    members: list[ProducerMember],
    *,
    cache_mode: str,
    run_projections: bool = True,
    combined_check: Callable[[Path, str], str | None] | None = None,
    stale_inject: Callable[[Path], None] | None = None,
    write_member_aliases: bool = True,
    attach_v1_integration: bool = False,
) -> ArmOutcome:
    """Execute Arm 3 disposable multi-parent prototype with conflict/dependant isolation and atomic acceptance."""
    from factory.landing.commit_writer import Authority, JOURNAL, LINE, WriterError
    from factory.landing import writer_workspace

    with bind_box_context(box_paths) as (services, _):
        authority = Authority(box_paths["root"])
        initial_journal = authority.ref(JOURNAL)
        inst = Instrumentation(box_paths)
        dispositions: dict[str, dict[str, object]] = {}
        member_latencies_ms: dict[str, float] = {}
        scheduled_ids: set[str] = set()
        notes: list[str] = []
        stale_fired = False

        with inst.active(), _optional_combined_gate(authority, inst, combined_check):
            for _ in range(3):
                old = authority.ref(LINE)
                satisfied_members: list[ProducerMember] = []
                distinct_active: list[ProducerMember] = []
                duplicate_of: dict[str, str] = {}
                seen_revs: dict[str, str] = {}

                for m in members:
                    if m.name in dispositions and dispositions[m.name]["state"] in ("refused", "isolated-dependant"):
                        continue
                    prior = batch_member_lookup(authority, f"land-candidate/{m.rev}")
                    if prior is not None:
                        dispositions[m.name] = {
                            "state": "reused-prior-receipt",
                            "rev": m.rev,
                            "after": prior["after"],
                            "descriptor": prior["descriptor"],
                            "reusedPriorReceipt": True,
                        }
                        continue
                    if authority.ancestor(m.rev, old):
                        satisfied_members.append(m)
                    elif m.rev in seen_revs:
                        duplicate_of[m.name] = seen_revs[m.rev]
                    else:
                        seen_revs[m.rev] = m.name
                        distinct_active.append(m)

                def _is_dependant(cand: ProducerMember, bad: ProducerMember) -> bool:
                    return bad.name in cand.depends_on or authority.ancestor(bad.rev, cand.rev)

                candidate_sha: str | None = None
                while distinct_active:
                    try:
                        candidate_sha = _build_multiparent_candidate(
                            authority,
                            services,
                            old,
                            [m.rev for m in distinct_active],
                            [f"Multi-parent merge ({len(distinct_active)} heads)"],
                        )
                        if stale_inject is not None and not stale_fired:
                            stale_fired = True
                            stale_inject(box_paths["root"])
                        admitted = _admit_multiparent_atomic(
                            authority,
                            services,
                            old,
                            candidate_sha,
                            distinct_active,
                            satisfied_members,
                            write_member_aliases=write_member_aliases,
                            attach_v1_integration_for_first_head=attach_v1_integration,
                        )
                        if admitted["state"] == "stale":
                            inst.retries += 1
                            writer_workspace.abandon_candidate(authority.root, candidate_sha)
                            candidate_sha = None
                            break
                        now_ms = inst.elapsed_ms()
                        for m in distinct_active:
                            member_latencies_ms[m.name] = max(0.0, now_ms - m.arrival_offset_ms)
                            dispositions[m.name] = {
                                "state": "accepted",
                                "rev": m.rev,
                                "after": admitted["after"],
                                "descriptor": admitted["descriptor"],
                                "lookup": bool(batch_member_lookup(authority, f"land-candidate/{m.rev}")),
                            }
                        for m in satisfied_members:
                            member_latencies_ms[m.name] = max(0.0, now_ms - m.arrival_offset_ms)
                            dispositions[m.name] = {
                                "state": "satisfied",
                                "rev": m.rev,
                                "after": admitted["after"],
                                "descriptor": admitted["descriptor"],
                                "lookup": bool(batch_member_lookup(authority, f"land-candidate/{m.rev}")),
                            }
                        for dup_name, primary_name in duplicate_of.items():
                            if primary_name in dispositions and dispositions[primary_name]["state"] == "accepted":
                                dup_member = next(x for x in members if x.name == dup_name)
                                dispositions[dup_name] = {
                                    "state": "deduplicated-in-batch",
                                    "rev": dup_member.rev,
                                    "deduplicatedTo": primary_name,
                                    "after": admitted["after"],
                                    "descriptor": admitted["descriptor"],
                                    "lookup": bool(batch_member_lookup(authority, f"land-candidate/{dup_member.rev}")),
                                }
                        break
                    except WriterError as batch_exc:
                        if candidate_sha and candidate_sha not in [m.rev for m in distinct_active]:
                            writer_workspace.abandon_candidate(authority.root, candidate_sha, failed=True)
                            candidate_sha = None
                        inst.rebuilds += 1
                        notes.append(f"batch({len(distinct_active)}) failed ({batch_exc}); isolating offending head(s)")

                        bad_members: list[tuple[ProducerMember, str]] = []
                        for m in list(distinct_active):
                            if any(_is_dependant(m, b) for b, _ in bad_members):
                                continue
                            probe_sha = None
                            try:
                                probe_sha = _build_multiparent_candidate(
                                    authority, services, old, [m.rev], [f"Probe {m.name}"]
                                )
                                from factory.landing.writer_checks import Evidence

                                chk = Evidence(authority, services)
                                tree, *pars = authority.call("show", "-s", "--format=%T %P", probe_sha).decode().strip().split()
                                chk.evaluate(
                                    {
                                        "before": old,
                                        "candidate": probe_sha,
                                        "tree": tree,
                                        "parents": pars,
                                        "paths": authority.changes(old, probe_sha),
                                        "policy": chk.policy(probe_sha),
                                    },
                                    False,
                                )
                            except WriterError as single_exc:
                                bad_members.append((m, str(single_exc)))
                            finally:
                                if probe_sha and probe_sha != m.rev:
                                    writer_workspace.abandon_candidate(authority.root, probe_sha, failed=True)

                        if not bad_members:
                            kept_prefix: list[ProducerMember] = []
                            for m in distinct_active:
                                trial_group = [*kept_prefix, m]
                                probe_sha = None
                                try:
                                    probe_sha = _build_multiparent_candidate(
                                        authority,
                                        services,
                                        old,
                                        [x.rev for x in trial_group],
                                        [f"Prefix probe ({len(trial_group)})"],
                                    )
                                    from factory.landing.writer_checks import Evidence

                                    chk = Evidence(authority, services)
                                    tree, *pars = authority.call("show", "-s", "--format=%T %P", probe_sha).decode().strip().split()
                                    chk.evaluate(
                                        {
                                            "before": old,
                                            "candidate": probe_sha,
                                            "tree": tree,
                                            "parents": pars,
                                            "paths": authority.changes(old, probe_sha),
                                            "policy": chk.policy(probe_sha),
                                        },
                                        False,
                                    )
                                    kept_prefix.append(m)
                                except WriterError as inter_exc:
                                    bad_members.append((m, str(inter_exc)))
                                finally:
                                    if probe_sha and probe_sha not in [x.rev for x in trial_group]:
                                        writer_workspace.abandon_candidate(authority.root, probe_sha, failed=True)

                        if not bad_members:
                            for m in distinct_active:
                                dispositions[m.name] = {"state": "refused", "rev": m.rev, "detail": str(batch_exc)}
                            distinct_active = []
                            break

                        bad_set = {b.name for b, _ in bad_members}
                        for b, why in bad_members:
                            dispositions[b.name] = {
                                "state": "refused",
                                "rev": b.rev,
                                "reason": "conflict",
                                "detail": why,
                            }
                        next_active: list[ProducerMember] = []
                        for m in distinct_active:
                            if m.name in bad_set:
                                continue
                            blocking = [b.name for b, _ in bad_members if _is_dependant(m, b)]
                            if blocking:
                                dispositions[m.name] = {
                                    "state": "isolated-dependant",
                                    "rev": m.rev,
                                    "blockedBy": blocking,
                                }
                            else:
                                next_active.append(m)
                        distinct_active = next_active

                else:
                    if satisfied_members:
                        admitted = _admit_multiparent_atomic(
                            authority,
                            services,
                            old,
                            old,
                            [],
                            satisfied_members,
                            write_member_aliases=write_member_aliases,
                        )
                        now_ms = inst.elapsed_ms()
                        for m in satisfied_members:
                            member_latencies_ms[m.name] = max(0.0, now_ms - m.arrival_offset_ms)
                            dispositions[m.name] = {
                                "state": "satisfied",
                                "rev": m.rev,
                                "after": admitted["after"],
                                "descriptor": admitted["descriptor"],
                            }
                    for dup_name, primary_name in duplicate_of.items():
                        if dup_name not in dispositions:
                            dispositions[dup_name] = {
                                "state": "isolated-dependant",
                                "rev": next(x.rev for x in members if x.name == dup_name),
                                "blockedBy": [primary_name],
                            }
                    break

                if candidate_sha is not None or not distinct_active:
                    break

            with contextlib.suppress(WriterError):
                writer_workspace.refresh(authority)
            post_landing_line = authority.ref(LINE)
            _schedule_new_landings(authority, scheduled_ids)
            if run_projections:
                _drain_projections_coalesced(services, authority)
            with contextlib.suppress(WriterError):
                writer_workspace.refresh(authority)
            final_line = authority.ref(LINE)

        metrics = inst.finalize(
            authority=authority,
            initial_journal=initial_journal,
            member_latencies_ms=member_latencies_ms,
        )
        proj_summary = _projection_ledger_summary(authority)
        merge_parents = git_run(box_paths["root"], "show", "-s", "--format=%P", post_landing_line).split()
        return ArmOutcome(
            arm="arm3_multiparent_prototype",
            cache_mode=cache_mode,
            final_line=final_line,
            final_tree=git_run(box_paths["root"], "rev-parse", f"{final_line}^{{tree}}"),
            post_landing_line=post_landing_line,
            post_landing_tree=git_run(box_paths["root"], "rev-parse", f"{post_landing_line}^{{tree}}"),
            admitted_merge_parents=merge_parents,
            member_dispositions=dispositions,
            metrics=metrics,
            projection_summary=proj_summary,
            notes=notes,
        )


def compare_three_arms(
    arena: StudyArena,
    scenario_id: str,
    description: str,
    prepare_fn: Callable[[dict[str, Path]], tuple[list[ProducerMember], dict[str, object]]],
    *,
    cache_modes: tuple[str, ...] = ("cold",),
    run_projections: bool = True,
    combined_check: Callable[[Path, str], str | None] | None = None,
    stale_inject_factory: Callable[[], Callable[[Path], None]] | None = None,
) -> dict[str, object]:
    """Prepare one deterministic input repository, fork identically for all 3 arms, and compare outcomes."""
    from factory.landing.commit_writer import Authority, LINE

    seed_box = arena.instantiate(f"{scenario_id}-seed")
    with bind_box_context(seed_box):
        members, meta = prepare_fn(seed_box)
        initial_line = str(meta.pop("_initialLine", "") or "")
        auth = Authority(seed_box["root"])
        if not auth.ref(LINE):
            auth.initialize(initial_line or arena.base_sha, f"repo-{scenario_id}")
        jj_run(seed_box["root"], "--ignore-working-copy", "git", "import")

    runs_by_cache: dict[str, dict[str, object]] = {}
    for cache_mode in cache_modes:
        if cache_mode == "warm":
            warm_seed = arena.fork_prepared_box(seed_box, f"{scenario_id}-warmseed", warm_caches=False)
            warm_box_caches(warm_seed, [m.rev for m in members])
            source_box = warm_seed
        else:
            source_box = seed_box

        b1 = arena.fork_prepared_box(source_box, f"{scenario_id}-{cache_mode}-arm1", warm_caches=(cache_mode == "warm"))
        b2 = arena.fork_prepared_box(source_box, f"{scenario_id}-{cache_mode}-arm2", warm_caches=(cache_mode == "warm"))
        b3 = arena.fork_prepared_box(source_box, f"{scenario_id}-{cache_mode}-arm3", warm_caches=(cache_mode == "warm"))

        out1 = run_sequential_arm(
            b1,
            members,
            coalesce_projections=False,
            cache_mode=cache_mode,
            run_projections=run_projections,
            combined_check=combined_check,
            stale_inject=stale_inject_factory() if stale_inject_factory else None,
        )
        out2 = run_sequential_arm(
            b2,
            members,
            coalesce_projections=True,
            cache_mode=cache_mode,
            run_projections=run_projections,
            combined_check=combined_check,
            stale_inject=stale_inject_factory() if stale_inject_factory else None,
        )
        out3 = run_multiparent_arm(
            b3,
            members,
            cache_mode=cache_mode,
            run_projections=run_projections,
            combined_check=combined_check,
            stale_inject=stale_inject_factory() if stale_inject_factory else None,
        )

        mismatches = []
        for arm_tag, outcome in (("arm1", out1), ("arm2", out2), ("arm3", out3)):
            for m in members:
                actual_st = str(outcome.member_dispositions.get(m.name, {}).get("state", "missing"))
                if not m.matches_disposition(actual_st):
                    mismatches.append({"arm": arm_tag, "member": m.name, "expected": m.expected_disposition, "actual": actual_st})

        runs_by_cache[cache_mode] = {
            "arm1": {
                "post_landing_tree": out1.post_landing_tree,
                "final_tree": out1.final_tree,
                "admitted_merge_parents": out1.admitted_merge_parents,
                "dispositions": out1.member_dispositions,
                "metrics": out1.metrics,
                "projections": out1.projection_summary,
            },
            "arm2": {
                "post_landing_tree": out2.post_landing_tree,
                "final_tree": out2.final_tree,
                "admitted_merge_parents": out2.admitted_merge_parents,
                "dispositions": out2.member_dispositions,
                "metrics": out2.metrics,
                "projections": out2.projection_summary,
            },
            "arm3": {
                "post_landing_tree": out3.post_landing_tree,
                "final_tree": out3.final_tree,
                "admitted_merge_parents": out3.admitted_merge_parents,
                "dispositions": out3.member_dispositions,
                "metrics": out3.metrics,
                "projections": out3.projection_summary,
                "notes": out3.notes,
            },
            "parity": {
                "arm1_interleaved_projections_before_last_admission": bool(run_projections and len(members) >= 2),
                "arm1_vs_arm2_post_landing_tree_equal": out1.post_landing_tree == out2.post_landing_tree,
                "arm1_vs_arm2_final_tree_equal": out1.final_tree == out2.final_tree,
                "arm1_vs_arm3_post_landing_tree_equal": out1.post_landing_tree == out3.post_landing_tree,
                "arm1_vs_arm3_final_tree_equal": out1.final_tree == out3.final_tree,
                "arm2_vs_arm3_post_landing_tree_equal": out2.post_landing_tree == out3.post_landing_tree,
                "arm2_vs_arm3_final_tree_equal": out2.final_tree == out3.final_tree,
                "publishedViewsEqual": (
                    out1.projection_summary["publishedViews"]
                    == out2.projection_summary["publishedViews"]
                    == out3.projection_summary["publishedViews"]
                ),
                "expectedDispositionsMatched": len(mismatches) == 0,
                "dispositionMismatches": mismatches,
            },
        }

    return {
        "scenario": scenario_id,
        "description": description,
        "input": {
            "memberCount": len(members),
            "members": [
                {
                    "name": m.name,
                    "rev": m.rev,
                    "branchBase": m.branch_base,
                    "dependsOn": m.depends_on,
                    "expectedDisposition": (
                        list(m.expected_disposition)
                        if isinstance(m.expected_disposition, tuple)
                        else m.expected_disposition
                    ),
                }
                for m in members
            ],
            **meta,
        },
        "results": runs_by_cache,
    }


# ---------------------------------------------------------------------------
# Required Scenarios (S01 - S14)
# ---------------------------------------------------------------------------


def build_scenarios(
    arena: StudyArena,
    *,
    only_scenarios: set[str] | None = None,
) -> list[dict[str, object]]:
    from factory.briefs import durable_brief
    from factory.landing.commit_writer import Authority, LINE

    scenarios: list[dict[str, object]] = []

    def wanted(sid: str) -> bool:
        return only_scenarios is None or sid in only_scenarios

    # S01: Singleton admission (no grouping possible; baseline overhead check, cold + warm).
    def prep_s01(box: dict[str, Path]):
        root = box["root"]
        tip = arena.base_sha
        line1 = make_commit_on(root, tip, "Line advance before singleton", writes={"src/line_note.txt": "line-1\n"})
        h1 = make_commit_on(
            root,
            tip,
            "Singleton producer change",
            writes={"verification/singleton_helper.py": "#!/usr/bin/env python3\nprint('singleton')\n"},
        )
        return [ProducerMember("singleton-1", h1, tip)], {"category": "singleton", "_initialLine": line1}

    if wanted("S01_singleton"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S01_singleton",
                "Singleton diverged producer head touching one verification script (no batching benefit).",
                prep_s01,
                cache_modes=("cold", "warm"),
            )
        )

    # S02: Small 2-head case where grouping brings NO projection benefit (disjoint finding-numbers/candidate-page vs test-costs).
    def prep_s02(box: dict[str, Path]):
        root = box["root"]
        tip = arena.base_sha
        findings_base = (root / "verification/findings.md").read_text()
        h1 = make_commit_on(
            root,
            tip,
            "Add provisional finding only",
            writes={
                "verification/findings.md": findings_base
                + "\n## VF-NEW-s02-alpha: Disjoint finding\n\nBody of s02 alpha.\n"
            },
        )
        h2 = make_commit_on(
            root,
            tip,
            "Add unit test file only",
            writes={
                "lib/tests/disjoint_check.rs": "#[test]\nfn check_two() { assert_eq!(1 + 1, 2); }\n",
            },
        )
        return [
            ProducerMember("disjoint-findings", h1, tip),
            ProducerMember("disjoint-testcosts", h2, tip),
        ], {"category": "small-no-benefit", "sharedProjections": 0}

    if wanted("S02_small_no_grouping_benefit"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S02_small_no_grouping_benefit",
                "Two heads triggering completely disjoint projections (finding-numbers/candidate-page vs test-costs): zero redundant renders.",
                prep_s02,
                cache_modes=("cold",),
            )
        )

    # S03: Realistic 3-head burst touching overlapping script-inventory projection triggers (cold + warm).
    def prep_s03(box: dict[str, Path]):
        root = box["root"]
        tip = arena.base_sha
        line1 = make_commit_on(root, tip, "Line advance before burst3", writes={"src/line_b3.txt": "b3\n"})
        members = []
        for idx in range(1, 4):
            rev = make_commit_on(
                root,
                tip,
                f"Burst-3 producer {idx}",
                writes={
                    f"verification/burst3_script_{idx}.py": f"#!/usr/bin/env python3\nVALUE = {idx}\n",
                },
            )
            members.append(ProducerMember(f"burst3-{idx}", rev, tip))
        return members, {"category": "burst-3", "sharedProjections": ["script-inventory"], "_initialLine": line1}

    if wanted("S03_burst_3_overlapping"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S03_burst_3_overlapping",
                "Realistic 3-head burst where every member triggers script-inventory (`[1, 1, 1]` vs `[3]` vs `[1]` causal links).",
                prep_s03,
                cache_modes=("cold", "warm"),
            )
        )

    # S04: 4-head traced burst with verified CaptureStore cuts + overlapping script-inventory + metrics scheduling.
    def prep_s04(box: dict[str, Path]):
        root = box["root"]
        tip = arena.base_sha
        line1 = make_commit_on(root, tip, "Line advance before burst4", writes={"src/line_b4.txt": "b4\n"})
        members = []
        for idx in range(1, 5):
            sid = f"22222222-3333-4444-8555-{idx:012d}"
            cut_sha, manifest = seal_trace_cut(
                box,
                sid,
                [f"Trace turn 1 ({idx})", f"Trace turn 2 ({idx})"],
                ended=f"2026-12-27T01:00:{idx:02d}Z",
                change_id=f"chgburst400{idx}",
                summary=f"Burst-4 traced commit {idx}",
            )
            rev = make_commit_on(
                root,
                tip,
                f"Burst-4 traced commit {idx}\n\nLLM-Trace: {sid} sha256:{cut_sha}",
                writes={
                    f"verification/burst4_tool_{idx}.py": f"#!/usr/bin/env python3\nSTEP = {idx}\n",
                    f"llm-dlc/traces/{sid}/manifest.json": json.dumps(manifest, indent=2) + "\n",
                },
            )
            members.append(ProducerMember(f"burst4-{idx}", rev, tip))
        return members, {"category": "burst-4-traced", "traceCuts": 4, "_initialLine": line1}

    if wanted("S04_burst_4_traced"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S04_burst_4_traced",
                "4-head burst with verified CaptureStore cuts and overlapping script-inventory + deferred metrics triggers.",
                prep_s04,
                cache_modes=("cold",),
            )
        )

    # S05: Dependent heads (B descends from A) + duplicate head (A submitted twice).
    def prep_s05(box: dict[str, Path]):
        root = box["root"]
        tip = arena.base_sha
        line_after = make_commit_on(root, tip, "Line advance s05", writes={"src/line_s05.txt": "moved\n"})
        head_a = make_commit_on(root, tip, "Head A base feature", writes={"src/chain.py": "STEP = 1\n"})
        head_b = make_commit_on(
            root,
            head_a,
            "Head B extends Head A",
            writes={"src/chain.py": "STEP = 2\n", "src/chain_ext.py": "EXT = True\n"},
        )
        return [
            ProducerMember("head-A", head_a, tip, expected_disposition="accepted"),
            ProducerMember("head-B-child-of-A", head_b, head_a, depends_on=["head-A"], expected_disposition="accepted"),
            ProducerMember(
                "head-A-duplicate",
                head_a,
                tip,
                expected_disposition=("reused-prior-receipt", "deduplicated-in-batch"),
            ),
        ], {
            "category": "dependent-and-duplicate",
            "expectedArm3Parents": [line_after, head_a, head_b],
            "_initialLine": line_after,
        }

    if wanted("S05_dependent_and_duplicate_heads"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S05_dependent_and_duplicate_heads",
                "Batch [A, B (child of A), A (duplicate)] verifying exact ordered parents [old, A, B], deduplication, and prior-receipt distinction.",
                prep_s05,
                run_projections=False,
            )
        )

    # S06: Already-included member (`satisfied` via SubmissionSatisfied, NOT prior receipt cache!) alongside a new head.
    def prep_s06(box: dict[str, Path]):
        root = box["root"]
        Authority(root).initialize(arena.base_sha, "repo-S06")
        tip0 = Authority(root).ref(LINE)
        anc = make_commit_on(root, tip0, "Ancestor commit without direct receipt", writes={"src/already.txt": "present\n"})
        child_of_anc = make_commit_on(root, anc, "Child landing ancestor onto line", writes={"src/already_child.txt": "child\n"})
        with bind_box_context(box) as (svc, _):
            from factory.landing import writer_workspace
            writer_workspace.land_candidate(svc, Authority(root), child_of_anc, message=["Land child"])
        line_now = Authority(root).ref(LINE)
        fresh = make_commit_on(root, tip0, "Fresh sibling commit", writes={"src/fresh.txt": "new\n"})
        return [
            ProducerMember("already-on-line", anc, tip0, expected_disposition="satisfied"),
            ProducerMember("fresh-head", fresh, tip0, expected_disposition="accepted"),
        ], {
            "category": "already-included",
            "expectedArm3Parents": [line_now, fresh],
        }

    if wanted("S06_already_included_member"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S06_already_included_member",
                "Batch containing an ancestor on LINE without a direct receipt (exercising true SubmissionSatisfied) plus a fresh head.",
                prep_s06,
                run_projections=False,
            )
        )

    # S07: Staggered branch points along the canonical line.
    def prep_s07(box: dict[str, Path]):
        root = box["root"]
        c0 = arena.base_sha
        c1 = make_commit_on(root, c0, "Line step 1", writes={"src/stagger_line1.txt": "L1\n"})
        c2 = make_commit_on(root, c1, "Line step 2", writes={"src/stagger_line2.txt": "L2\n"})
        c3 = make_commit_on(root, c2, "Line step 3", writes={"src/stagger_line3.txt": "L3\n"})
        h1 = make_commit_on(root, c0, "Branched at c0", writes={"src/from_c0.txt": "from-c0\n"})
        h2 = make_commit_on(root, c1, "Branched at c1", writes={"src/from_c1.txt": "from-c1\n"})
        h3 = make_commit_on(root, c2, "Branched at c2", writes={"src/from_c2.txt": "from-c2\n"})
        return [
            ProducerMember("from-c0", h1, c0),
            ProducerMember("from-c1", h2, c1),
            ProducerMember("from-c2", h3, c2),
        ], {"category": "staggered-branch-points", "_initialLine": c3}

    if wanted("S07_staggered_branch_points"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S07_staggered_branch_points",
                "Three producer heads branched from staggered canonical commits c0, c1, and c2.",
                prep_s07,
                run_projections=False,
            )
        )

    # S08: Ambiguous criss-cross merge bases (`git merge-base --all --octopus` returns 2 bases).
    def prep_s08(box: dict[str, Path]):
        root = box["root"]
        c0 = arena.base_sha
        b1 = make_commit_on(root, c0, "Criss-cross base 1", writes={"src/cc_b1.txt": "b1\n"})
        b2 = make_commit_on(root, c0, "Criss-cross base 2", writes={"src/cc_b2.txt": "b2\n"})
        line_cc = make_commit_on(
            root,
            b1,
            "Line criss-cross merge",
            writes={"src/cc_line.txt": "line\n"},
            extra_parents=(b2,),
        )
        prod_cc = make_commit_on(
            root,
            b1,
            "Producer criss-cross merge",
            writes={"src/cc_prod.txt": "prod\n"},
            extra_parents=(b2,),
        )
        bases = git_run(root, "merge-base", "--all", "--octopus", line_cc, prod_cc).split()
        return [
            ProducerMember("crisscross-head", prod_cc, c0, expected_disposition="refused"),
        ], {"category": "ambiguous-merge-bases", "octopusBaseCount": len(bases), "_initialLine": line_cc}

    if wanted("S08_ambiguous_merge_bases"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S08_ambiguous_merge_bases",
                "Criss-cross history with 2 minimal common bases: verifies refusal of ambiguous merge bases.",
                prep_s08,
                run_projections=False,
            )
        )

    # S09: Renamed file + reverted change across concurrent heads.
    def prep_s09(box: dict[str, Path]):
        root = box["root"]
        c0 = arena.base_sha
        c1 = make_commit_on(root, c0, "Introduce temporary flag", writes={"src/temp_flag.py": "ENABLED = True\n"})
        h_rename = make_commit_on(
            root,
            c1,
            "Rename old_guide.md to new_guide.md and append note",
            renames=(("docs/old_guide.md", "docs/new_guide.md"),),
            writes={
                "docs/new_guide.md": "# Guide\n\nLine one of the guide.\nLine two of the guide.\nRenamed cleanly.\n"
            },
        )
        h_revert = make_commit_on(
            root,
            c1,
            "Revert temporary flag",
            deletes=("src/temp_flag.py",),
        )
        return [
            ProducerMember("rename-guide", h_rename, c1),
            ProducerMember("revert-temp-flag", h_revert, c1),
        ], {"category": "rename-and-revert", "_initialLine": c1}

    if wanted("S09_renamed_and_reverted"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S09_renamed_and_reverted",
                "Concurrent file rename (`docs/old_guide.md` -> `docs/new_guide.md`) and revert of a prior commit.",
                prep_s09,
                run_projections=False,
            )
        )

    # S10: Clean structured rule merges: shared-session trace cuts, findings.md, queue.jsonl, durable-brief deliveries
    # including the case where `old` did NOT edit queue.jsonl/durable-brief while both heads A and B edited them!
    def prep_s10(box: dict[str, Path]):
        root = box["root"]
        Authority(root).initialize(arena.base_sha, "repo-S10")
        c0 = Authority(root).ref(LINE)
        shared_sid = "33333333-4444-4555-8666-000000000010"
        findings_base = (root / "verification/findings.md").read_text()
        queue_base = (root / "llm-dlc/loops/queue.jsonl").read_text()
        brief_base = durable_brief.parse((root / "briefs/accepted/study-brief.md").read_text())

        cut_a, man_a = seal_trace_cut(
            box,
            shared_sid,
            ["Turn 1 on canonical line"],
            ended="2026-12-27T02:00:01Z",
            change_id="chgs10line01",
            summary="Line structured update",
        )
        line_upd = make_commit_on(
            root,
            c0,
            f"Line structured update\n\nLLM-Trace: {shared_sid} sha256:{cut_a}",
            writes={
                f"llm-dlc/traces/{shared_sid}/manifest.json": json.dumps(man_a, indent=2) + "\n",
                "verification/findings.md": findings_base + "\n## VF-NEW-s10-line: Line finding\n\nLine body.\n",
            },
        )
        with bind_box_context(box) as (svc, _):
            from factory.landing import writer_workspace
            writer_workspace.land_candidate(svc, Authority(root), line_upd, message=["Land line structured"])

        cut_b, man_b = seal_trace_cut(
            box,
            shared_sid,
            ["Turn 1 on canonical line", "Turn 2 in head 1"],
            ended="2026-12-27T02:00:05Z",
            change_id="chgs10prod01",
            summary="Head 1 structured update",
        )
        brief_b, _ = durable_brief.add_review_notes(brief_base, "review-run-beta", "Beta review note.", "2026-12-27T02:00:05Z")
        h1 = make_commit_on(
            root,
            c0,
            f"Head 1 structured update\n\nLLM-Trace: {shared_sid} sha256:{cut_b}",
            writes={
                f"llm-dlc/traces/{shared_sid}/manifest.json": json.dumps(man_b, indent=2) + "\n",
                "verification/findings.md": findings_base + "\n## VF-NEW-s10-p1: Head 1 finding\n\nP1 body.\n",
                "llm-dlc/loops/queue.jsonl": queue_base + '{"time":"2026-12-27T02:00:05Z","event":"queued","entry":"beta"}\n',
                "briefs/accepted/study-brief.md": brief_b["raw"],
            },
        )

        cut_c, man_c = seal_trace_cut(
            box,
            shared_sid,
            ["Turn 1 on canonical line", "Turn 2 in head 1", "Turn 3 in head 2"],
            ended="2026-12-27T02:00:09Z",
            change_id="chgs10prod02",
            summary="Head 2 structured update",
        )
        brief_c, _ = durable_brief.add_review_notes(brief_base, "review-run-gamma", "Gamma review note.", "2026-12-27T02:00:09Z")
        h2 = make_commit_on(
            root,
            c0,
            f"Head 2 structured update\n\nLLM-Trace: {shared_sid} sha256:{cut_c}",
            writes={
                f"llm-dlc/traces/{shared_sid}/manifest.json": json.dumps(man_c, indent=2) + "\n",
                "verification/findings.md": findings_base + "\n## VF-NEW-s10-p2: Head 2 finding\n\nP2 body.\n",
                "llm-dlc/loops/queue.jsonl": queue_base + '{"time":"2026-12-27T02:00:09Z","event":"queued","entry":"gamma"}\n',
                "briefs/accepted/study-brief.md": brief_c["raw"],
            },
        )
        return [
            ProducerMember("structured-p1", h1, c0, expected_disposition="accepted"),
            ProducerMember("structured-p2", h2, c0, expected_disposition="accepted"),
        ], {"category": "structured-rule-merges"}

    if wanted("S10_structured_rule_merges_clean"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S10_structured_rule_merges_clean",
                "Clean multi-way reconciliation of trace cuts, findings.md, queue.jsonl, and durable-brief deliveries (including old == base).",
                prep_s10,
                run_projections=False,
            )
        )

    # S11: Ambiguous reconciliation refused across findings.md, queue.jsonl, and durable-brief.
    def prep_s11(box: dict[str, Path]):
        root = box["root"]
        c0 = arena.base_sha
        findings_base = (root / "verification/findings.md").read_text()
        queue_base = (root / "llm-dlc/loops/queue.jsonl").read_text()
        brief_text = (root / "briefs/accepted/study-brief.md").read_text()
        brief_doc = durable_brief.parse(brief_text)
        brief_line_note, _ = durable_brief.add_review_notes(brief_doc, "run-s11", "Line note", "2026-12-27T03:01:00Z")

        line_all = make_commit_on(
            root,
            c0,
            "Line edits VF-001, appends queue, and adds brief delivery",
            writes={
                "verification/findings.md": findings_base.replace(
                    "Baseline finding entry in the disposable fixture.",
                    "Line rewrote VF-001 body.",
                ),
                "llm-dlc/loops/queue.jsonl": queue_base
                + '{"time":"2026-12-27T03:00:00Z","event":"queued","entry":"q-line"}\n',
                "briefs/accepted/study-brief.md": brief_line_note["raw"],
            },
        )
        h_bad_findings = make_commit_on(
            root,
            c0,
            "Competing VF-001 edit",
            writes={
                "verification/findings.md": findings_base.replace(
                    "Baseline finding entry in the disposable fixture.",
                    "Sibling rewrote VF-001 differently.",
                )
            },
        )
        h_bad_queue = make_commit_on(
            root,
            c0,
            "Mutate base queue line",
            writes={"llm-dlc/loops/queue.jsonl": '{"time":"2026-12-27T00:00:01Z","event":"TAMPERED","entry":"base-1"}\n'},
        )
        h_bad_brief = make_commit_on(
            root,
            c0,
            "Ambiguous brief definition edit",
            writes={
                "briefs/accepted/study-brief.md": brief_text.replace(
                    "Invented durable brief fixture",
                    "Modified body breaking definition equality",
                )
            },
        )
        h_clean_sibling = make_commit_on(
            root,
            c0,
            "Clean sibling beside ambiguous heads",
            writes={"src/clean_s11.py": "OK = True\n"},
        )
        return [
            ProducerMember("ambiguous-findings", h_bad_findings, c0, expected_disposition="refused"),
            ProducerMember("ambiguous-queue", h_bad_queue, c0, expected_disposition="refused"),
            ProducerMember("ambiguous-brief", h_bad_brief, c0, expected_disposition="refused"),
            ProducerMember("clean-sibling-s11", h_clean_sibling, c0, expected_disposition="accepted"),
        ], {"category": "ambiguous-reconciliation-refusal", "_initialLine": line_all}

    if wanted("S11_ambiguous_reconciliation_refused"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S11_ambiguous_reconciliation_refused",
                "Refuses competing VF-001 edits, non-append queue.jsonl edits, and mismatched durable-brief definitions while landing clean sibling.",
                prep_s11,
                run_projections=False,
            )
        )

    # S12: Authored (`work`) conflict + dependant isolation + generated conflict resolution.
    def prep_s12(box: dict[str, Path]):
        root = box["root"]
        c0 = arena.base_sha
        line_move = make_commit_on(
            root,
            c0,
            "Line updates shared.py and generated scripts page",
            writes={
                "src/shared.py": "VALUE = 'canonical-line-edit'\n",
                "verification/scripts.md": "# Script inventory\n\nLine render.\n",
            },
        )
        c1_clean = make_commit_on(root, c0, "Clean head 1", writes={"src/clean_1.py": "A = 1\n"})
        c2_conflict = make_commit_on(
            root,
            c0,
            "Authored conflict on src/shared.py",
            writes={"src/shared.py": "VALUE = 'conflicting-edit'\n"},
        )
        c3_dependant = make_commit_on(
            root,
            c2_conflict,
            "Dependant built on conflicted head",
            writes={"src/dependant_feature.py": "from shared import VALUE\nDEP = VALUE\n"},
        )
        c4_gen_conflict = make_commit_on(
            root,
            c0,
            "Generated conflict on verification/scripts.md",
            writes={
                "src/clean_4.py": "B = 4\n",
                "verification/scripts.md": "# Script inventory\n\nStale render.\n",
            },
        )
        return [
            ProducerMember("c1-clean", c1_clean, c0, expected_disposition="accepted"),
            ProducerMember("c2-authored-conflict", c2_conflict, c0, expected_disposition="refused"),
            ProducerMember("c3-dependant-of-c2", c3_dependant, c2_conflict, depends_on=["c2-authored-conflict"], expected_disposition="isolated-dependant"),
            ProducerMember("c4-generated-conflict", c4_gen_conflict, c0, expected_disposition="accepted"),
        ], {"category": "conflict-and-dependant-isolation", "_initialLine": line_move}

    if wanted("S12_conflict_and_dependant_isolation"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S12_conflict_and_dependant_isolation",
                "Isolates authored conflict and its dependant while automatically resolving generated conflict and landing clean siblings.",
                prep_s12,
                run_projections=False,
            )
        )

    # S13: Interaction visible ONLY after combining several changes (zero Git textual conflicts!).
    def prep_s13(box: dict[str, Path]):
        root = box["root"]
        c0 = arena.base_sha
        line_step = make_commit_on(root, c0, "Line unrelated note", writes={"src/s13_note.txt": "ok\n"})
        h1_refactor = make_commit_on(
            root,
            c0,
            "Refactor parse_entry_v1 to parse_entry_v2",
            writes={
                "src/lib_mod.py": (
                    "def parse_entry_v2(text: str) -> str:\n"
                    "    return text.strip().upper()\n\n"
                    "def existing_caller(raw: str) -> str:\n"
                    "    return parse_entry_v2(raw)\n"
                )
            },
        )
        h2_caller = make_commit_on(
            root,
            c0,
            "Add new caller of parse_entry_v1",
            writes={
                "src/new_caller.py": (
                    "from lib_mod import parse_entry_v1\n\n"
                    "def call_new(x: str) -> str:\n"
                    "    return parse_entry_v1(x)\n"
                )
            },
        )
        h3_independent = make_commit_on(
            root,
            c0,
            "Independent compatible module",
            writes={"src/independent_ok.py": "READY = True\n"},
        )
        return [
            ProducerMember("h1-api-rename", h1_refactor, c0, expected_disposition="accepted"),
            ProducerMember("h2-stale-api-caller", h2_caller, c0, expected_disposition=("blocked", "refused")),
            ProducerMember("h3-independent", h3_independent, c0, expected_disposition="accepted"),
        ], {"category": "multi-change-combined-interaction", "_initialLine": line_step}

    def combined_python_src_check(repo_root: Path, candidate_rev: str) -> str | None:
        listing = git_run(repo_root, "ls-tree", "-r", "--name-only", candidate_rev, "--", "src").splitlines()
        with tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"], prefix="combined-gate-") as tmp:
            tmp_path = Path(tmp)
            for rel in listing:
                if rel.endswith(".py"):
                    blob = subprocess.run(
                        ["git", "--no-replace-objects", "cat-file", "blob", f"{candidate_rev}:{rel}"],
                        cwd=repo_root,
                        check=True,
                        capture_output=True,
                    ).stdout
                    (tmp_path / Path(rel).name).write_bytes(blob)
            code = (
                "import importlib, pathlib, sys\n"
                "sys.path.insert(0, sys.argv[1])\n"
                "for p in sorted(pathlib.Path(sys.argv[1]).glob('*.py')):\n"
                "    importlib.import_module(p.stem)\n"
            )
            done = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(tmp_path)], capture_output=True, text=True)
            if done.returncode != 0:
                return (done.stderr or done.stdout).strip().splitlines()[-1]
        return None

    if wanted("S13_combined_only_interaction"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S13_combined_only_interaction",
                "Semantic API break visible only after combining H1 (renames function) and H2 (adds caller of old function), with zero textual conflict.",
                prep_s13,
                run_projections=False,
                combined_check=combined_python_src_check,
            )
        )

    # S14: Rerun against a changed base (stale race injection, charging interloper commit separately).
    def prep_s14(box: dict[str, Path]):
        root = box["root"]
        c0 = arena.base_sha
        h1 = make_commit_on(root, c0, "Stale-race head 1", writes={"src/race_1.py": "R1 = 1\n"})
        h2 = make_commit_on(root, c0, "Stale-race head 2", writes={"src/race_2.py": "R2 = 2\n"})
        return [
            ProducerMember("race-1", h1, c0),
            ProducerMember("race-2", h2, c0),
        ], {"category": "changed-base-stale-retry"}

    def make_stale_injector() -> Callable[[Path], None]:
        fired = False

        def inject(repo_root: Path) -> None:
            nonlocal fired
            if fired:
                return
            fired = True
            from factory.landing.commit_writer import Authority, LINE
            from factory.older.sync_commands import writer as writer_cmd
            from factory.older import sync

            auth = Authority(repo_root)
            cur = auth.ref(LINE)
            interloper = make_commit_on(repo_root, cur, "Concurrent canonical landing", writes={"src/interloper.txt": "moved-base\n"})
            writer_cmd.submit(sync.services(), auth, f"land-interloper/{interloper}", cur, interloper)

        return inject

    if wanted("S14_changed_base_rerun"):
        scenarios.append(
            compare_three_arms(
                arena,
                "S14_changed_base_rerun",
                "Concurrent canonical tip advancement mid-admission forces stale candidate discard and rerun against changed base.",
                prep_s14,
                run_projections=False,
                stale_inject_factory=make_stale_injector,
            )
        )

    return scenarios


def check_deterministic_ordering(arena: StudyArena) -> dict[str, object]:
    from factory.landing.commit_writer import Authority, LINE

    box_a = arena.instantiate("det-order-a")
    with bind_box_context(box_a):
        Authority(box_a["root"]).initialize(arena.base_sha, "repo-det-order")
        c0 = Authority(box_a["root"]).ref(LINE)
        queue_base = (box_a["root"] / "llm-dlc/loops/queue.jsonl").read_text()
        h_alpha = make_commit_on(
            box_a["root"],
            c0,
            "Alpha change",
            writes={
                "src/alpha.txt": "alpha\n",
                "llm-dlc/loops/queue.jsonl": queue_base + '{"time":"2026-12-27T04:00:00Z","event":"tie","entry":"alpha"}\n',
            },
        )
        h_beta = make_commit_on(
            box_a["root"],
            c0,
            "Beta change",
            writes={
                "src/beta.txt": "beta\n",
                "llm-dlc/loops/queue.jsonl": queue_base + '{"time":"2026-12-27T04:00:00Z","event":"tie","entry":"beta"}\n',
            },
        )

    members_ab = [ProducerMember("alpha", h_alpha, c0), ProducerMember("beta", h_beta, c0)]
    members_ba = [ProducerMember("beta", h_beta, c0), ProducerMember("alpha", h_alpha, c0)]
    canonical_key = lambda m: (m.name, m.rev)

    b_perm1 = arena.fork_prepared_box(box_a, "det-perm1")
    b_perm2 = arena.fork_prepared_box(box_a, "det-perm2")
    b_unsorted = arena.fork_prepared_box(box_a, "det-unsorted")

    out_sorted_1 = run_multiparent_arm(b_perm1, sorted(members_ab, key=canonical_key), cache_mode="cold", run_projections=False)
    out_sorted_2 = run_multiparent_arm(b_perm2, sorted(members_ba, key=canonical_key), cache_mode="cold", run_projections=False)
    out_unsorted = run_multiparent_arm(b_unsorted, members_ba, cache_mode="cold", run_projections=False)

    return {
        "canonicalSortProducesIdenticalParents": out_sorted_1.admitted_merge_parents == out_sorted_2.admitted_merge_parents,
        "canonicalSortProducesIdenticalTree": out_sorted_1.final_tree == out_sorted_2.final_tree,
        "tieBreakSensitiveWithoutCanonicalOrder": out_sorted_1.final_tree != out_unsorted.final_tree,
        "canonicalParents": out_sorted_1.admitted_merge_parents,
        "canonicalTree": out_sorted_1.final_tree,
        "reversedOrderTree": out_unsorted.final_tree,
    }


# ---------------------------------------------------------------------------
# S15: Second-Parent Job Announcement Gap (Q130) — Both Flat and Sharded Job Paths
# ---------------------------------------------------------------------------


def measure_second_parent_job_gap(arena: StudyArena) -> dict[str, object]:
    """Check both flat and date-sharded jobs introduced on a non-first parent against an independent expected list."""
    from factory.landing.commit_writer import Authority, LINE
    import records

    pipeline = records.load("study_jobs_pipeline", REPO_ROOT / "jobs/pipeline.py")
    flat_id = "20261227-120000-q170-flat-job"
    sharded_id = "20261227-120001-q170-sharded-job"
    flat_rel = f"verification/jobs/{flat_id}.json"
    sharded_rel = f"verification/jobs/2026/12/27/{sharded_id}.json"
    expected_ids = sorted([flat_id, sharded_id])
    job_writes = {
        flat_rel: json.dumps({"id": flat_id, "title": "Flat Q170 job", "status": "pending", "submitted": {"at": "2026-12-27T12:00:00Z"}}) + "\n",
        sharded_rel: json.dumps({"id": sharded_id, "title": "Sharded Q170 job", "status": "pending", "submitted": {"at": "2026-12-27T12:00:01Z"}}) + "\n",
    }

    ff_box = arena.instantiate("q130-ff")
    with bind_box_context(ff_box):
        Authority(ff_box["root"]).initialize(arena.base_sha, "q130-ff-repo")
        c0 = Authority(ff_box["root"]).ref(LINE)
        h_ff = make_commit_on(ff_box["root"], c0, "Introduce jobs via fast-forward", writes=job_writes)
    out_ff = run_sequential_arm(ff_box, [ProducerMember("job-ff", h_ff, c0)], coalesce_projections=True, cache_mode="cold", run_projections=False)

    seed = arena.instantiate("q130-merge-seed")
    with bind_box_context(seed):
        c0 = arena.base_sha
        l1 = make_commit_on(seed["root"], c0, "Advance canonical line", writes={"src/q130_line.txt": "line\n"})
        Authority(seed["root"]).initialize(l1, "q130-merge-repo")
        h_other = make_commit_on(seed["root"], c0, "Sibling without job", writes={"src/q130_sib.txt": "sib\n"})
        h_job = make_commit_on(seed["root"], c0, "Introduce flat+sharded jobs on non-first parent", writes=job_writes)

    members = [ProducerMember("sibling", h_other, c0), ProducerMember("job-producer", h_job, c0)]
    b_arm2 = arena.fork_prepared_box(seed, "q130-arm2")
    b_arm3 = arena.fork_prepared_box(seed, "q130-arm3")
    out_arm2 = run_sequential_arm(b_arm2, members, coalesce_projections=True, cache_mode="cold", run_projections=False)
    out_arm3 = run_multiparent_arm(b_arm3, members, cache_mode="cold", run_projections=False)

    def inspect_announced(repo_root: Path, before_rev: str, landed_rev: str) -> dict[str, object]:
        expected_raw = git_run(
            repo_root, "diff-tree", "-r", "--name-only", "--diff-filter=AM", before_rev, landed_rev, "--", "verification/jobs/"
        ).splitlines()
        expected = sorted({pipeline.layout.job_id_of(p) for p in expected_raw if pipeline.layout.job_id_of(p)})
        with mock.patch.object(pipeline, "ROOT", repo_root):
            actual = pipeline.announced_jobs(landed_rev)
        in_tree = all(bool(git_run(repo_root, "ls-tree", landed_rev, "--", rel)) for rel in (flat_rel, sharded_rel))
        parents = git_run(repo_root, "show", "-s", "--format=%P", landed_rev).split()
        return {
            "commit": landed_rev,
            "parentCount": len(parents),
            "jobsPresentInTree": in_tree,
            "independentExpectedJobs": expected,
            "pipelineAnnouncedJobs": actual,
            "missedJobs": sorted(set(expected) - set(actual)),
        }

    return {
        "preExistingDefect": True,
        "expectedJobIds": expected_ids,
        "rootCause": (
            "jobs/pipeline.py:announced_jobs runs `git diff-tree --no-commit-id --name-only -r --diff-filter=AM <rev> -- verification/jobs/` "
            "without `-m --first-parent`. Git `diff-tree` on any merge commit (`parents >= 2`) outputs zero paths by default, omitting both "
            "flat and date-sharded job files introduced on parent 2..k from job_times.py `announced` records."
        ),
        "fastForwardSingleParentControl": inspect_announced(ff_box["root"], arena.base_sha, out_ff.post_landing_line),
        "twoParentMergeArm1And2": inspect_announced(b_arm2["root"], out_arm2.member_dispositions["sibling"]["after"], out_arm2.member_dispositions["job-producer"]["after"]),
        "multiParentMergeArm3": inspect_announced(b_arm3["root"], Authority(seed["root"]).ref(LINE), out_arm3.post_landing_line),
    }


# ---------------------------------------------------------------------------
# S16: Reader Parity, Real Changed-Test Selector, Provenance, Dark Run, GC, Recovery & Prototype Cut-Off
# ---------------------------------------------------------------------------


def audit_changed_test_selector(arena: StudyArena) -> dict[str, object]:
    """Compare real test_costs.changed_paths + changed_selection across touched-then-reverted and renamed inputs."""
    from factory.landing.commit_writer import Authority, LINE
    import test_costs

    # Case 1: Head 1 modifies `checks/dep_input.py` (imported by `checks/test_slice.py`), Head 2 reverts it back to base!
    rev_box = arena.instantiate("selector-revert")
    with bind_box_context(rev_box):
        c0 = arena.base_sha
        orig_dep = (rev_box["root"] / "checks/dep_input.py").read_text()
        base_line = make_commit_on(rev_box["root"], c0, "Line advance", writes={"src/sel_line.txt": "1\n"})
        Authority(rev_box["root"]).initialize(base_line, "sel-rev")
        h_touch = make_commit_on(rev_box["root"], c0, "Modify dep_input", writes={"checks/dep_input.py": "FEATURE_VALUE = 99\n"})
        h_revert = make_commit_on(rev_box["root"], h_touch, "Revert dep_input", writes={"checks/dep_input.py": orig_dep})

    b_seq = arena.fork_prepared_box(rev_box, "sel-rev-seq")
    b_mp = arena.fork_prepared_box(rev_box, "sel-rev-mp")
    members = [ProducerMember("touch", h_touch, c0), ProducerMember("revert", h_revert, h_touch, depends_on=["touch"])]
    out_seq = run_sequential_arm(b_seq, members, coalesce_projections=True, cache_mode="cold", run_projections=False)
    out_mp = run_multiparent_arm(b_mp, members, cache_mode="cold", run_projections=False)

    def select_at(root: Path, from_rev: str | None, target_rev: str, *, as_merge_working_copy: bool = False) -> tuple[list[str], list[str]]:
        costs_doc = json.loads((root / "lib/tests/costs.json").read_text())
        if as_merge_working_copy:
            parents = git_run(root, "show", "-s", "--format=%P", target_rev).split()
            paths_set: set[str] = set()
            tpl = r'source.path() ++ "\0" ++ target.path() ++ "\0"'
            for p in parents:
                out = jj_run(root, "diff", "--ignore-working-copy", "-T", tpl, "--from", p, "--to", target_rev)
                paths_set.update(filter(None, out.split("\0")))
            paths = sorted(paths_set)
        else:
            tpl = r'source.path() ++ "\0" ++ target.path() ++ "\0"'
            out = jj_run(root, "diff", "--ignore-working-copy", "-T", tpl, "--from", from_rev, "--to", target_rev)
            paths = sorted(set(filter(None, out.split("\0"))))
        _, py_selected = test_costs.changed_selection(root, costs_doc, paths)
        return paths, sorted(py_selected)

    m1_after = str(out_seq.member_dispositions["touch"]["after"])
    m2_after = str(out_seq.member_dispositions["revert"]["after"])
    _, seq_step1_tests = select_at(b_seq["root"], base_line, m1_after)
    _, seq_step2_tests = select_at(b_seq["root"], m1_after, m2_after)
    seq_union_tests = sorted(set(seq_step1_tests) | set(seq_step2_tests))

    mp_endpoint_paths, mp_endpoint_tests = select_at(b_mp["root"], base_line, out_mp.post_landing_line)
    mp_per_parent_paths, mp_per_parent_tests = select_at(b_mp["root"], None, out_mp.post_landing_line, as_merge_working_copy=True)

    # Case 2: Renamed test dependency (`checks/dep_input.py` -> `checks/dep_renamed.py`), verifying both rename endpoints reach `checks/test_slice.py`!
    ren_box = arena.instantiate("selector-rename")
    with bind_box_context(ren_box):
        c0_r = arena.base_sha
        base_r = make_commit_on(ren_box["root"], c0_r, "Line advance", writes={"src/ren_line.txt": "1\n"})
        Authority(ren_box["root"]).initialize(base_r, "sel-ren")
        h_ren = make_commit_on(ren_box["root"], c0_r, "Rename dep_input", renames=(("checks/dep_input.py", "checks/dep_renamed.py"),))
        h_sib = make_commit_on(ren_box["root"], c0_r, "Sibling", writes={"src/ren_sib.txt": "2\n"})

    b_ren_seq = arena.fork_prepared_box(ren_box, "sel-ren-seq")
    b_ren_mp = arena.fork_prepared_box(ren_box, "sel-ren-mp")
    ren_members = [ProducerMember("ren", h_ren, c0_r), ProducerMember("sib", h_sib, c0_r)]
    out_ren_seq = run_sequential_arm(b_ren_seq, ren_members, coalesce_projections=True, cache_mode="cold", run_projections=False)
    out_ren_mp = run_multiparent_arm(b_ren_mp, ren_members, cache_mode="cold", run_projections=False)

    r1_after = str(out_ren_seq.member_dispositions["ren"]["after"])
    r2_after = str(out_ren_seq.member_dispositions["sib"]["after"])
    ren_p1, ren_t1 = select_at(b_ren_seq["root"], base_r, r1_after)
    ren_p2, ren_t2 = select_at(b_ren_seq["root"], r1_after, r2_after)
    ren_mp_paths, ren_mp_tests = select_at(b_ren_mp["root"], base_r, out_ren_mp.post_landing_line)

    return {
        "touchedThenRevertedInput": {
            "sequentialStep1Tests": seq_step1_tests,
            "sequentialStep2Tests": seq_step2_tests,
            "sequentialPerStepUnionTests": seq_union_tests,
            "multiparentNetEndpointPaths": mp_endpoint_paths,
            "multiparentNetEndpointTests": mp_endpoint_tests,
            "multiparentPerParentUnionPaths": mp_per_parent_paths,
            "multiparentPerParentUnionTests": mp_per_parent_tests,
            "finding": (
                "When Head 1 edits a test dependency and Head 2 reverts it in the same batch, sequential per-step "
                "selection runs `checks/test_slice.py` on Step 1, whereas a batch `--from before` net-endpoint diff "
                "sees zero net change on `checks/dep_input.py` and omits `checks/test_slice.py` unless selection unions "
                "diffs across all merge parents."
            ),
        },
        "renamedDependencyEndpoints": {
            "bothRenameEndpointsPresentInBatch": {"checks/dep_input.py", "checks/dep_renamed.py"} <= set(ren_mp_paths),
            "sequentialUnionTests": sorted(set(ren_t1) | set(ren_t2)),
            "multiparentBatchTests": ren_mp_tests,
            "equalSelection": sorted(set(ren_t1) | set(ren_t2)) == ren_mp_tests,
        },
    }


def audit_readers_and_subsystems(arena: StudyArena) -> dict[str, object]:
    """Run unmodified production readers against Arm 2 (2-parent) vs Arm 3 (multi-parent) disposable repositories."""
    from capture_store import CaptureStore
    from factory.landing import commit_writer, landing_record, merge_resolution
    from factory.landing.commit_writer import Authority, JOURNAL, LINE, WriterError
    from factory.services import dark_box, dark_run, pair_evidence, writer_gc, writer_recovery
    import trace_publication

    seed = arena.instantiate("audit-seed")
    sid1 = "44444444-5555-4666-8777-000000000001"
    sid2 = "44444444-5555-4666-8777-000000000002"
    job_id = "20261227-121500-q170-receipt"
    result_path = f"verification/results/{job_id}/result.json"
    result_blob = json.dumps(
        {
            "id": job_id,
            "status": "failed",
            "problem": True,
            "finishedAt": "2026-12-27T12:15:00Z",
            "collected": {"conflicts": False},
            "job": {"spec": {"labels": {}}},
            "outputs": [],
        },
        indent=2,
    ) + "\n"

    with bind_box_context(seed) as (svc, _):
        from factory.landing import writer_workspace
        Authority(seed["root"]).initialize(arena.base_sha, "audit-repo")
        c0 = Authority(seed["root"]).ref(LINE)
        l1 = make_commit_on(seed["root"], c0, "Line advance before audit", writes={"src/audit_line.txt": "line\n"})
        writer_workspace.land_candidate(svc, Authority(seed["root"]), l1)
        writer_workspace.refresh(Authority(seed["root"]))

        cut1, man1 = seal_trace_cut(
            seed, sid1, ["Audit head 1 work"], ended="2026-12-27T05:00:01Z", change_id="chgaudit0001", summary="Audit head 1"
        )
        cut2, man2 = seal_trace_cut(
            seed, sid2, ["Audit head 2 work"], ended="2026-12-27T05:00:02Z", change_id="chgaudit0002", summary="Audit head 2"
        )
        h1 = make_commit_on(
            seed["root"],
            c0,
            f"Audit head 1\n\nLLM-Trace: {sid1} sha256:{cut1}",
            writes={
                "src/audit_1.py": "X = 1\n",
                f"llm-dlc/traces/{sid1}/manifest.json": json.dumps(man1, indent=2) + "\n",
                result_path: result_blob,
            },
        )
        h2 = make_commit_on(
            seed["root"],
            c0,
            f"Audit head 2\n\nLLM-Trace: {sid2} sha256:{cut2}",
            writes={
                "src/audit_2.py": "Y = 2\n",
                f"llm-dlc/traces/{sid2}/manifest.json": json.dumps(man2, indent=2) + "\n",
            },
        )

    members = [ProducerMember("audit-h1", h1, c0), ProducerMember("audit-h2", h2, c0)]
    b_arm2 = arena.fork_prepared_box(seed, "audit-arm2")
    b_arm3_aliased = arena.fork_prepared_box(seed, "audit-arm3-aliased")
    b_arm3_noalias = arena.fork_prepared_box(seed, "audit-arm3-noalias")

    out2 = run_sequential_arm(b_arm2, members, coalesce_projections=True, cache_mode="cold", run_projections=False)
    # Attach a v1-shaped Integration record naming h1 on the 3-parent Arm 3 landing so the real Rust `itl why`
    # binary evaluates `Integration::checked` directly against the 3-parent Git commit!
    out3_aliased = run_multiparent_arm(
        b_arm3_aliased,
        members,
        cache_mode="cold",
        run_projections=False,
        write_member_aliases=True,
        attach_v1_integration=True,
    )
    out3_noalias = run_multiparent_arm(b_arm3_noalias, members, cache_mode="cold", run_projections=False, write_member_aliases=False)

    # 1. Direct Pairs receipts (`pair_evidence.inclusion`).
    def check_pair_inclusion(box: dict[str, Path]) -> dict[str, str]:
        with bind_box_context(box):
            auth = Authority(box["root"])
            line, journal = pair_evidence.position(auth)
            return {
                "h1": pair_evidence.inclusion(auth, h1, line, journal).state,
                "h2": pair_evidence.inclusion(auth, h2, line, journal).state,
            }

    pairs_arm2 = check_pair_inclusion(b_arm2)
    pairs_arm3_aliased = check_pair_inclusion(b_arm3_aliased)
    pairs_arm3_noalias = check_pair_inclusion(b_arm3_noalias)

    # 2. Core Provenance: separate modeled 2-parent shape precondition from real `itl why` CLI attribution!
    def check_itl_provenance(box: dict[str, Path], target_rev: str) -> dict[str, object]:
        parents = git_run(box["root"], "show", "-s", "--format=%P", target_rev).split()
        itl_cli_report: dict[str, object] = {"available": False}
        if Path(HOST_ITL_BIN).is_file():
            env = {
                **os.environ,
                "HOME": str(box["box"]),
                "XDG_CONFIG_HOME": str(box["box"] / "cfg"),
                "XDG_STATE_HOME": str(box["state"]),
                "XDG_CACHE_HOME": str(box["cache"]),
                "XDG_DATA_HOME": str(box["data"]),
                "ITL_HOOKS": "off",
            }
            init_run = subprocess.run([HOST_ITL_BIN, "work", "init"], cwd=box["root"], env=env, capture_output=True, text=True)
            kinds_run = subprocess.run(
                [HOST_ITL_BIN, "work", "kinds", "update", "--by", "service:study"],
                cwd=box["root"],
                env=env,
                capture_output=True,
                text=True,
            )
            if init_run.returncode == 0 and kinds_run.returncode == 0:
                with mock.patch.dict(os.environ, {**env, "ITL_LANDING_RELAY": "on"}):
                    from factory.landing import landing_relay
                    landing_relay.deliver(Authority(box["root"]), maintenance=True)
            why_v2 = subprocess.run(
                [HOST_ITL_BIN, "why", target_rev, "--json=v2"],
                cwd=box["root"],
                env=env,
                capture_output=True,
                text=True,
            )
            origins_run = subprocess.run(
                [HOST_ITL_BIN, "why", target_rev, "--origins", "--json"],
                cwd=box["root"],
                env=env,
                capture_output=True,
                text=True,
            )
            collab_run = subprocess.run(
                [HOST_ITL_BIN, "why", target_rev, "--collaboration"],
                cwd=box["root"],
                env=env,
                capture_output=True,
                text=True,
            )
            parsed = json.loads(why_v2.stdout) if why_v2.returncode == 0 and why_v2.stdout.strip().startswith("{") else {}
            landings_rows = parsed.get("landings") or []
            verified_integrations = [
                row.get("integration")
                for row in landings_rows
                if isinstance(row, dict) and row.get("integration") is not None
            ]
            itl_cli_report = {
                "available": True,
                "whyJsonV2Exit": why_v2.returncode,
                "originsJsonExit": origins_run.returncode,
                "collaborationExit": collab_run.returncode,
                "gitParentsReported": (parsed.get("git") or {}).get("parents"),
                "verifiedIntegrationRecords": verified_integrations,
                "verifiedIntegrationCount": len(verified_integrations),
                "coverage": parsed.get("coverage"),
                "gaps": parsed.get("gaps"),
            }
        return {
            "commit": target_rev,
            "parentCount": len(parents),
            "modeledIntegrationV1TwoParentShapePrecondition": len(parents) == 2,
            "realItlCliAttribution": itl_cli_report,
        }

    prov_arm2 = check_itl_provenance(b_arm2, str(out2.member_dispositions["audit-h2"]["after"]))
    prov_arm3 = check_itl_provenance(b_arm3_aliased, out3_aliased.post_landing_line)

    # 3. Trace custody & 3-sided jj merge tool / merged_manifests check.
    def check_trace_custody_and_tools(box: dict[str, Path]) -> dict[str, object]:
        with bind_box_context(box):
            auth = Authority(box["root"])
            store = CaptureStore()
            with auth.ledger() as ledger:
                auth.reconcile(ledger)
                rows = ledger.db.execute("SELECT payload FROM events WHERE kind='CommitLanded'").fetchall()
            bindings = [b for r in rows for b in json.loads(r[0]).get("evidence", {}).get("bindings", [])]
            restored_ok = all(
                bool(store.restore(b["session"], b["sha256"], b["cutId"], return_plain=False))
                for b in bindings
            )
            return {"bindingsRecorded": len(bindings), "allCutsRestorable": restored_ok}

    custody_arm2 = check_trace_custody_and_tools(b_arm2)
    custody_arm3 = check_trace_custody_and_tools(b_arm3_aliased)

    tool_box = arena.fork_prepared_box(seed, "audit-3way-tools")
    with bind_box_context(tool_box):
        c_line = Authority(tool_box["root"]).ref(LINE)
        jj_run(tool_box["root"], "new", c_line, h1, h2)
        mm_out = list(
            trace_publication.merged_manifests(
                tool_box["root"],
                lambda *a: subprocess.run(["jj", "--quiet", *a], cwd=tool_box["root"], capture_output=True, text=True),
                set(),
                lambda s, d: f"https://example.com/{s}/{d}",
            )
        )
        f_base = (tool_box["root"] / "verification/findings.md").read_text()
        jj_run(tool_box["root"], "new", c_line)
        p_a = make_commit_on(tool_box["root"], arena.base_sha, "FA", writes={"verification/findings.md": f_base + "\n## VF-NEW-ta: A\n"})
        p_b = make_commit_on(tool_box["root"], arena.base_sha, "FB", writes={"verification/findings.md": f_base + "\n## VF-NEW-tb: B\n"})
        p_c = make_commit_on(tool_box["root"], arena.base_sha, "FC", writes={"verification/findings.md": f_base + "\n## VF-NEW-tc: C\n"})
        jj_run(tool_box["root"], "new", p_a, p_b, p_c)
        three_sided_conflicts = merge_resolution.conflicted(tool_box["root"])
        by_tool_ok, by_tool_msg = merge_resolution._by_tool(tool_box["root"], "verification/findings.md", "findings")
        jj_run(tool_box["root"], "new", c_line)

    # 4. Real changed-test selector audit (touched-then-reverted + rename endpoints).
    selector_audit = audit_changed_test_selector(arena)

    # 5. Dark-run feed & single-descriptor uniqueness check (`dark_box` + `dark_run.answers`).
    def check_dark_box(box: dict[str, Path], inject_duplicate_descriptor: bool = False) -> dict[str, object]:
        from factory.rules import files as rule_files

        if not Path(HOST_ITL_BIN).is_file():
            return {"available": False}
        journal_dir = box["box"] / ("dark-dup" if inject_duplicate_descriptor else "dark-journal")
        journal_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (
            mock.patch.dict(os.environ, {"ITL": HOST_ITL_BIN, "XDG_STATE_HOME": str(journal_dir / "state")}),
            mock.patch.object(dark_box, "REPO", box["root"]),
            mock.patch.object(dark_box, "named", None),
        ):
            dark_box.prepare(journal_dir)
            work = dark_box.open_journal(journal_dir, "dark-run", "study-v1")
            fed = dark_box.feed(work)
            decided = dark_box.decide(work, rule_files.Files(box["root"]))
            if inject_duplicate_descriptor:
                auth = Authority(box["root"])
                desc_oid = auth.ref(JOURNAL)
                tip = auth.ref(LINE)
                itl = dark_box.client()
                work.apply(
                    itl.record(
                        "synthetic-second-member-asked",
                        "LandingRequested",
                        1,
                        f"landing/land-candidate/{h2}",
                        {"submission": f"land-candidate/{h2}", "attempt": "synth", "candidate": h2, "before": c0},
                        actor=itl.UNKNOWN,
                        inputs=[],
                    ),
                    itl.record(
                        "synthetic-second-member-event",
                        "CommitLanded",
                        1,
                        f"landing/land-candidate/{h2}",
                        {"submission": f"land-candidate/{h2}", "attempt": "synth", "landing": desc_oid, "line": tip},
                        actor=itl.UNKNOWN,
                        inputs=["synthetic-second-member-asked"],
                    ),
                )
            try:
                by_key, _, _ = dark_run.answers(work)
                return {
                    "available": True,
                    "status": "ok",
                    "fed": fed,
                    "decided": decided,
                    "landingsCount": len(by_key["landings"]),
                    "observedJobs": {
                        k: v["answer"]["jobs"]
                        for k, v in by_key["landings"].items()
                        if v["answer"]["jobs"]
                    },
                }
            except Exception as exc:
                return {"available": True, "status": "rejected", "error": f"{type(exc).__name__}: {exc}"}

    dark_arm2 = check_dark_box(b_arm2)
    dark_arm3_single = check_dark_box(b_arm3_aliased, inject_duplicate_descriptor=False)
    dark_arm3_dup_rejected = check_dark_box(b_arm3_aliased, inject_duplicate_descriptor=True)

    # 6. Retention (`writer_gc.select`) & Backup/Restore (`writer_recovery.backup` / `restore`).
    def check_gc_and_recovery(box: dict[str, Path], label: str, *, run_backup_restore: bool = True) -> dict[str, object]:
        with bind_box_context(box):
            auth = Authority(box["root"])
            with auth.ledger() as ledger:
                auth.reconcile(ledger)
            auth.set_mode("paused")
            try:
                with auth.ledger() as ledger:
                    plan, _ = writer_gc.select(auth, ledger, keep_days=0, now=time.time() + 86400 * 10)
                gc_result: dict[str, object] = {"status": "ok", "refsBefore": plan["refsBefore"], "prunableCount": plan["count"]}
            except WriterError as exc:
                gc_result = {"status": "rejected", "error": str(exc)}

            recovery_info: dict[str, object] = {"skipped": True}
            if run_backup_restore:
                backup_dir = box["box"] / f"backup-{label}"
                saved = writer_recovery.backup(auth, backup_dir, box["state"])
                _, _, held_refs = writer_recovery.verify_backup(auth, backup_dir)
                restore_target = box["box"] / f"restored-repo-{label}"
                restore_originals = box["box"] / f"restored-originals-{label}"
                restore_target.mkdir(mode=0o700)
                restore_originals.mkdir(mode=0o700)
                subprocess.run(["git", "init", "-q"], cwd=restore_target, check=True)
                restored_auth = Authority(restore_target)
                with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(restore_originals)}):
                    restored = writer_recovery.restore(restored_auth, backup_dir, box["state"])
                recovery_info = {
                    "backupFiles": saved["files"],
                    "verifiedRefsCount": len(held_refs),
                    "restoreState": restored["state"],
                    "restoredTipMatches": restored["commit"] == auth.ref(LINE),
                }
            auth.set_mode("active")
            return {"gc": gc_result, **recovery_info}

    ops_arm2 = check_gc_and_recovery(b_arm2, "arm2", run_backup_restore=True)
    ops_arm3_aliased = check_gc_and_recovery(b_arm3_aliased, "arm3-aliased", run_backup_restore=True)
    ops_arm3_noalias = check_gc_and_recovery(b_arm3_noalias, "arm3-noalias", run_backup_restore=False)

    # 7. Interrupted multi-parent prototype transaction (`_admit_multiparent_atomic` cut off mid-step across 7 refs!).
    mp_cutoff_outcomes = []
    for cut_after in (0, 2):
        cbox = arena.fork_prepared_box(seed, f"audit-mp-cutoff-{cut_after}")
        with bind_box_context(cbox) as (svc, _), mock.patch.object(commit_writer, "LEFT_OVER", 0):
            auth = Authority(cbox["root"])
            old_tip = auth.ref(LINE)
            cand_sha = _build_multiparent_candidate(auth, svc, old_tip, [h1, h2], [f"MP cutoff {cut_after}"])
            usual_cmd = Authority.command

            def partial_mp_kill(self_auth, *args, data=None, **options):
                if args[0] != "update-ref" or JOURNAL not in (data or b"").decode():
                    return usual_cmd(self_auth, *args, data=data, **options)
                changes = [ln.split() for ln in data.decode().splitlines() if ln.startswith(("create ", "update "))]
                for _, name, new_oid, *_ in changes[:cut_after]:
                    usual_cmd(self_auth, "update-ref", name, new_oid)
                for _, name, *_ in changes[cut_after:]:
                    lk = self_auth.directory.parent / (name + ".lock")
                    lk.parent.mkdir(parents=True, exist_ok=True)
                    lk.touch()
                raise RuntimeError("simulated hard kill mid-prototype-batch-transaction")

            with mock.patch.object(Authority, "command", partial_mp_kill):
                with contextlib.suppress(RuntimeError):
                    _admit_multiparent_atomic(auth, svc, old_tip, cand_sha, members, [], write_member_aliases=True)

            step_existed = (auth.directory / "step.json").is_file()
            with contextlib.redirect_stderr(io.StringIO()), auth.lock():
                pass  # lock acquisition settles step.json across LINE, batch receipt, both member aliases, JOURNAL, checked/, CHAIN!
            m1_lookup = batch_member_lookup(auth, f"land-candidate/{h1}")
            m2_lookup = batch_member_lookup(auth, f"land-candidate/{h2}")
            locks_remaining = [str(p) for p in (cbox["root"] / ".git/refs").rglob("*.lock")]
            journal_matches_line = auth.read(auth.ref(JOURNAL))[0]["after"] == auth.ref(LINE)
            record_consistent = auth.look(landing_record.CHAIN)[landing_record.CHAIN][1]["journal"] == auth.ref(JOURNAL)
            expected_landed = cut_after > 0
            mp_cutoff_outcomes.append(
                {
                    "refsMovedBeforeKill": cut_after,
                    "stepFileSaved": step_existed,
                    "atomicAllOrNothingOutcome": (bool(m1_lookup) == expected_landed and bool(m2_lookup) == expected_landed),
                    "member1LookupPresent": bool(m1_lookup),
                    "member2LookupPresent": bool(m2_lookup),
                    "lineAtCandidate": (auth.ref(LINE) == cand_sha) == expected_landed,
                    "locksRemaining": len(locks_remaining),
                    "journalMatchesLine": journal_matches_line,
                    "landingRecordConsistent": record_consistent,
                }
            )

    return {
        "treeParity": {
            "postLandingTreeEqual": out2.post_landing_tree == out3_aliased.post_landing_tree,
            "finalTreeEqual": out2.final_tree == out3_aliased.final_tree,
        },
        "changedTestSelectorParity": selector_audit,
        "directPairsReceipts": {
            "arm2Sequential": pairs_arm2,
            "arm3WithPerMemberAcceptedAliases": pairs_arm3_aliased,
            "arm3WithoutMemberAliases": pairs_arm3_noalias,
        },
        "coreProvenanceAndCollaboration": {
            "arm2TwoParentMerge": prov_arm2,
            "arm3MultiParentMergeWithV1IntegrationAttempt": prov_arm3,
        },
        "traceCustodyAndMergeTools": {
            "arm2Custody": custody_arm2,
            "arm3Custody": custody_arm3,
            "mergedManifestsOn3ParentWorkingCopy": len(mm_out),
            "threeSidedConflictDetectedByJj": three_sided_conflicts,
            "jjMergeToolOn3SidedFindingsConflict": {"succeeded": by_tool_ok, "diagnostic": by_tool_msg},
        },
        "darkRunComparison": {
            "arm2": dark_arm2,
            "arm3SingleBatchDescriptor": dark_arm3_single,
            "arm3SyntheticPerMemberEventsOnOneDescriptor": dark_arm3_dup_rejected,
        },
        "retentionBackupRecovery": {
            "arm2": ops_arm2,
            "arm3WithPerMemberAcceptedAliases": ops_arm3_aliased,
            "arm3WithoutMemberAliases": ops_arm3_noalias,
            "prototypeMultiParentInterruptedStepRecovery": mp_cutoff_outcomes,
        },
        "demonstratedReaderFailures": [
            "factory/services/pair_evidence.py:inclusion returns 'indirect' without per-member accepted/ aliases and 'unknown' with aliases because Authority.receipt rejects non-review-batch shared descriptors.",
            "Real `itl why <REV> --json=v2` rejects a v1 Integration record attached to a 3-parent generated merge (`verifiedIntegrationCount: 0` with `invalid-integration` gap, whereas 2-parent Arm 2 reports `verifiedIntegrationCount: 1`), and v1 schema has no field for second/later incoming heads.",
            "lib/tools/test_costs.py `--from <before>` net-endpoint changed-test selection omits tests for files touched by one batch member and reverted by a later batch member, unlike sequential per-step selection or per-parent merge diff union.",
            "factory/services/dark_run.py:answers raises `Problem: more than one CommitLanded names the same Git descriptor` if per-member CommitLanded events reference a shared batch descriptor, while one batch CommitLanded omits per-member landing/land-candidate/<sha> items.",
            "factory/services/writer_gc.py:descriptors raises `WriterError: unknown writer ref ownership` when per-member accepted/<key> aliases point to a batch landing descriptor.",
            "llm-dlc/tools/trace_publication.py:merged_manifests exits immediately when `len(parents) != 2`, and `jj resolve --tool` fails on >=3-sided conflicts (`At most 2 sides are supported`).",
        ],
        "inferredRolloutRisks": [
            "Coordinating atomic cutover of external `itl` CLI binaries (`Integration` v2), Python writer/GC readers (`itl-commit-writer/v2`), and dark-run journal `FORM` (`4 -> 5`) across standing watcher and pair workspaces without split-brain history interpretation.",
            "Higher tail admission latency and wasted multi-way merge/verification work under realistic conflict or semantic-interaction rates.",
        ],
    }


# ---------------------------------------------------------------------------
# Hypothetical 24h Traffic Model Grounded in Prompt Aggregate Counts (`d24c42602dc8`)
# ---------------------------------------------------------------------------


def model_24h_baseline(scenarios: list[dict[str, object]]) -> dict[str, object]:
    """Hypothetical 24h arrival-clustering model anchored to observed aggregate counts through d24c42602dc8."""
    by_id = {s["scenario"]: s for s in scenarios}
    s1_warm = by_id["S01_singleton"]["results"]["warm"]
    s3_warm = by_id["S03_burst_3_overlapping"]["results"]["warm"]
    s4_cold = by_id["S04_burst_4_traced"]["results"]["cold"]
    s12_cold = by_id["S12_conflict_and_dependant_isolation"]["results"]["cold"]
    s13_cold = by_id["S13_combined_only_interaction"]["results"]["cold"]

    traffic = {
        "windowHours": 24,
        "referenceRevision": "d24c42602dc8",
        "observedFirstParentCommits": 246,
        "observedMerges": 114,
        "observedRenderCommits": 43,
        "observedNonRenderFirstParentCommits": 246 - 43,
        "noteOnAggregateLimits": (
            "Aggregate 24h counts alone cannot establish exact inter-arrival burst clustering or prove that all "
            "203 non-render first-parent commits were distinct external producer admissions. The burst mixes below "
            "are therefore explicit hypothetical sensitivity bounds over the 114 observed merges."
        ),
        "meanSecondsBetweenMerges": round(86400 / 114, 2),
        "metricsCoalescingWindowSeconds": 1800,
    }

    k1_wall_mean = statistics.mean(s1_warm[a]["metrics"]["wall_seconds"] for a in ("arm1", "arm2", "arm3"))
    k1_cpu_mean = statistics.mean(s1_warm[a]["metrics"]["cpu_total_seconds"] for a in ("arm1", "arm2", "arm3"))

    def project_mix(
        *,
        singletons: int,
        clean_burst2: int,
        clean_burst3: int,
        clean_burst4: int,
        conflicted_burst3: int,
    ) -> dict[str, object]:
        wall_totals: dict[str, float] = {}
        cpu_totals: dict[str, float] = {}
        renders_totals: dict[str, int] = {}
        for arm in ("arm1", "arm2", "arm3"):
            s3_w, s3_c = s3_warm[arm]["metrics"]["wall_seconds"], s3_warm[arm]["metrics"]["cpu_total_seconds"]
            s4_w, s4_c = s4_cold[arm]["metrics"]["wall_seconds"], s4_cold[arm]["metrics"]["cpu_total_seconds"]
            b2_w, b2_c = (2.0 / 3.0) * s3_w, (2.0 / 3.0) * s3_c
            bad3_w = 0.5 * (s12_cold[arm]["metrics"]["wall_seconds"] + s13_cold[arm]["metrics"]["wall_seconds"])
            bad3_c = 0.5 * (s12_cold[arm]["metrics"]["cpu_total_seconds"] + s13_cold[arm]["metrics"]["cpu_total_seconds"])

            wall_totals[arm] = round(
                singletons * k1_wall_mean
                + clean_burst2 * b2_w
                + clean_burst3 * s3_w
                + clean_burst4 * s4_w
                + conflicted_burst3 * bad3_w,
                3,
            )
            cpu_totals[arm] = round(
                singletons * k1_cpu_mean
                + clean_burst2 * b2_c
                + clean_burst3 * s3_c
                + clean_burst4 * s4_c
                + conflicted_burst3 * bad3_c,
                3,
            )
            s3_r = s3_warm[arm]["metrics"]["renderer_invocations_total"]
            s4_r = s4_cold[arm]["metrics"]["renderer_invocations_total"]
            b2_r = 2 if arm == "arm1" else 1
            renders_totals[arm] = singletons * 1 + clean_burst2 * b2_r + clean_burst3 * s3_r + clean_burst4 * s4_r

        return {
            "hypothetical": True,
            "batchCounts": {
                "singleton": singletons,
                "cleanBurst2": clean_burst2,
                "cleanBurst3": clean_burst3,
                "cleanBurst4": clean_burst4,
                "conflictedOrInteractionBurst3": conflicted_burst3,
            },
            "totalMergedHeads": singletons + 2 * clean_burst2 + 3 * clean_burst3 + 4 * clean_burst4 + 3 * conflicted_burst3,
            "modeledFixtureScaleCpuSeconds24h": cpu_totals,
            "modeledFixtureScaleWallSeconds24h": wall_totals,
            "modeledProjectionRenders24h": renders_totals,
            "arm2CpuSavingsVsArm1Percent": round(
                100.0 * (cpu_totals["arm1"] - cpu_totals["arm2"]) / max(cpu_totals["arm1"], 1e-9), 2
            ),
            "arm3AdditionalCpuSavingsOverArm2Seconds24h": round(cpu_totals["arm2"] - cpu_totals["arm3"], 3),
            "arm3AdditionalCpuSavingsOverArm2PercentOf24hCore": round(
                100.0 * (cpu_totals["arm2"] - cpu_totals["arm3"]) / 86400.0, 4
            ),
            "arm3AdditionalWallSavingsOverArm2Seconds24h": round(wall_totals["arm2"] - wall_totals["arm3"], 3),
        }

    return {
        "kind": "hypothetical-sensitivity-model-from-measured-arms-and-24h-aggregate-counts",
        "baseline24h": traffic,
        "hypotheticalLowClustering24hMix": project_mix(
            singletons=84, clean_burst2=9, clean_burst3=2, clean_burst4=0, conflicted_burst3=2
        ),
        "hypotheticalHighBurst24hMix": project_mix(
            singletons=30, clean_burst2=14, clean_burst3=8, clean_burst4=5, conflicted_burst3=4
        ),
    }


def run_full_study(*, execution_caps: dict[str, object] | None = None) -> dict[str, object]:
    scratch = create_scratch_root()
    try:
        isolation = isolate_process_environment(scratch)
        _bootstrap_imports()
        t_start = time.perf_counter()
        arena = StudyArena(scratch)
        scenarios = build_scenarios(arena)
        ordering = check_deterministic_ordering(arena)
        q130_gap = measure_second_parent_job_gap(arena)
        reader_audit = audit_readers_and_subsystems(arena)
        traffic_model = model_24h_baseline(scenarios)
        elapsed = round(time.perf_counter() - t_start, 3)

        return {
            "schema": "itl-watcher-topology-study/v1",
            "question": "Q170",
            "handoff": "advisor/watcher-topology",
            "edition": 1,
            "studyBaseRevision": "1fa29ed1da80d02498c9d7a94112c11c6bb689f0",
            "studyElapsedSeconds": elapsed,
            "withinInlineProbeBudget300s": elapsed <= 300.0,
            "executionCaps": execution_caps or inspect_execution_caps(elapsed),
            "isolationAudit": isolation,
            "quantityClassification": {
                "measured": [
                    "wall_seconds and batch_settled_ms",
                    "cpu_self_seconds, cpu_children_seconds, cpu_total_seconds (getrusage deltas)",
                    "parent_proc_wchar_bytes (/proc/self/io wchar delta of study driver)",
                    "verification_checks (Evidence.evaluate calls) and combined_gate_checks",
                    "renderer_attempts_total, renderer_invocations_total, and per-kind executed / covered / failed counts",
                    "descriptor-classified admission_commits_on_line, projection_commits_on_line, injected_interloper_commits, satisfied_descriptors, and projection_causal_because_counts",
                    "git_objects_created, retries (stale base), and rebuilds (multi-parent conflict/interaction isolation)",
                    "per_member_admission_latency_ms (first, mean, p50, max, per-member) and batch_settled_ms",
                ],
                "measuredProxiesWithLimitations": [
                    "net_footprint_plus_scratch_bytes (net directory size delta across repo/state/originals plus sum of exited places.scratch workspace snapshots; does not capture overwritten or unlinked intermediate files inside a command)",
                    "peak_single_scratch_dir_bytes (high-water mark of individual places.scratch directories sampled at context exit, not concurrent multi-directory sum)",
                    "cumulative_process_maxrss_kb (getrusage lifetime high-water RSS across the study process and waited children, not reset between arms)",
                ],
                "modeled": [
                    "modeledIntegrationV1TwoParentShapePrecondition (necessary len(parents)==2 shape check, paired with actual `itl why` CLI attribution output)",
                    "workloadModel24h hypothetical low-clustering and high-burst 24h sensitivity projections anchored to the 246-commit / 114-merge / 43-render aggregate counts through d24c42602dc8",
                ],
                "unavailable": [
                    "child_block_write_bytes (POSIX wait4/getrusage omits per-child storage block write byte counters)",
                    "live 24h inter-arrival timestamps and per-commit producer identities from production journals (excluded by offline-only isolation rule)",
                ],
            },
            "standIns": [
                "Disposable colocated git+jj repository seeded with a 1-test Python/Rust stand-in inventory (`checks/test_slice.py` importing `checks/dep_input.py`) and minimal `test-cost-baseline/v1` `baseline.json.gz`.",
                "Local directory archive store (`ITL_ORIGINALS_STORE=dir:...`) standing in for remote R2 object storage.",
            ],
            "scenarios": scenarios,
            "deterministicOrdering": ordering,
            "secondParentJobGapQ130": q130_gap,
            "readerAndSubsystemAudit": reader_audit,
            "workloadModel24h": traffic_model,
            "requiredContractsBeforeAnyMultiParentImplementation": [
                {
                    "contract": "itl-commit-writer/v2 & itl-landing-record/v2 batch-member receipts",
                    "files": [
                        "factory/landing/commit_writer.py",
                        "factory/landing/landing_record.py",
                        ".itl/events/landings.toml",
                    ],
                    "why": "Authority.receipt and review_aliases only permit shared descriptors for `review-batch/*`; multi-parent admission needs a versioned `batchMembers` attestation schema and per-member receipt projection.",
                },
                {
                    "contract": "Pairs inclusion reader update",
                    "files": ["factory/services/pair_evidence.py"],
                    "why": "pair_evidence.inclusion requires `receipt['submission'] == 'land-candidate/' + incoming` and `candidate == after`; without a v2 member-inclusion rule it reports 'indirect' or 'unknown'.",
                },
                {
                    "contract": "Core provenance Integration v2",
                    "files": [
                        "engine/cli/src/provenance/integration.rs",
                        "engine/cli/src/provenance/collaboration/timeline.rs",
                        "engine/cli/src/provenance/index.rs",
                    ],
                    "why": "Integration v1 (`#[serde(deny_unknown_fields)]`) holds a single `incoming: Oid` and `Integration::checked` enforces exact 2-parent slice `[before, tip]`. Multi-parent merges require an ordered `incoming: Vec<Oid>` + per-parent resolution chain and coordinated `itl` binary rollout.",
                },
                {
                    "contract": "Changed-test selector per-parent union rule for `--from` ranges",
                    "files": ["lib/tools/test_costs.py"],
                    "why": "Net endpoint diff (`--from before --to batch_merge`) drops files modified by one batch parent and reverted by another; batch pre-merge gates must union per-parent diffs.",
                },
                {
                    "contract": "Dark-run feed & comparison schema (FORM 4 -> 5)",
                    "files": ["factory/services/dark_box.py", "factory/services/dark_run.py"],
                    "why": "dark_run.answers rejects multiple CommitLanded events naming one Git descriptor, while dark_box.descriptor requires 1-to-1 submission equality.",
                },
                {
                    "contract": "Writer GC ref-ownership accounting",
                    "files": ["factory/services/writer_gc.py"],
                    "why": "writer_gc.descriptors fails with `unknown writer ref ownership` on per-member accepted/<key> aliases outside `review_aliases`.",
                },
                {
                    "contract": "Multi-sided merge-resolution & trace regeneration contract",
                    "files": ["llm-dlc/tools/trace_publication.py", "factory/landing/merge_resolution.py"],
                    "why": "trace_publication.merged_manifests exits when `len(parents) != 2`, and `jj resolve --tool` cannot pass >=3-sided conflicts to 3-argument `merge_file(base, left, right, output)`.",
                },
                {
                    "contract": "Non-first-parent job announcement diff (Q130, independent of Arm 3)",
                    "files": ["jobs/pipeline.py"],
                    "why": "announced_jobs uses `git diff-tree <rev>` without `-m --first-parent`, omitting flat and sharded jobs introduced on parent 2..k of any merge commit.",
                },
            ],
            "openIntegrationChecks": [
                {
                    "item": "Full-repository scale benchmark of multi-cascade projection bursts (exceeds 300s inline probe cap; left open for pipeline queue if needed)",
                    "command": "python3 jobs/pipeline.py submit --purpose measurement --title 'Q170 extended full-cascade topology benchmark' ...",
                    "estimatedResources": {"cpus": 2, "memory": "2 GiB", "duration": "10-15 minutes"},
                },
                {
                    "item": "Full-repository timing of Arm 2 immediate-projection coalescing (`ledger.cover` for finding-numbers, test-costs, script-inventory, candidate-page)",
                },
                {
                    "item": "Separate repair brief for Q130 (`jobs/pipeline.py:announced_jobs` first-parent diff across merges)",
                },
            ],
            "recommendation": {
                "decision": "retain-current-two-parent-writer",
                "followUp": "prefer-arm2-projection-coalescing-if-burst-renders-grow",
                "summary": (
                    "Retain the current two-parent single-head writer (`Watcher-runner keeps single-revision admission`). "
                    "Do NOT implement multi-parent landings: (1) under the 24h baseline (246 first-parent commits, 114 merges, "
                    "43 render commits; ~1 merge every 12.6 minutes, with metrics already coalesced over 30 minutes), grouping "
                    "headroom is modest; (2) Arm 2 (coalescing redundant immediate projection renders on top of sequential "
                    "two-parent admissions, matching the `ledger.cover` pattern `metrics` already uses) captures all burst "
                    "projection render savings without changing Git history topology and remains compatible with all readers "
                    "audited in S16; (3) Arm 3 increases first-member latency and rebuild overhead on conflicts or combined-only "
                    "semantic interactions, and fails across unmodified `pair_evidence.inclusion`, Core `itl why` `Integration` v1, "
                    "`test_costs.py --from` net-diff selection on touched-then-reverted inputs, `dark_run` per-member tracking, "
                    "`writer_gc` ref ownership, `trace_publication.merged_manifests`, and `jj` 3-way merge tools."
                ),
            },
        }
    finally:
        if os.environ.get("Q170_KEEP_SCRATCH") != "1":
            shutil.rmtree(scratch, ignore_errors=True)


def verify_against_saved(fresh: dict[str, object], saved: dict[str, object]) -> list[str]:
    """Verify deterministic behavioral, parity, disposition, and audit invariants across runs."""
    problems = []
    for field_name in ("schema", "question", "studyBaseRevision"):
        if fresh.get(field_name) != saved.get(field_name):
            problems.append(f"mismatch on {field_name}: {fresh.get(field_name)} != {saved.get(field_name)}")
    if fresh["recommendation"]["decision"] != saved["recommendation"]["decision"]:
        problems.append("recommendation decision changed")
    if fresh["deterministicOrdering"]["canonicalSortProducesIdenticalParents"] is not True:
        problems.append("canonical sort failed parent determinism")
    if fresh["deterministicOrdering"]["canonicalSortProducesIdenticalTree"] is not True:
        problems.append("canonical sort failed tree determinism")
    expected_q130 = ["20261227-120000-q170-flat-job", "20261227-120001-q170-sharded-job"]
    if fresh["secondParentJobGapQ130"]["twoParentMergeArm1And2"]["missedJobs"] != expected_q130:
        problems.append("Q130 two-parent job gap check did not reproduce expected flat+sharded missed jobs")
    if fresh["secondParentJobGapQ130"]["multiParentMergeArm3"]["missedJobs"] != expected_q130:
        problems.append("Q130 multi-parent job gap check did not reproduce expected flat+sharded missed jobs")

    fresh_s = {s["scenario"]: s for s in fresh["scenarios"]}
    saved_s = {s["scenario"]: s for s in saved["scenarios"]}
    if set(fresh_s) != set(saved_s):
        problems.append("scenario set changed")
        return problems

    for name, f_scen in fresh_s.items():
        s_scen = saved_s[name]
        for cm in f_scen["results"]:
            f_par = f_scen["results"][cm]["parity"]
            s_par = s_scen["results"][cm]["parity"]
            if not f_par.get("expectedDispositionsMatched"):
                problems.append(f"{name} ({cm}): expected dispositions mismatch: {f_par.get('dispositionMismatches')}")
            for req_equal in (
                "arm1_vs_arm2_final_tree_equal",
                "arm1_vs_arm3_final_tree_equal",
                "arm2_vs_arm3_final_tree_equal",
                "arm2_vs_arm3_post_landing_tree_equal",
                "publishedViewsEqual",
            ):
                if f_par.get(req_equal) is not True:
                    problems.append(f"{name} ({cm}): divergent tree or projection view on {req_equal}: {f_par}")
            if not f_par.get("arm1_interleaved_projections_before_last_admission") and f_par.get("arm1_vs_arm3_post_landing_tree_equal") is not True:
                problems.append(f"{name} ({cm}): unexpected pre-projection tree divergence in arm1: {f_par}")
            if f_par != s_par:
                problems.append(f"{name} ({cm}): parity block differed: {f_par} != {s_par}")
            for arm in ("arm1", "arm2", "arm3"):
                f_states = {k: v["state"] for k, v in f_scen["results"][cm][arm]["dispositions"].items()}
                s_states = {k: v["state"] for k, v in s_scen["results"][cm][arm]["dispositions"].items()}
                if f_states != s_states:
                    problems.append(f"{name} ({cm}, {arm}): member dispositions differed: {f_states} != {s_states}")
                for exact_metric in (
                    "verification_checks",
                    "combined_gate_checks",
                    "renderer_attempts_total",
                    "renderer_invocations_total",
                    "admission_commits_on_line",
                    "projection_commits_on_line",
                    "injected_interloper_commits",
                    "satisfied_descriptors",
                    "projection_causal_because_counts",
                    "retries",
                    "rebuilds",
                ):
                    fv = f_scen["results"][cm][arm]["metrics"][exact_metric]
                    sv = s_scen["results"][cm][arm]["metrics"][exact_metric]
                    if fv != sv:
                        problems.append(f"{name} ({cm}, {arm}) {exact_metric}: {fv} != {sv}")
    return problems


QUICK_VERIFY_SCENARIOS = {
    "S01_singleton",
    "S03_burst_3_overlapping",
    "S05_dependent_and_duplicate_heads",
    "S10_structured_rule_merges_clean",
    "S12_conflict_and_dependant_isolation",
    "S13_combined_only_interaction",
}


def run_quick_verification_slice(saved: dict[str, object]) -> tuple[list[str], float]:
    """Run a fast (<90s) representative verification slice in fresh scratch and check against saved results.json."""
    scratch = create_scratch_root("q170-quick-verify-")
    try:
        isolate_process_environment(scratch)
        _bootstrap_imports()
        t_start = time.perf_counter()
        arena = StudyArena(scratch)
        fresh_scenarios = build_scenarios(arena, only_scenarios=QUICK_VERIFY_SCENARIOS)
        ordering = check_deterministic_ordering(arena)
        q130_gap = measure_second_parent_job_gap(arena)
        selector = audit_changed_test_selector(arena)
        elapsed = round(time.perf_counter() - t_start, 3)

        subset_saved = {
            **saved,
            "scenarios": [s for s in saved["scenarios"] if s["scenario"] in QUICK_VERIFY_SCENARIOS],
        }
        subset_fresh = {
            "schema": saved.get("schema"),
            "question": saved.get("question"),
            "studyBaseRevision": saved.get("studyBaseRevision"),
            "recommendation": saved.get("recommendation"),
            "deterministicOrdering": ordering,
            "secondParentJobGapQ130": q130_gap,
            "scenarios": fresh_scenarios,
        }
        problems = verify_against_saved(subset_fresh, subset_saved)
        if "checks/test_slice.py" not in selector["touchedThenRevertedInput"]["sequentialPerStepUnionTests"]:
            problems.append("selector check failed sequential touched-then-reverted coverage")
        if selector["touchedThenRevertedInput"]["multiparentNetEndpointTests"] != []:
            problems.append("selector check failed net-endpoint touched-then-reverted omission")
        return problems, elapsed
    finally:
        if os.environ.get("Q170_KEEP_SCRATCH") != "1":
            shutil.rmtree(scratch, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().with_name("results.json"),
        help="Path to write or verify results.json",
    )
    parser.add_argument("--quick-verify", action="store_true", help="Run fast (<90s) representative slice and verify against --out")
    parser.add_argument("--verify-only", action="store_true", help="Run bounded full study (<300s) in fresh scratch and verify against --out")
    parser.add_argument("--keep-scratch", action="store_true", help="Retain disposable scratch folder for inspection")
    args = parser.parse_args(argv)
    if args.keep_scratch:
        os.environ["Q170_KEEP_SCRATCH"] = "1"

    if args.quick_verify:
        saved = json.loads(args.out.read_text())
        problems, elapsed = run_quick_verification_slice(saved)
        if problems:
            for item in problems:
                print(f"QUICK VERIFY FAILED: {item}", file=sys.stderr)
            return 1
        print(
            f"quick-verified {len(QUICK_VERIFY_SCENARIOS)} representative scenarios + ordering + Q130 + selector against {args.out} in {elapsed}s"
        )
        return 0

    fresh = run_full_study()
    if args.verify_only:
        saved = json.loads(args.out.read_text())
        problems = verify_against_saved(fresh, saved)
        if problems:
            for item in problems:
                print(f"VERIFY FAILED: {item}", file=sys.stderr)
            return 1
        print(f"verified {len(fresh['scenarios'])} scenarios and all reader/audit checks against {args.out} in {fresh['studyElapsedSeconds']}s")
        return 0

    args.out.write_text(json.dumps(fresh, indent=2, sort_keys=False) + "\n")
    print(f"wrote {args.out} ({len(fresh['scenarios'])} scenarios in {fresh['studyElapsedSeconds']}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
