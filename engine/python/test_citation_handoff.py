"""The draft sees the registered rows and retry, never the held-out review."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from citation_handoff import check, digest, encode, prepare, request, resume


def text(data):
    return encode(data).decode()


def evidence():
    case = "study"
    plan = dict(schema="project-review-plan/v1", url="example", revisions=["a", "b"])
    claim = dict(id="one", expected=dict(parent=1, fix=2), control=None, role="Intent",
                 statement="value changed", domain="sample", basis="measurement", falsifier="equal values")
    plan.update(claims=[claim, dict(id="unknown")])
    later = dict(plan, scheduleCoverage="longer")
    def rows(job):
        sides = {k: dict(observed=v, outcome="matched", receipt=f"runs/{job}/observations.json")
                 for k, v in claim["expected"].items()}
        return [dict(claim, sides=sides, verdict="established"),
                dict(id="unknown", firstOperation=job, verdict="open")]
    samples = [dict(id="one", side=k, prediction="matched", outcome=v) for k, v in claim["expected"].items()]
    observations = text(dict(schema="public-observations/v1", deployments=dict(pins=dict(observations=samples))))
    first = dict(id="first", case=case, outputs=["study/runs"])
    retry = dict(first, id="retry", supersedes="first")

    def receipt(job):
        outputs = [dict(path=f"study/runs/{job['id']}/observations.json", bytes=len(observations),
                        sha256=digest(observations.encode()))]
        return text(dict(schema="itl-job-result/v2", status="passed", fulfillment=dict(state="fulfilled"),
                         outputs=outputs, id=job["id"], job=dict(sha256=request(job), spec=job)))
    attempts = [dict(job=j["id"], receiptSha256=digest(receipt(j).encode())) for j in (first, retry)]
    old = dict(schema="project-pr-review/v1", url=plan["url"], revisions=plan["revisions"],
               planSha256=digest(encode(plan)), attempts=attempts[:1], qualifiedQuestions=rows("first"))
    before = dict(schema="itl-before-return/v1", case=case, review=text(old), plan=text(plan),
                  nextPlan=text(later), request=text(retry), firstRequest=text(first),
                  observations=observations, receipt=receipt(first))
    response = dict(schema="itl-worker-return/v1", receipt=receipt(retry), observations=observations)
    final = dict(old, attempts=attempts, planSha256=digest(encode(later)), qualifiedQuestions=rows("retry"))
    return before, response, final


class CitationHandoff(unittest.TestCase):
    def test_the_held_out_answer_only_checks_the_draft(self):
        before, response, final = evidence()
        ticket = prepare(encode(before))
        draft = resume(ticket, encode(response))
        result = check(encode(before), encode(response), encode(final), draft)
        self.assertEqual(result["matched"], ["one"])
        self.assertEqual(result["changedOperation"], ["unknown"])
        final["qualifiedQuestions"][0]["sides"]["fix"]["observed"] = 2.0
        with self.assertRaisesRegex(ValueError, "held-out"):
            check(encode(before), encode(response), encode(final), draft)
        with self.assertRaisesRegex(ValueError, "draft"):
            check(encode(before), encode(response), encode(final), draft + b" ")

    def test_changed_registration_or_earlier_question_prevents_handoff(self):
        before, _, _ = evidence()
        for key, field in [("nextPlan", "claims"), ("review", "qualifiedQuestions")]:
            part = json.loads(before[key])
            part[field][0]["expected"]["parent"] = True
            with self.assertRaisesRegex(ValueError, "registration|registered"):
                prepare(encode(dict(before, **{key: text(part)})))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            prepare(b'{"case":"first","case":"last"}')

    def test_rebinding_different_observations_does_not_restore_the_match(self):
        before, response, _ = evidence()
        ticket = prepare(encode(before))
        record = json.loads(response["receipt"])
        raw = response["observations"] + " "
        with self.assertRaisesRegex(ValueError, "bind"):
            resume(ticket, encode(dict(response, observations=raw)))
        record["outputs"][0].update(bytes=len(raw), sha256=digest(raw.encode()))
        with self.assertRaisesRegex(ValueError, "different observation"):
            resume(ticket, encode(dict(response, observations=raw, receipt=text(record))))
        record["job"]["spec"]["supersedes"] = "other"
        record["job"]["sha256"] = request(record["job"]["spec"])
        with self.assertRaisesRegex(ValueError, "worker request"):
            resume(ticket, encode(dict(response, receipt=text(record))))


if __name__ == "__main__":
    unittest.main()
