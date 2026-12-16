"""The complete entry point in a version 1 time-rule candidate archive."""
import hashlib
import json
from pathlib import Path
import sys


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _source(module):
    return _sha(module.__loader__.get_data(module.__file__))


def answer(q, questions_sha):
    import runner_time
    import timeout_policy as candidate

    steps = [candidate.step_limit(limit, {} if explicit is None else {"timeout": explicit})
             for limit, explicit in q["steps"]]
    calls = [runner_time.warning(candidate, *args) if kind == "warning" else runner_time.budget(candidate, *args)
             for kind, *args in q["calls"]]
    return dict(schema="factory-time-answers/v1", questionsSha256=questions_sha, calls=calls, steps=steps,
                code=dict(choices=_source(runner_time), rules=_source(candidate)))


if __name__ == "__main__":
    _, _, questions, _, out = sys.argv
    raw = Path(questions).read_bytes().removesuffix(b"\n")
    reply = answer(json.loads(raw), _sha(raw))
    Path(out).write_bytes(json.dumps(reply, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n")
