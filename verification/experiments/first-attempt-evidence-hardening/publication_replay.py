"""Redeliver the sealed reviews through private canonical writers and read the selected Git blobs."""
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'llm-dlc/tools'))
import case_helpers
from commit_writer import Authority, LINE
from project_consumer import require
from project_evidence import JobOutput, digest, load
from project_pr import folder, run_name
import project_review

fixture = case_helpers.load(HERE.parent / 'pr-first-attempt-evidence/writer_replay.py')
GUAVA = 'commission05-certificate'
PRIVATE = 'commission05-scalar-control'


def selected_cases():
    rows = load(HERE / 'round-one.json')['cases']
    original = {r['position']: Path(r['review']['review']).parent for r in rows}
    # Collections' later position is held. Its first publication already has a sealed two-delivery receipt.
    return [original['jsoup-2615'], original['codec-434'].with_name('commission05-roundtrip'),
            original['guava-8850'].with_name(GUAVA)]


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()


def scalar_fixture(positive):
    """Only the private writer's initial tree receives these bytes. Preserve every outer binding except changed outputs."""
    plan = load(ROOT / positive / 'plan.json')
    rule, = plan['firstEvidence']['rules']
    binding = rule['collector']
    reader = JobOutput(ROOT, binding['job'])
    raw = reader.output(binding['output'])
    require(digest(raw) == binding['outputSha256'] and digest(reader.raw) == binding['receiptSha256'], 'wrong original certificate')
    original_hashes = {binding['output']: digest(raw), str(reader.directory / 'result.json'): digest(reader.raw)}
    measurement = json.loads(raw)
    methods = measurement['originals']['fix']['result']['methodEvidence']
    target, = [i for i, m in enumerate(methods) if m['method'] == rule['method']]
    scalar, = [m for m in methods if m['method'].endswith('.indexOf:([IIII)I')]
    methods[target] = scalar
    changed = encoded(measurement)
    receipt = reader.receipt
    output, = [v for v in receipt['outputs'] if v['path'] == binding['output']]
    output.update(bytes=len(changed), sha256=digest(changed))
    altered_receipt = encoded(receipt)
    binding.update(outputSha256=digest(changed), receiptSha256=digest(altered_receipt))
    pair = load(ROOT / positive / 'comparison.json')
    pair.update(assessment=PRIVATE, previousReport=str(positive / 'review.md'))
    pair['entry'] = run_name(pair)
    case = folder(pair)
    plan.update(assessment=PRIVATE)
    blobs = {case / 'comparison.json': encoded(pair), case / 'plan.json': encoded(plan),
             case / 'routing.json': (ROOT / positive / 'routing.json').read_bytes(),
             case / 'handoff.json': (ROOT / positive / 'handoff.json').read_bytes(),
             Path(binding['output']): changed, reader.directory / 'result.json': altered_receipt}
    details = {'registered': rule['method'], 'substituted': scalar, 'originals': original_hashes,
               'privateCollector': digest(altered_receipt), 'privateOutput': digest(changed)}
    return case, blobs, details


def activity(authority):
    head = authority.ref(LINE)
    state = ROOT / 'verification/.state'
    attempts = sorted(str(p.relative_to(state)) for p in (state / 'attempts').glob('**/attempt.json'))
    return {'jobsTree': authority.call('rev-parse', head + ':verification/jobs').decode().strip(),
            'resultsTree': authority.call('rev-parse', head + ':verification/results').decode().strip(),
            'attempts': attempts, 'startJournal': sorted((str(p.relative_to(ROOT)), digest(p.read_bytes())) for p in
                    (state / 'job-times.jsonl', ROOT / '.jj/repo/verification-job-times.jsonl') if p.is_file())}


