"""Check the sealed directed result against original collector outputs without resubmitting a case."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'llm-dlc/tools'))
from assessment_evidence import original_bytes
from project_consumer import SIDES, require
from project_evidence import JobOutput, digest, load
import rounds

FAMILY = 'first-attempt-evidence-hardening'
ROUND = Path('llm-dlc/loops/rounds') / FAMILY / '2'
SEAL = '9fac0c5f161508561d35ffa2c5ca1dfb833ad3f752e1036784485dc867a0fb42'


def codec(member):
    evidence = member['outcome']['evidence']
    case = Path(evidence['review']).parent
    def landed(name):
        return original_bytes(ROOT, evidence['commit'], case / name)
    raw = landed('review.json')
    require(digest(raw) == evidence['reviewSha256'], 'sealed Codec generation changed')
    report = json.loads(raw)
    handoff = json.loads(landed('collector-handoff.json'))
    first = json.loads(landed('first-attempt.json'))
    setup, = [r for r in load(HERE / 'setup-audit.json')['cases'] if r['case'] == member['position']]
    require(report['revisions'] == handoff['revisions'] == setup['revisions'] and
            digest(landed('plan.json')) == handoff['planSha256'] == report['planSha256'], 'different comparison or plan')
    jobs = []
    for item in handoff['jobs']:
        reader = JobOutput(ROOT, item['job'])
        receipt = reader.receipt
        require(digest(reader.raw) == item['receiptSha256'] and receipt['status'] == 'passed' and
                receipt['sourceCommit'] == item['sourceCommit'] and receipt['fulfillment']['state'] == 'fulfilled', 'different job receipt')
        jobs.append({k: item[k] for k in ('job', 'sourceCommit', 'collectorReceipt', 'receiptSha256', 'attempt', 'starts',
                                          'startedAt', 'finishedAt', 'totalWallSeconds', 'steps')})
    origin, paired, control = (JobOutput(ROOT, j['job']) for j in jobs)
    require(first['firstJob']['id'] == origin.receipt['id'], 'different first attempt')
    def attached(reader, name):
        return reader.output(str(case / 'runs' / reader.receipt['id'] / name))
    source = origin.receipt['sourceCommit']
    obs = json.loads(attached(origin, 'observations.json'))
    dep = obs['deployments']['pins']
    caller_sources = {name: digest(original_bytes(ROOT, source, case / 'public' / name)) for name in obs['inputs']}
    require(caller_sources == obs['inputs'] and digest(original_bytes(ROOT, source, case / 'public/comparison.json')) == obs['comparisonSha256']
            and digest(attached(origin, 'runtime.json')) == obs['runtimeSha256'], 'caller or deployed runtime changed')
    runtime = json.loads(attached(origin, 'runtime.json'))
    domain, = report['finiteDomains']
    inventory = {}
    setup_reader = JobOutput(ROOT, setup['taskJob'])
    for side, ready in setup['sides'].items():
        jars = json.loads(setup_reader.output(ready['inventory']['path']))['jars']
        original, = [j for j in jars if j['sha256'] == ready['classpath'][0]['sha256']]
        inventory[side] = original['members']
    public = {}
    for r in dep['observations']:
        key = r['side'], r['id']
        require(key not in public and r['prediction'] == 'matched', 'missing match or duplicate public call')
        public[key] = r['outcome']['return']
        classes = first['classDigests'][key[0]]
        require(dep['callerClasses'] == classes['classes'] and {n:v['sha256'] for n,v in r['classBindings'].items()} == classes['prepared'],
                'caller or loaded Codec class differs from the registration')
        side = setup['sides'][key[0]]
        for name, bound in r['classBindings'].items():
            if name != 'PublicCaller':
                require(bound['classpathEntry'] == side['classpath'][0]['file'] and runtime['sha256'][bound['classpathEntry']] == side['classpath'][0]['sha256']
                        and bound['sha256'] == inventory[key[0]][name.replace('.', '/') + '.class'], 'provider differs from the original inventory')
    readbacks = json.loads(attached(control, 'same-array-readbacks.json'))
    population = {}
    alphabet = '1023456789ABCDEF'
    for side in SIDES:
        tsv = attached(control, side + '-same-array.tsv')
        require(tsv.decode().splitlines() == public[side, 'RT.keys'].splitlines() and digest(tsv) == readbacks[side]['sha256'], 'different JVM transcript')
        rows = [r.split('\t') for r in tsv.decode().splitlines()]
        require([int(key) for key, _, _ in rows] == list(range(256)), 'missing or duplicate one-byte key')
        discrepancies = []
        for i, (_, spelling, actual) in enumerate(rows):
            expected = alphabet[i >> 4] + alphabet[i & 15]
            require(spelling == expected and int(actual) == (int(expected, 16) if side == 'parent' else i), 'different wire or readback')
            agrees = i == int(actual)
            require(public[side, f'RT.u{i:03}'] == str(agrees).lower() and
                    domain['sides'][side]['population'][i] == {'selector': str(i), 'property': agrees}, 'selector grade differs from its JVM readback')
            if not agrees:
                discrepancies.append(i)
        require(public[side, 'RT.3'] == '01/1' and public[side,'RT.1'] == ('10/16' if side == 'parent' else '10/1')
                and discrepancies == readbacks[side]['changedKeys'] and len(discrepancies) == (60 if side == 'parent' else 0), 'central observation or control changed')
        population[side] = {'count': len(rows), 'recovered': len(rows) - len(discrepancies), 'discrepantKeys': discrepancies,
                            'transcriptSha256': digest(tsv), 'configured01': public[side, 'RT.1'], 'standard01': public[side, 'RT.3']}
    grades = {q['id']: q['verdict'] for q in report['qualifiedQuestions']}
    require(len(public) == 526 and all(grades[k] == 'established' for k in ('RT.1', 'RT.3', 'RT.5', 'RT.keys')) and
            grades['RT.strict'] == 'open' and all(v['formalConclusion'] == 'open' for v in domain['strict'].values()), 'public coverage or strict status changed')
    checked = json.loads(attached(control, 'selector-coverage.json'))
    require(checked['authenticatedBefore'] == checked['authenticatedAfter'] and checked['originalsMatchAfterControls'] and
            checked['sourceJob'] == origin.receipt['id'] and checked['authenticatedBefore']['receiptSha256'] == digest(origin.raw), 'control used different originals')
    trials = {}
    for name, counts, grade, reason in [('intact', (256,256), 'established', None), ('empty', (0,0), 'open', 'missing selectors'),
                                       ('without-landing', (256,0), 'open', 'independent control'), ('duplicate-254', (256,256), 'open', 'duplicate observation for 254')]:
        trial = checked['cases'][name]
        result = trial['populationGrade']
        require(tuple(trial['selectors'][s] for s in SIDES) == counts and result['aggregate'] == trial['originalReceiptGrade']['aggregate'] == grade
                and (reason in result['firstOperation'] if reason else result['firstOperation'] is None), 'false population qualified or stopped for the wrong reason')
        trials[name] = {k: trial[k] for k in ('selectors', 'controls', 'outputSha256', 'privateReceiptSha256', 'populationGrade')}
    paired_record = json.loads(landed('paired-readback-receipt.json'))
    require(paired_record['job'] == paired.receipt['id'] and paired_record['receiptSha256'] == digest(paired.raw), 'paired collector mismatch')
    deliveries = json.loads(landed('publication-receipts.json'))['deliveries']
    require(len(deliveries) == 2 and all(d['jobCountBefore'] == d['jobCountAfter'] == d['startsBefore'] == d['startsAfter'] == 3 for d in deliveries), 'worker redelivery started work')
    return {'role': 'directed reassessment', 'independentCredit': 0, 'review': evidence, 'revisions': report['revisions'],
            'generation': member['outcome']['effective']['generation'], 'sessions': member['outcome']['effective']['runs'],
            'firstStop': json.loads(landed('first-registration-stop.json')), 'firstPlanCommit': first['generatedPlanCommit'],
            'effectivePlanSha256': report['planSha256'], 'jobs': jobs, 'callerSources': caller_sources,
            'originalClasses': first['classDigests'], 'setupReceipt': setup['readiness'], 'publicHistories': len(public),
            'population': population, 'controls': trials, 'strict': domain['strict'], 'functionalTarget': 'witnessed',
            'localRepeatSubmissions': 0, 'localRepeatStarts': 0}


def adjudicate():
    seal = load(ROOT / ROUND / 'results' / (SEAL + '.json'))
    declaration = rounds.declared(load(ROOT / ROUND / 'declaration.json'))
    require(rounds.seal_of(declaration, {m['slot']: m['outcome'] for m in seal['members']}) == SEAL == seal['sealSha256']
            and seal['planSha256'] == declaration['planSha256'], 'round seal changed')
    reported, = [m for m in seal['members'] if m['outcome']['state'] == 'reported']
    held, = seal['heldByPolicy']
    require(reported['position'] == 'codec-434' and held['slot'] == 'collections-701--commission05-view-traversal'
            and held['policy'] == 'provider-filter-stop' and held['stage'] == 'generate' and not seal['blockers'], 'dispositions changed')
    return {'schema': 'first-attempt-hardening-round-two/v1', 'seal': SEAL, 'declaration': seal['planSha256'], 'waited': seal['waited'],
            'costs': seal['costs'], 'codec': codec(reported),
            'collections': {'slot': held['slot'], 'state': held['state'], 'reason': held['why'], 'stage': held['stage'],
                            'effective': held['effective'], 'policy': 'VF-061', 'resume': None,
                            'decision': 'Work without this membership. Retain its round-one evidence and the original denominator.'},
            'independentGate': load(HERE / 'round-one.json')['independentGate']}


def check_closeout(directed):
    import project_review

    result = load(HERE / 'results.json')
    qa = result['publicationQA']
    for pin in [*result['evidence'], qa['collector'], qa['output']]:
        require(digest((ROOT / pin['path']).read_bytes()) == pin['sha256'], 'a final evidence handle changed')
    job = qa['job']
    dated = ROOT / 'verification/results' / job[:4] / job[4:6] / job[6:8] / job / 'result.json'
    location = None if dated.exists() else {'where': 'other-head', 'commit': qa['collectionCommit']}
    reader = JobOutput(ROOT, job, location)
    require(reader.raw == (ROOT / qa['collector']['path']).read_bytes() and reader.receipt['status'] == 'passed'
            and reader.receipt['fulfillment']['state'] == 'fulfilled' and reader.receipt['job']['spec']['purpose'] == 'test'
            and reader.output(qa['output']['path']) == (ROOT / qa['output']['path']).read_bytes(),
            'saved publication evidence differs from the fulfilled QA job')
    replay = load(ROOT / qa['output']['path'])
    require((replay['job'], replay['source']) == (job, reader.receipt['sourceCommit']), 'different QA revision')
    for delivery in (replay['authentic'], replay['privateSuccessor']):
        require(delivery['settled'] == delivery['afterRedelivery'] and delivery['deliveries'] == 2
                and delivery['newProofJobs'] == delivery['newProofStarts'] == 0, 'publication created proof work or changed generations')
    for publication in replay['authentic']['cases']:
        case = Path(publication['case'])
        raw, page = (ROOT / case / 'review.json').read_bytes(), (ROOT / case / 'review.md').read_bytes()
        require((digest(raw), digest(page)) == (publication['reviewJson'], publication['reviewMarkdown'])
                and project_review.render(json.loads(raw), case).encode() == page, 'published pair differs from the selected Git generation')
    authentic, = [c for c in replay['authentic']['cases'] if 'checkedMethods' in c]
    private, = replay['privateSuccessor']['cases']
    require(authentic['grade'] == 'established' and private['grade'] == 'open' and
            private['sides']['parent'] == authentic['sides']['parent'] and 'fix' not in private['checkedMethods']
            and 'checked loop differs' in private['sides']['fix']['firstOperation'], 'incorrect scalar or array grade')
    for path, sha in replay['scalarControl']['originals'].items():
        require(digest((ROOT / path).read_bytes()) == sha, 'original assurance evidence changed')
    first = load(HERE / 'round-one.json')
    by_case = {r['case']: r for r in result['cases']}
    live = [by_case[c['position']] for c in first['cases'] if c['arm'] != 'retained-certificate']
    require(len(by_case) == len(result['cases']) == 4 and len(live) == 3
            and sum(r['functional'] == 'witnessed' for r in live) == result['functionalGate']['liveComplete'] == 2
            and by_case['collections-701']['directedDisposition'] == directed['collections']['state'] == 'held-by-policy'
            and by_case['collections-701']['resume'] is None and result['functionalGate']['verdict'] == 'open'
            and result['independentGate'] == first['independentGate'] == directed['independentGate'], 'sealed denominator or gate differs')
    for original in first['cases']:
        row = by_case[original['position']]
        require(row['pins'] == original['originalRevisions'] and row['originalReview'] == original['review']
                and all(row['firstFunnel'][k] == original[k] for k in row.get('firstFunnel', {})), 'first case evidence changed')
    print('Four final case rows, the positive and private grades, both renders and the publication collector verified.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--final', action='store_true', help='also reopen the publication job and check the final case rows')
    args = parser.parse_args()
    data = adjudicate()
    path = HERE / 'round-two.json'
    if args.write:
        with path.open('x') as target:
            target.write(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    else:
        require(load(path) == data, 'saved round-two findings differ')
    if args.final:
        check_closeout(data)
    print('Round 2 seal, three collectors, 526 JVM calls, two selector transcripts and four population grades verified.')
