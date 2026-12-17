"""Bound, read-only reassessment of a v1 factory time comparison."""
import sys

from . import bundle, digest, encode, engine, files, native, projection, rules, timing

QUESTIONS = ("consistent", "in-scope", "covered", "settled", "preserved")


def interpretation(linked, signed):
    """Identify code interpreting normalized time evidence independently of the backend."""
    import loop_review

    modules = [loop_review, sys.modules[__name__], files, engine, native, projection, rules, rules.time_v1, timing]
    if signed:
        modules.append(bundle)
    if linked:
        import inbox_policy
        from . import delivery
        modules.extend([delivery, inbox_policy])
    return {m.__name__: files.source_digest(m) for m in modules}


def replay(history, receipt):
    """Use either a complete signed package or the original normalized history."""
    manifest = None
    if "body" in history:
        # Never accept projected fields alone in place of the signed import.
        _, evidence = bundle.inspect(history)
        manifest = evidence["manifestSha256"]
        history = history["history"]
    else:
        files.validate_history(history)
    sha = digest(encode(history))
    report = files.reproduce(receipt, history, sha)
    # Independently replay every policy decision through the scalar rule,
    # including a parent if this comparison inherits one.
    def scalar(policy, parent=None):
        return files.complete(history, engine.review(history, sha, policy), parent)

    parent = scalar(report["fork"]["policy"]) if report.get("fork") else None
    if encode(report) != encode(scalar(report["policy"], parent)):
        raise ValueError("time assessment differs from scalar policy replay")

    s = report["summary"]
    # The frozen comparator can call -0.0 and +0.0 equal while the
    # worker request commitments differ. Compare effective limits again
    # before crediting consistency, even when a warning is unavailable.
    mismatches = [r["id"] for r in report["rows"] if not r["planGap"] and not r["violations"]
                  and not rules.same_limit(r["evidence"]["timeout"], engine.limit(r["evidence"], engine.DEFAULT))]
    consistent = not s["violations"] and not mismatches
    allowed = report["policy"]["allow"]
    unexpected = any(r["open"] and "all" not in allowed and r["purpose"] not in allowed
                     for r in report["rows"])
    covered = (consistent and s["plans"] == s["warnings"] == s["assessed"] == s["total"]
               and not s["sourceGaps"])
    settled = covered and not s["open"]
    checks = {"consistent": consistent, "in-scope": consistent and not s["unexpected"] and not unexpected,
              "covered": covered, "settled": settled, "preserved": settled and s["preserved"] == s["total"]}
    return dict(schema="factory-time-assessment/v1", interpretation=interpretation("inbox" in history, manifest is not None),
                signedImportSha256=manifest, requestMismatches=mismatches,
                scope="recorded worker time requests and warnings at fixed admissions",
                receipt=files.receipt(report), checks=checks, executionAuthorized=False)


def check(history, receipt, *, expected=None, require=()):
    assessment = replay(history, receipt)
    raw = encode(assessment)
    if expected is not None and digest(raw) != expected:
        raise ValueError("time assessment differs from the selected interpretation or comparison")
    if isinstance(require, str):
        raise ValueError("supply a sequence of requirements")
    require = tuple(require)
    if any(name not in QUESTIONS for name in require):
        raise ValueError("unknown time assessment requirement")
    return assessment, tuple(name for name in require if not assessment["checks"][name])
