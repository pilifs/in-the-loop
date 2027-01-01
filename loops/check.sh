#!/usr/bin/env bash
# Linux, Python 3.11+, an offline Cargo cache and the checkout's test dependencies.
set -euo pipefail
cd "$(dirname "$0")/.."
export TMPDIR="${HOME}/.cache/in-the-loop"
mkdir -p "$TMPDIR"
scratch="$(mktemp -d "$TMPDIR/check-loops.XXXXXXXX")"
trap 'rm -rf -- "$scratch"' EXIT
export TMPDIR="$scratch" TEST_COST=tool ITL_ORIGINALS_OFF=1 VERIFY_MACHINE_CONFIG=""
export CARGO_TARGET_DIR="$scratch/build"
export PATH="$CARGO_TARGET_DIR/release:$PATH"
if [[ $# -gt 1 || ( $# -eq 1 && "$1" != --history ) ]]; then
    echo "usage: bash loops/check.sh [--history]" >&2
    exit 2
fi
java=loops/java-formal-verification
pelican=loops/pelican-swarm-benchmark
active=projects/pelican-swarm-benchmark
python3 "$java/test_pool_trial.py"
python3 "$java/test_protection.py"
python3 "$java/test_job_packet.py"
python3 "$active/test_pelican.py"
python3 "$active/test_art.py"
python3 "$active/test_meter.py"
python3 "$active/test_dialogue.py"
python3 core/engine/python/test_inference.py
python3 projects/discovery/test_discovery.py
python3 "$active/test_production.py"
python3 "$active/test_press_history.py"
python3 "$active/test_serial_review.py"
python3 "$pelican/test_roundtable.py"
python3 "$pelican/test_jury.py"
python3 "$pelican/test_jury_card.py"
python3 "$pelican/test_access.py"
python3 "$active/test_replay.py"
python3 "$active/test_panel.py"
python3 "$active/test_gallery.py"
python3 loops/test_run_review.py
python3 loops/test_run_html.py
python3 loops/test_plugin_review.py
python3 loops/test_review_contract.py
python3 "$java/runs/test_java_runs.py"
python3 "$java/runs/test_sweeps.py"
python3 "$pelican/runs/test_pelican_runs.py"
if [[ $# -eq 1 ]]; then
    python3 "$java/runs/check_history.py"
fi
python3 jobs/test_formats.py Submission.test_readiness_is_published_only_after_the_entire_submission_is_accepted
cargo build --locked --offline --manifest-path core/engine/Cargo.toml --release -p itl
cargo test --locked --offline --manifest-path core/engine/Cargo.toml -p itl --test adoption -- --exact \
    failed_file_dependencies_require_an_explicit_checked_successor equal_cost_starts_avoid_a_changed_retained_input | tee "$scratch/adoption.log"
grep -q 'test result: ok. 2 passed' "$scratch/adoption.log"
cargo test --locked --offline --manifest-path core/engine/Cargo.toml -p itl-engine --test consequences -- --exact \
    tied_splits_match_every_subset_even_when_changing_one_forces_another | tee "$scratch/solver.log"
grep -q 'test result: ok. 1 passed' "$scratch/solver.log"
# Use just the distributed client in an empty folder for the second application.
itl python "$scratch"
cp "$active/studio.py" "$scratch"
mkdir -p "$scratch/$pelican/runs"
cp projects/run_review.py "$scratch/loops/"
cp projects/pelican-swarm-benchmark/runs/pelican_runs.py "$scratch/$pelican/runs/"
cp -R "$pelican/runs/cover-only" "$pelican/runs/cover-and-title" "$scratch/$pelican/runs/"
(cd "$scratch" && python3 - <<'PY'
from pathlib import Path
import sys
from studio import rehearse
sys.path.insert(0, "loops/pelican-swarm-benchmark/runs")
from pelican_runs import check_rehearsals
cover, title = check_rehearsals(Path.cwd(), rehearse)
if (cover["reconsider"] != ["cover", "book"] or len(cover["reuse"]) != 12 or
        title["reconsider"] != ["cover", "spread-01", "spread-12", "book"] or len(title["reuse"]) != 10):
    raise SystemExit("unexpected Pelican reuse")
print("Pelican · verified both alternate covers with the distributed client")
PY
)
python3 core/engine/tools/recorder_probe.py --binary "$CARGO_TARGET_DIR/release/itl"
