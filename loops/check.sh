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
python3 "$java/test_pool_trial.py"
python3 "$java/test_protection.py"
python3 "$java/test_job_packet.py"
python3 "$pelican/test_pelican.py"
python3 "$pelican/test_art.py"
python3 "$pelican/test_meter.py"
python3 "$pelican/test_dialogue.py"
python3 engine/python/test_inference.py
python3 loops/discovery/test_discovery.py
python3 "$pelican/test_production.py"
python3 "$pelican/test_press_history.py"
python3 "$pelican/test_serial_review.py"
python3 "$pelican/test_roundtable.py"
python3 "$pelican/test_jury.py"
python3 "$pelican/test_jury_card.py"
python3 "$pelican/test_access.py"
python3 "$pelican/test_replay.py"
python3 "$pelican/test_panel.py"
python3 "$pelican/test_gallery.py"
python3 loops/test_run_review.py
python3 loops/test_run_html.py
python3 "$java/runs/test_java_runs.py"
python3 "$java/runs/test_sweeps.py"
python3 "$pelican/runs/test_pelican_runs.py"
if [[ $# -eq 1 ]]; then
    python3 "$java/runs/check_history.py"
fi
python3 llm-dlc/tools/test_proof_line.py Admission.test_generation_share_follows_the_pinned_repository_across_case_moves \
    Admission.test_polling_a_held_queue_does_not_move_the_generation_watermark
python3 jobs/test_formats.py Submission.test_readiness_is_published_only_after_the_entire_submission_is_accepted
cargo build --locked --offline --manifest-path engine/Cargo.toml --release -p itl
cargo test --locked --offline --manifest-path engine/Cargo.toml -p itl --test adoption -- --exact \
    failed_file_dependencies_require_an_explicit_checked_successor equal_cost_starts_avoid_a_changed_retained_input | tee "$scratch/adoption.log"
grep -q 'test result: ok. 2 passed' "$scratch/adoption.log"
cargo test --locked --offline --manifest-path engine/Cargo.toml -p itl-engine --test consequences -- --exact \
    tied_splits_match_every_subset_even_when_changing_one_forces_another | tee "$scratch/solver.log"
grep -q 'test result: ok. 1 passed' "$scratch/solver.log"
# Use just the distributed client in an empty folder for the second application.
itl python "$scratch"
cp "$pelican/studio.py" "$scratch"
mkdir -p "$scratch/$pelican/runs"
cp loops/run_review.py "$scratch/loops/"
cp "$pelican/runs/pelican_runs.py" "$scratch/$pelican/runs/"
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
# Build the optional reader in scratch so testing cannot change auto-detection.
cargo build --offline --locked --release --manifest-path engine/Cargo.toml -p itl-bridge
for mode in python rust; do
    PYTHONPATH=llm-dlc/tools ITL_ENGINE="$mode" python3 -m unittest \
        test_loop_inventory.RunnerInventory.test_clock_and_reservation_contracts_share_scope_and_keep_exact_identities \
        test_loop_exchange.SignedProgress.test_typed_canonical_boundaries_reject_ambiguous_or_deep_values \
        test_loop_exchange.SignedProgress.test_witness_rejects_129_containers_before_admission_on_both_readers
    if [[ $# -eq 1 ]]; then
        ITL_ENGINE="$mode" python3 "$java/compare_policy.py"
    fi
done
python3 engine/tools/recorder_probe.py --binary "$CARGO_TARGET_DIR/release/itl"
