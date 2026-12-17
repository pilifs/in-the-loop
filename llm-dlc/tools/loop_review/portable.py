"""Build a deterministic offline zipapp from an explicit set of trusted local files."""
import io
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from . import ROOT, meter, window_example

MODULES = ("__init__", "assessment", "admission", "gates", "admission_page", "admissions", "answer_v1", "audit_runner", "budget_forks", "bundle",
           "call_case", "capacity", "capacity_cli",
           "capacity_calibration", "capacity_fork", "capacity_page", "capacity_simulation", "claims", "claims_page",
           "combination", "conditional", "contrast", "corpus", "consequences", "consequences_page", "finite_exchange", "finite_forks", "finite_match",
           "finite_paths", "finite_worker", "finite_answer", "optional_audit", "controls", "controls_v1", "control_cases",
           "control_focus", "control_source", "controls_page", "finite_calls", "finite_calls_v1", "finite_v1", "delivery", "downstream",
           "demo", "dependencies", "document", "native", "edits", "engine", "files", "fork_page", "impact", "implementation", "journal", "jvm_comparison", "jvm_replay", "lineage", "merkle", "meter", "meter_page", "observation", "occupancy", "outbox", "page",
           "path_graph", "paths", "paths_page", "phase_replay", "prepared_test", "proof_fork", "question_scope", "review_reference", "scope_exchange", "scope_forks", "scope_minimum", "scope_page",
           "precision", "precision_page", "scope_review", "scope_review_page",
           "progress", "projection", "stalls", "stall_fit", "stall_transfer", "proposal", "recheck", "repair", "reservations", "selection", "series", "session_case", "session_page", "session_replay", "session_worker", "sessions",
           "rules", "time_v1", "timing", "tour", "tour_page", "turn_journal", "turn_page", "turn_protocol", "turns", "window", "window_example", "window_page",
           "witness", "worker_cli", "worker_page", "worker_simulation", "workers")


def reader(runner_time=None, timeout_policy=None):
    tools = ROOT / "llm-dlc/tools"
    inputs = {"__main__.py": tools / "loop.py", "inbox_policy.py": tools / "inbox_policy.py",
              "scheduling.py": ROOT / "jobs/scheduling.py",
              "loop_review/verification_layout.py": ROOT / "verification/layout.py",
              "runner_time.py": runner_time or ROOT / "jobs/runner_time.py",
              "runner_capacity.py": ROOT / "jobs/runner_capacity.py",
              "worker_slots.py": ROOT / "jobs/worker_slots.py",
              "handover_policy.py": tools / "handover_policy.py",
              "timeout_policy.py": timeout_policy or ROOT / "jobs/timeout_policy.py", "LICENSE": ROOT / "LICENSE",
              "LICENSE-CC-BY-4.0": ROOT / "LICENSE-CC-BY-4.0"}
    for name in MODULES:
        path = f"loop_review/{name}.py"
        inputs[path] = tools / path
    for name in ("turns.loop", "stall-preview.json", "tika-review.ref", "tika-test.loop", "hop-review.ref", "hop-test.loop",
                 "tika-detector-test.loop", "tika-prepared.json", "tika-control.json", "tika-control.loop"):
        path = "loop_review/examples/" + name
        inputs[path] = tools / path
    for name in ("correction", "partial", "complete"):
        path = f"loop_review/examples/repair/{name}.loop"
        inputs[path] = tools / path
    content = {name: path.read_bytes() for name, path in inputs.items()}
    content["loop_review/" + window_example.NAME] = window_example.raw()
    content.update(("loop_review/data/" + name, raw) for name, raw in meter.inputs())
    return archive(content)


def archive(inputs):
    out = io.BytesIO()
    with ZipFile(out, "w") as target:
        for name, raw in sorted(inputs.items()):
            target.writestr(ZipInfo(name), raw, compress_type=ZIP_DEFLATED)
    return out.getvalue()
