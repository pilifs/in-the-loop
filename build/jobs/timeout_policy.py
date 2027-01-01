"""Runner time decisions. Only the caller reads a clock, samples the worker or sends a signal."""
import math
import re

DEFAULT_MULTIPLIER = 4
DEFAULT_FLOOR = 300
DEFAULT_WARNING = 2
JOURNAL = "step-timeout/v1"


def parse_seconds(value):
    """'90s', '10m', '1h30m' or a number of seconds."""
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return float(text)
    parts = re.findall(r"(\d+(?:\.\d+)?)\s*([hms])", text)
    if not parts or re.sub(r"\s", "", text) != "".join(n + u for n, u in parts):
        raise ValueError(f"not a duration: {value!r} (use 90s, 10m, 1h30m, ...)")
    return sum(float(n) * {"h": 3600, "m": 60, "s": 1}[u] for n, u in parts)


def job_limit(duration, resources, ceiling, *, multiplier=DEFAULT_MULTIPLIER, floor=DEFAULT_FLOOR):
    requested = parse_seconds(resources["timeout"]) if "timeout" in resources else max(multiplier * duration, floor)
    return min(requested, ceiling)


def step_limit(limit, spec):
    return min(parse_seconds(spec["timeout"]), limit) if spec.get("timeout") else limit


def warn(ratio, threshold=DEFAULT_WARNING):
    """The receipt keeps the runner's rounded ratio (None when unavailable)."""
    return ratio is not None and ratio > threshold


class StepProgress:
    """A monotone clock input can request a sample, allow work to continue, or stop it.

    Polls between samples have no effect. Keep the time of the last poll as well as each
    observation, so a reader can check the terminal decision even on a short step.
    """
    def __init__(self, timeout, ceiling, stall_window):
        self.timeout, self.ceiling, self.stall_window = timeout, ceiling, stall_window
        self.progress = None
        self.checked = 0.0
        self.last_poll = None
        self.samples = []
        self.overran = False
        self.truncated = False

    def poll(self, elapsed):
        self.last_poll = elapsed
        if elapsed > self.ceiling:
            return "ceiling"
        if elapsed <= self.timeout:
            return None
        self.overran = True
        if self.progress is not None and elapsed - self.checked < min(self.stall_window, 30):
            return None
        self.checked = elapsed
        return "sample"

    def observe(self, cpu, size):
        elapsed = self.checked
        # Bound the diagnostic even on machines with a very short sampling interval.
        if len(self.samples) < 512:
            self.samples.append([elapsed, cpu, size])
        else:
            self.truncated = True
        if self.progress is not None:
            prior_cpu, prior_size, when = self.progress
            if cpu is not None and cpu - prior_cpu <= 0.01 * (elapsed - when) and size == prior_size:
                return "stalled" if elapsed - when >= self.stall_window else None
        self.progress = (cpu or 0, size, elapsed)
        return None

    def stop(self, elapsed, sample):
        request = self.poll(elapsed)
        return self.observe(*sample()) if request == "sample" else request

    def journal(self):
        return {"schema": JOURNAL, "samples": [row.copy() for row in self.samples],
                "lastPoll": self.last_poll, "truncated": self.truncated}


def _seconds(value):
    if type(value) is int:
        return 0 <= value <= 2 ** 53
    return type(value) is float and math.isfinite(value) and value >= 0


def replay(timeout, ceiling, stall_window, journal):
    """Replay a completed trace under its original limits. No fallback to a live sampler."""
    if (not _seconds(timeout) or not _seconds(stall_window)
            or not (_seconds(ceiling) or type(ceiling) is float and ceiling == math.inf)):
        raise ValueError("invalid timeout limits")
    if (not isinstance(journal, dict) or journal.get("schema") != JOURNAL
            or journal.get("truncated") is not False or "lastPoll" not in journal
            or not isinstance(journal.get("samples"), list) or len(journal["samples"]) > 512):
        raise ValueError("unsupported or incomplete timeout journal")
    last = journal["lastPoll"]
    if last is not None and not _seconds(last):
        raise ValueError("unexpected final poll")
    step = StepProgress(timeout, ceiling, stall_window)
    decision = None
    for row in journal["samples"]:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("unexpected timeout sample")
        elapsed, cpu, size = row
        if (not _seconds(elapsed) or elapsed < step.checked or decision
                or (cpu is not None and not _seconds(cpu)) or type(size) is not int or not 0 <= size < 2 ** 64
                or step.poll(elapsed) != "sample"):
            raise ValueError("unexpected timeout sample")
        decision = step.observe(cpu, size)
    if last != step.last_poll:
        if decision or last is None or last < step.checked:
            raise ValueError("unexpected final poll")
        decision = step.poll(last)
        if decision == "sample":
            raise ValueError("missing timeout sample")
    return {"stoppedFor": decision, "overranTimeout": step.overran}