def read_case(authority, case, evidence):
    with authority.ledger() as ledger:
        selected = ledger.selected('review/' + str(case))
        command = ledger.command(selected['command'])
    accepted = command['answer']
    require(command['state'] == 'completed' and selected['generation'] == accepted['generation'], 'no accepted generation')
    git = lambda name: authority.call('cat-file', 'blob', f"{accepted['revision']}:{case}/{name}")
    raw, page = git('review.json'), git('review.md')
    report = json.loads(raw)
    require(report['assessment'] == case.name and report['state'] == 'reported' and
            page == project_review.render(report, case).encode() and digest(git('plan.json')) == report['planSha256']
            and all(accepted['files'][name] == digest(git(name)) for name in ('review.json', 'review.md')),
            'separate Git reader saw inconsistent grades, files or plan')
    grades = {q['id']: q['verdict'] for q in report['qualifiedQuestions']}
    fact = {'case': str(case), 'command': selected['command'], 'generation': selected['generation'],
            'inputSha256': accepted['input'], 'revision': accepted['revision'], 'planSha256': report['planSha256'],
            'registrationSha256': accepted['registration'], 'receipts': {k: v['receipt'] for k, v in accepted['receipts'].items()},
            'reviewJson': digest(raw), 'reviewMarkdown': digest(page), 'primaryOutcome': report['primaryOutcome']}
    if case.name in (GUAVA, PRIVATE):
        row, = report['firstEvidence']['results']
        details = row['certificateDetails']
        require(len(details['witnesses']) == 2 and len(fact['receipts']) >= 3, 'missing original assurance or bounded witnesses')
        fields = [row['profile'], *[w['receiptSha256'] for w in details['witnesses']]]
        for side, method in details['methods'].items():
            fields.extend([method['method'], method['classSha256'], row['sides'][side]['domain'], *row['sides'][side]['assumptions']])
        for w in details['witnesses']:
            require(w['receiptSha256'] == fact['receipts'][w['job']] and all(v in page.decode() for v in
                    [*w['callerClasses'].values(), *[line for s in w['observed'].values() for line in s.splitlines()]]), 'missing bounded caller readback')
        require(all(s in page.decode() for s in fields) and row['sides']['parent']['status'] == 'checked'
                and row['sides']['parent']['property'] is False, 'incomplete method evidence in public formats')
        if case.name == PRIVATE:
            stop = row['sides']['fix']['firstOperation']
            require(grades[row['claim']] == 'open' and row['sides']['fix']['status'] == 'incomplete' and 'fix' not in details['methods']
                    and 'checked loop differs' in stop and stop in page.decode(), 'scalar evidence received the array certificate')
        else:
            require(grades[row['claim']] == 'established' and row['sides']['fix']['status'] == 'checked'
                    and row['sides']['fix']['property'] is True and 'fix' in details['methods'], 'original array certificate did not qualify')
        fact.update(grade=grades[row['claim']], sides=row['sides'], checkedMethods=details['methods'], witnessJobs=[w['job'] for w in details['witnesses']])
    else:
        sealed = json.loads(authority.call('cat-file', 'blob', f'{evidence}:{case}/review.json'))
        expected = {q['id']: (q['verdict'], q['sides']) for q in sealed['qualifiedQuestions']}
        actual = {q['id']: (q['verdict'], q['sides']) for q in report['qualifiedQuestions']}
        require(expected == actual and sealed['primaryOutcome'] == report['primaryOutcome'], f'{case.name} differs from sealed grades: ' + ', '.join(q for q in expected if expected[q] != actual.get(q))[:350])
        fact.update(qualifiedQuestions=len(grades), sealedReviewSha256=digest(authority.call('cat-file', 'blob', f'{evidence}:{case}/review.json')))
    return fact


def step(mode, cases):
    authority = Authority(ROOT)
    if mode == 'deliver':
        for case in cases:
            pair = load(ROOT / case / 'comparison.json')
            project_review.publish(ROOT, pair, {'jobs': []})
        return authority.ref(LINE)
    if mode == 'activity':
        return activity(authority)
    return [read_case(authority, case, os.environ['VERIFY_SOURCE_COMMIT']) for case in cases]


def replay(scope, cases, blobs):
    work, env, published = fixture.install(scope, cases, input_blobs=blobs, extra_paths=[HERE.relative_to(ROOT)])
    env.update(VERIFY_REPO_STORE=str(work / '.jj/repo'), VERIFY_RUNNER_ROOT=str(work))
    def invoke(mode):
        return json.loads(fixture.command(work, env, [sys.executable, str(Path(__file__).relative_to(ROOT)),
                                                      '--step', mode, *(str(c) for c in cases)]))
    before = invoke('activity')
    first = invoke('deliver')
    rows = invoke('read')
    after_first = invoke('activity')
    again = invoke('deliver')
    require(invoke('read') == rows and first == again and before == after_first == invoke('activity'),
            'redelivery changed selected evidence, submissions or starts')
    return {'publishedBaseline': published, 'settled': first, 'afterRedelivery': again, 'cases': rows,
            'jobActivityBeforeAndAfterBothDeliveries': before, 'deliveries': 2, 'newProofJobs': 0, 'newProofStarts': 0}


if __name__ == '__main__':
    if sys.argv[1:2] == ['--step']:
        print(json.dumps(step(sys.argv[2], [Path(c) for c in sys.argv[3:]])))
    else:
        cases = selected_cases()
        private_case, overrides, control = scalar_fixture(cases[-1])
        with tempfile.TemporaryDirectory(prefix='commission05-positive-') as a:
            positive = replay(Path(a), cases, {})
        with tempfile.TemporaryDirectory(prefix='commission05-scalar-') as b:
            negative = replay(Path(b), [private_case], overrides)
        authentic = positive['cases'][-1]
        require(authentic['reviewJson'] == digest((ROOT / cases[-1] / 'review.json').read_bytes()) and
                authentic['reviewMarkdown'] == digest((ROOT / cases[-1] / 'review.md').read_bytes()),
                'the public Guava successor differs from the canonical Git generation')
        require(all(digest((ROOT / path).read_bytes()) == sha for path, sha in control['originals'].items()), 'original Guava evidence changed')
        receipt = {'schema': 'hardening-publication-replay/v1', 'job': os.environ['VERIFY_JOB_ID'],
                   'source': os.environ['VERIFY_SOURCE_COMMIT'], 'authentic': positive, 'privateSuccessor': negative,
                   'scalarControl': control, 'newGuavaProofSubmissions': 0, 'newGuavaProofStarts': 0}
        (HERE / 'publication-replay.json').write_bytes(encoded(receipt))
        print('Authentic and private generations verified from Git twice. No new proof jobs or starts.')
