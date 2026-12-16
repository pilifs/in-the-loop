"""Whole, pinned question forks through the ordinary script adapter. No worker or dispatch."""
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "llm-dlc/tools"))
from loop import offline  # noqa: E402
from loop_review import digest, encode, native, proposal, review_reference, scope_forks  # noqa: E402


def timed(call, count):
    elapsed = []
    for _ in range(count):
        start = perf_counter_ns()
        result = call()
        elapsed.append((perf_counter_ns() - start) / 1e6)
    return result, round(median(elapsed), 3)


def run():
    ref = review_reference
    source = ref._example("tika-review.ref")
    basis = ref._december(source)
    sys.addaudithook(offline)
    started = perf_counter_ns()
    raw = ref.restore(source, basis, ref.JOURNAL)
    review = proposal.verify(raw, expected=ref.JOURNAL, fingerprint=ref.WITNESS, selected=2)
    if not review.summary["complete"] or not review.summary["ok"]:
        raise ValueError("incomplete or failed signed parent")
    trials = scope_forks.Trials(review.cases[0][1])
    startup = (perf_counter_ns() - started) / 1e6
    study = trials.study
    if native.library() and not trials.selected:
        raise ValueError("the reference history did not use the native budget index")
    keys = list(study.start["choices"]["original"]["changed"])
    questions = study.start["questions"]
    edits = [[key] for key in keys]
    sweep, latency = timed(lambda: study.ordered.sweep(edits, questions), 21)
    if sweep != [trials.index["users"][key] for key in keys]:
        raise ValueError("forward sweep differs from reverse paths")
    print("engine", "rust" if native.library() else "python", "parent_ms", round(startup, 3),
          "jobs", len(study.history["jobs"]), "nodes", len(study.ordered.keys),
          "linked", len(questions), "total", study.start["questionsTotal"])
    print("single_edits", len(edits), "sweep_ms", latency, "links", sum(map(len, sweep)),
          "sha256", digest(encode(sweep)))

    # Keep the 32nd-request full audit enabled. Compare every timed reply
    # with the audited result, excluding only the audit's optional digest.
    for name, target in (("Tika", [460, 461, 462, 463, 464]), ("Hop", None)):
        request = dict(target=target) if target else dict(reopen=["apache/hop#9538"])
        request.update(minimize="questions")
        audited = trials.request(dict(request, audit=True))
        pin = audited.pop("fullReportSha256")
        expected = encode(audited)

        def check():
            result = trials.request(request)
            if result.pop("fullReportSha256") not in (None, pin) or encode(result) != expected:
                raise ValueError("incremental result differs from full replay")

        _, ms = timed(check, 21)
        print(name, "median_ms", ms, "exact", audited["exact"], "full_sha256", pin)


if __name__ == "__main__":
    run()
