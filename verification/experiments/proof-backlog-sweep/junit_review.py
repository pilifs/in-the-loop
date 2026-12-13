"""Publish the retained #6046 comparison with its original supplemental runtime receipt.

The frozen plan records just the key at route.runtimeReceipt. Resolve it from the
earlier publication of the same pair, without changing the executed plan digest.
"""
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'llm-dlc/tools'))
import project_review as review
import project_environment
import review_preparation as prep
from project_evidence import JobOutput, digest, job_setup, load, write

JOB = '20261213-144200-backlog-13-retained-6046-a3df75f6'
RECEIPT = '9f89d4699a98b4fe946331ed65a0a60a373a82e3b27a7ce724be910f809ea461'


def runtime(case, plan, pair):
    extra = load(case.parents[1] / 'plan.json')['route']['runtimeReceipt']
    key = plan['route']['runtimeReceipt']
    if key != extra['key'] or key != plan['registeredResolution']['key']:
        raise ValueError('different supplemental runtime')
    source = JobOutput(ROOT, extra['job'])
    data = source.output(extra['receipt'])
    receipt = json.loads(data)
    subject = receipt['operation']['describes']
    if (digest(data) != extra['sha256'] or job_setup.shows_ready(receipt, key, 'builds')
            or subject['revisions'] != plan['revisions'] or subject['case'] != pair['setup']['case']
            or receipt['resolvedBy']['job'] != extra['job']):
        raise ValueError('the caller runtime does not qualify this pair')
    projection = dict(extra, jobReceiptSha256=digest(source.raw), case=subject['case'],
                      revisions=subject['revisions'], level=receipt['level'], state=receipt['state'],
                      lock=receipt['lock'], outputs=receipt['offline']['outputs'])
    if projection != load(case.parents[1] / 'runtime-setup.json'):
        raise ValueError('the original runtime evidence changed')
    return projection


def publish():
    case, = ROOT.glob('verification/projects/junit-team/junit-framework/6046/*/assessments/backlog-13-v1')
    pair = load(case / 'comparison.json')
    rel = review.folder(pair)
    source = JobOutput(ROOT, JOB)
    if digest(source.raw) != RECEIPT or rel != case.relative_to(ROOT):
        raise ValueError('unexpected job or comparison')
    view = {'jobs': [dict(id=JOB, case=source.receipt['job']['spec']['case'], state='collected',
                          result=dict(where='collected', status=source.receipt['status']))]}
    with review.publication_lock(ROOT, pair), tempfile.TemporaryDirectory() as work:
        frozen = prep.freeze(ROOT, pair, view, Path(work) / 'input')
        record = load(frozen / 'input.json')
        tree = frozen / 'tree'
        stage = Path(work) / 'candidate'
        stage.mkdir()
        folder = prep.localize(tree, stage, rel, directory=True)
        with prep.reading(stage, tree, ROOT):
            plan = review.registered_plan(folder, pair)
            handoff = load(folder / 'handoff.json')
            result = review.collect(stage, pair, record['view'])
            if (result['state'] != 'reported' or result['metrics']['sideConclusions'] != {'finite original JVM': 6}
                    or [a.get('receiptSha256') for a in result['attempts']] != [RECEIPT]):
                raise ValueError('expected the collected two-sided q5, q3 and q6 delivery')
            extra = runtime(case, plan, pair)
            write(folder / 'runtime-setup.json', extra)
            write(folder / 'original-deployment.json', review.ordered_inputs(stage, pair, plan, handoff))
            result.update(planSha256=record['plan'], assessment=pair['assessment'],
                          previousAssessment=review.relative(stage / pair['previousReport'], folder),
                          runtimeSetup=dict(key=extra['key'], record='runtime-setup.json'),
                          originalDeployment='original-deployment.json',
                          evidenceNotes=dict(path='evidence-notes.md', sha256=prep.sha(folder / 'evidence-notes.md')),
                          environmentAdmission=project_environment.admission(stage, pair, plan, handoff),
                          limitation=plan['limitations'][0])
            result.update(review.project_assessment.live_summary(result, review.project_routing.checked(folder, pair)))
            result['findings'] = review.review_findings.findings(result)
            write(folder / 'review.json', result)
            review.atomic_text(folder / 'review.md', review.render(result, rel))
            prep.validate_members(folder, result)
        members = {name: prep.sha(folder / name) for name in
                   ('review.json', 'review.md', 'runtime-setup.json', 'original-deployment.json')}
        prep.install(ROOT, pair, stage, dict(assessment=pair['assessment'], planSha256=record['plan'],
                                            registration=record['registration'], files=members))
        print(result['state'], result['primaryOutcome'], result['metrics']['sideConclusions'])


if __name__ == '__main__':
    publish()
