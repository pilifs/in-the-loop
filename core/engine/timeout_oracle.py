"""Run the checkout's StepProgress on synthetic polling histories for the Rust example."""
import json
from pathlib import Path
import sys

CHECKOUT = Path(__file__).resolve().parents[1]
if CHECKOUT.name == "core" and not (CHECKOUT / "build/checks").is_dir() and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path.insert(0, str(CHECKOUT / "jobs"))
from pipeline import StepProgress  # noqa: E402


def histories():
    # Output and CPU activity from verification/test_pipeline.py.
    yield (1, 12, 2), [(t, 0, min(t, 8)) for t in range(11)]
    yield (1, 8, 2), [(t, t, 0) for t in [*range(9), 8.01]]
    # At the CPU threshold, just above it, unavailable CPU, log shrinkage.
    yield (1, 12, 2), [(2, 0, 4), (4, 0.02, 4)]
    yield (1, 12, 2), [(2, 0, 4), (4, 0.021, 4), (6, None, 4), (8, 0, 3), (10, 0, 3)]
    # The sampling interval is capped at 30 seconds even for longer windows.
    yield (1, 200, 90), [(t, 0, 0) for t in (1, 2, 31, 32, 62, 92)]
    yield (1, 2, 2), [(3, 0, 0)]
    # Sweep CPU and log update periods independently of the polling window.
    for period in (1, 3, 7, 31):
        readings = [(tick / 4, tick // period, (tick // (period + 1)) * 40)
                    for tick in range(130)]
        for window in (0.125, 0.25, 0.375, 0.5, 1, 2, 4, 8):
            yield (0.5, 32, window), readings


def oracle(limits, readings):
    policy = StepProgress(*limits)
    rows = []
    for elapsed, cpu, size in readings:
        observation = None

        def sample():
            nonlocal observation
            # Capture the policy before the requested observation is available.
            offset = len(rows)
            rows.append((elapsed, None, offset, None, policy.overran, policy.checked, policy.progress))
            observation = (offset, cpu, size)
            return cpu, size

        stop = policy.stop(elapsed, sample)
        rows.append((elapsed, observation, None, stop, policy.overran, policy.checked, policy.progress))
        if stop:
            return limits, rows
    raise ValueError("expected a terminal decision")


if __name__ == "__main__":
    json.dump([oracle(*case) for case in histories()], sys.stdout, allow_nan=False)
    print()
