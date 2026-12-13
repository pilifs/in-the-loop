"""Offline checks on imported receipts and the Caffeine stream control. No job submission."""
import base64
from collections import Counter
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'llm-dlc/tools'))
from project_evidence import JobOutput, digest, load
import classpath

TRANSFER = HERE.parent / 'java-pr-proof-transfer-20'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def collected(path, job):
    result = JobOutput(ROOT, job)
    require(result.receipt['status'] == 'passed', job)
    require(result.output(str(path.relative_to(ROOT))) == path.read_bytes(), str(path))
    return {'path': str(path.relative_to(ROOT)), 'job': job, 'receiptSha256': digest(result.raw),
            'sha256': digest(path.read_bytes())}


def established(example, task):
    def receipt(group):
        path, = (ROOT / 'examples').glob(f'{example}-*/records/{group}/{task}/*/result.json')
        return path, load(path)
    path, answer = receipt('foundation-180s-native')
    claim = answer['claim']
    descriptor = claim['statement']['claim']
    require(claim['example'] == str(example) and descriptor['task'] == task, 'wrong example task')
    require(answer['conclusion']['status'] == 'established' and answer['conclusion']['vacuous'] is False
            and answer['attempt']['engine'] == 'native' and descriptor['gaps'] == 'strict', task)
    earlier = []
    for group in ['confirmation-native', 'factory-confirmation-native']:
        original, trial = receipt(group)
        require(trial['claim'] == claim and trial['conclusion']['status'] == 'unresolved', group)
        earlier.append(str(original.relative_to(ROOT)))
    return {**collected(path, answer['attempt']['pipeline']['jobId']), 'prior': earlier,
            'claim': claim['id'], 'claimSha256': descriptor['sha256'], 'guard': descriptor['assume'],
            'bounds': descriptor['bounds'], 'task': task, 'status': answer['conclusion']['status'],
            'proof': answer['conclusion']['obligations'][0]['evidence']['proof']}


def lang():
    paths = {}
    docs = {}
    for arm in ['guided', 'assurance']:
        path, = (TRANSFER / 'measurements' / arm / '15').glob('*/result.json')
        docs[arm] = load(path)
        paths[arm] = collected(path, docs[arm]['job'])
    trial, assurance = docs['guided'], docs['assurance']
    require(trial['sourceSha256'] == digest((TRANSFER / 'guided/P15.java').read_bytes()), 'caller changed')
    require(trial['jdk'] == assurance['jdk'], 'different JDKs')
    receipt = classpath.receipt_at('d075f0f87669')
    jdk = next(r for r in load(ROOT / receipt['lock']['file'])['entries'] if r['id'] == 'tool:' + trial['jdk']['id'])
    require(jdk['tree']['sha256'] == trial['jdk']['lockTree'] and
            digest((Path(jdk['path']).expanduser() / 'release').read_bytes()) == trial['jdk']['release'], 'wrong JDK')
    scope = classpath.written(receipt, '.')
    store = Path(receipt['bundle']['path']).parent.parent
    sides = {}
    for side, expected in [('parent', 'concat=absent\nlegacy=[1, 2]\n'),
                           ('fix', 'concat=present\nhistories=240\nmismatches=0\nlegacy=[1, 2]\n')]:
        jvm = trial['sides'][side]
        call, = jvm['calls']
        rule = assurance['originals'][side]['result']
        require(call['exit'] == 0 and call['stdout'] == expected, 'history or legacy control failed')
        require(jvm['revision'] == rule['revision'] == receipt['operation']['describes']['revisions'][side], side)
        order = jvm['orderedArchives']
        require(order == assurance['originals'][side]['archives'], 'helper deployment changed')
        checks = rule['classes']
        seen = {}
        for row, bound in zip(scope['sides'][side], order, strict=True):
            require(receipt['key'] == bound['receipt'] and row['sha256'] == bound['sha256']
                    and Path(row['file']).name == bound['file'], 'wrong class path')
            if row['kind'] == 'own':
                files = (store / 'work').glob(receipt['key'][:16] + '-*/out-*/artifacts/' + row['file'])
            else:
                files = [store / 'bundles' / receipt['key'] / row['bundle']]
            path = next(p for p in files if p.is_file() and digest(p.read_bytes()) == bound['sha256'])
            with zipfile.ZipFile(path) as jar:
                for name, data in checks.items():
                    if name + '.class' in jar.namelist():
                        require(name not in seen and row['kind'] == 'own' and rule['jar']['sha256'] == row['sha256']
                                and digest(jar.read(name + '.class')) == data['sha256'], name)
                        seen[name] = data['sha256']
        require(seen.keys() == checks.keys() and 'org/apache/commons/lang3/ArrayUtils' in seen, 'provider')
        sides[side] = dict(revision=jvm['revision'], orderedArchives=order, classes=seen,
                           observed=expected.splitlines(), independentRule=rule['status'])
    seeds = {name: seed['result']['status'] for name, seed in assurance['seeds'].items()}
    require(set(seeds) == {'p15-shift-second', 'p15-empty-alias'} and
            set(seeds.values()) == {'seeded class rejected by original bytecode rule'}, 'mutation control')
    return dict(receipts=paths, jdk=trial['jdk'], caller=trial['callerClasses'], sides=sides, controls=seeds,
                limits='Allocation succeeds. Reflective length, arithmetic and native copy contracts are assumed. '
                       'The two Transfer-20 Git objects do not resolve the submitted aggregate patch.')


def tables():
    folder, = (ROOT / 'verification/projects/ben-manes/caffeine/1990').glob('*/assessments/backlog-13-v1')
    report = load(folder / 'review.json')
    streams = {}
    for claim in report['claims']:
        for side, row in claim['sides'].items():
            require(row['conclusion'] == 'matched', 'stream state or shape')
            text = row['observation']['return']
            state, data = text.split(' bytes=')
            raw = base64.b64decode(data, validate=True)
            require(len(raw) >= int(state.split('firstBytes=')[1]), 'missing first report')
            streams[side, claim['id']] = raw
    table = streams['parent', 'q3']
    lines = [[s.strip() for s in line.strip('║').split('│')] for line in table.decode().splitlines() if '│' in line]
    require(lines == [['Policy', 'Hit Rate', 'Miss Rate', 'Hits', 'Misses', 'Requests', 'Evictions', 'Time'],
                      ['test', '50.00 %', '50.00 %', '1', '1', '2', '0', '0.0 ns']], 'wrong table')
    after = table + b'\n'
    expected = {'parent': [table, b'[done]' + table, table, table],
                'fix': [after + b'[done]', b'[done]' + after, after, after + after]}
    for side, variants in expected.items():
        for n, data in enumerate(variants, 1):
            require(streams[side, 'q' + str(n)] == data, f'{side} q{n} bytes')
    return dict(firstTableSha256=digest(table), header=lines[0], row=lines[1],
                sizes={s: list(map(len, v)) for s, v in expected.items()},
                compared='All eight complete byte streams. Only the prescribed LF, marker position and multiplicity vary.')


def check_trials(row, receipts):
    """Use actual task events and inputs, including the failed first attempts."""
    report = load(ROOT / row['review']['path'])
    require([a['job'] for a in report['attempts']] == row['jobs'], 'architecture attempts')
    readings = Counter()
    for attempt in report['attempts']:
        job = receipts[attempt['job']]
        path, = job.outputs
        raw = job.output(path)
        data = json.loads(raw)
        side = attempt['side']
        require(side == data['side'] and job.receipt['status'] == attempt['status']
                and digest(raw) == attempt['resultSha256'] and digest(job.raw) == attempt['receiptSha256']
                and data['revision'] == row['revisions'][side] and data['receipt'] == report['receipt']
                and data['inputs']['plan.json'] == row['plan']['sha256'], path)
        steps = data['steps'][1:]
        expected = ['producer', 'timestamp', 'class', 'relocation']
        if attempt['status'] == 'failed':
            expected = ['producer']
        require([s['stage'] for s in steps] == expected, path)
        baseline = steps[0]
        outputs = set()
        for step, summary in zip(steps, attempt['steps'], strict=True):
            trial = step['stage']
            require(summary['stage'] == trial and set(step['tasks']) == {
                'checkBinaryCompatibility', 'checkSinceForNonPublicApi'}, trial)
            if trial != 'producer':
                require(outputs and set(step['cleared']) == outputs, 'uncleared task outputs')
                require(step['otherMembers'] == baseline['otherMembers']
                        and (step['receiptMember'] != baseline['receiptMember']) == (trial == 'timestamp')
                        and (step['classMember'] != baseline['classMember']) == (trial == 'class')
                        and (step['location'] != baseline['location']) == (trial == 'relocation'), trial)
            for name, task in step['tasks'].items():
                require({k: task[k] for k in ('key', 'status', 'loaded', 'stored')} == summary['tasks'][name], name)
                if attempt['status'] == 'failed':
                    require(step['exit'] and task['status'] == 'UNOBSERVED' and task['key'] is None, path)
                    continue
                producer = baseline['tasks'][name]
                readings[side] += 1
                hit = side == 'fix' and trial == 'timestamp'
                require(step['exit'] == 0 and task['key'] and task['outputs']
                        and task['status'] == task['console'] == ('FROM-CACHE' if hit else 'EXECUTED')
                        and task['loaded'] == hit and task['stored'] != hit
                        and (task['key'] == producer['key']) == (hit or trial == 'producer'), name)
                if trial == 'producer':
                    outputs.update(task['declared'])
                if hit:
                    require(task['outputs'] == producer['outputs'], 'cache restored a different report')
                for group in ('archive', 'path'):
                    require((task[group] == producer[group]) == (trial != 'class'), 'other inputs in ' + trial)
    require(readings == {'parent': 8, 'fix': 8}, 'architecture task count')
    return sum(readings.values())


def check_roster(collector):
    """Read only the published campaign and collected receipts. No mirror or installed JDK required."""
    doc = load(ROOT / 'llm-dlc/loops/proof-backlog-sweep-2-roster.json')
    rows = {r['id']: r for r in doc['roster']}
    require(len(rows) == len(doc['roster']) == doc['totals']['assignments'] == 14, 'roster')
    require(rows['13083']['disposition'] == 'held: VF-061 stop 22' and not rows['13083']['jobs'], 'hold')
    require(Counter(r['type'] for r in rows.values()) == {'PR': 13, 'example': 1}, 'assignment split')

    def bound(ref):
        path = ROOT / ref['path']
        require(digest(path.read_bytes()) == ref['sha256'], ref['path'])
        return load(path)

    ledger = bound(doc['totals']['ledger'])
    receipts = {}
    for entry in ledger['jobs']:
        job = entry['id']
        root = ROOT if (ROOT / entry['receipt']).exists() else collector
        source = JobOutput(root, job)
        r = source.receipt
        require(job not in receipts and digest(source.raw) == entry['sha256']
                and r['sourceCommit'] == entry['source'] and r['status'] == entry['status']
                and r['attempt']['number'] == 1 and r['startedAt'] == entry['started']
                and r['wallSeconds'] == entry['elapsedSeconds'] and r['usage']['wallSeconds'] == entry['stepSeconds']
                and r['usage']['cpuSeconds'] == entry['cpuSeconds'], job)
        receipts[job] = source
    assigned = [job for row in rows.values() for job in row['jobs'] + row['readinessJobs']]
    assigned += [j['id'] for j in ledger['jobs'] if j['kind'] == 'pin']
    require(Counter(assigned) == Counter(receipts.keys()), 'unassigned or duplicated job')
    for phase, totals in [*ledger['totals']['byTurn'].items(), ('total', ledger['totals']['total']),
                          ('failed', ledger['totals']['failed'])]:
        selected = [r for r in ledger['jobs'] if phase in ('total', r['turn']) or
                    (phase == 'failed' and r['status'] == 'failed')]
        require(len(selected) == totals['submitted'] == totals['started']
                and sum(r['status'] == 'passed' for r in selected) == totals['passed']
                and sum(r['status'] == 'failed' for r in selected) == totals['failed']
                and sum('repairs' in r for r in selected) == totals['corrections'], phase)
        for key in ('elapsedSeconds', 'stepSeconds', 'cpuSeconds'):
            require(round(sum(r[key] for r in selected), 1) == totals[key], phase + ' ' + key)

    grades, controls = Counter(), 0
    for case, row in rows.items():
        require(any((root / row['evidence'].split('#')[0]).is_file() for root in (ROOT, collector)), case)
        if 'plan' in row:
            plan = bound(row['plan'])
            require(plan['revisions'] == row['revisions'], case)
        setup = row.get('setup', {})
        if 'handoff' in setup:
            handoff = bound(setup['handoff'])
            require(handoff['revisions'] == row['revisions'], case)
            bound(setup['lock'])
        for task in setup.get('tasks', []):
            require(bound(task['receipt'])['key'] == task['key'], task['job'])
        if row.get('grade') != 'finite original JVM':
            continue
        review = bound(row['review'])
        source = receipts[row['jobs'][-1]]
        require(review['state'] == 'reported' and review['planSha256'] == row['plan']['sha256']
                and review['attempts'][-1]['receiptSha256'] == digest(source.raw), case)
        for key in ('observations', 'ordered'):
            ref = row['runtime'][key]
            require(digest(source.output(ref['path'])) == ref['sha256'], key)
            bound(ref)
        for claim, result in zip(row['claims'], review['claims'], strict=True):
            require(claim['id'] == result['id'] and claim['control'] == result['control'], case)
            controls += result['role'] == 'Control'
            for side, reading in result['sides'].items():
                require(claim[side]['grade'] == reading['conclusion'] and
                        claim[side]['observed'] == reading['observation']['return'].split(' bytes=')[0], case)
                grades[reading['conclusion']] += 1
    require(grades == {'matched': 79, 'unexpected difference': 1}, 'finite grades')
    counts = doc['totals']['claims']['finiteJvm']
    require(counts['measuredSides'] == sum(grades.values()) == 2 * counts['questions']
            and counts['matchedSides'] == grades['matched'] and counts['controlsIncluded'] == controls, 'JVM totals')
    readings = check_trials(rows['39630'], receipts)
    example = rows['109']
    checker = receipts[example['jobs'][-1]]
    outcome = checker.output(example['evidence'])
    run = json.loads(checker.output(example['receipt']))
    verdict = json.loads(outcome)
    search = verdict['search']
    require(digest(outcome) == example['outcomeSha256'] == run['outcome']
            and verdict['verdict'] == run['verdict'] == example['grade'] == 'unverifiable'
            and verdict['problem'] == run['problem'] == example['blocker']
            and run['problem'].count('throwing-initializer') == 4 and 'UTF_16' in search['fallback']
            and (search['engine'], search['gap_mode'], search['unwind'], search['max_array_length'])
            == ('jbmc', 'strict', 16, 8)
            and len(run['comparisons']) == 3 and all(c['same'] for c in run['comparisons'].values())
            and run['registration'] == example['plan']['sha256'], 'step 5')
    imported = bound(rows['1519']['bindings'])
    for ref in imported['lang1519']['receipts'].values():
        require(collected(ROOT / ref['path'], ref['job']) == ref, ref['job'])
    require(imported['caffeine1990'] == tables(), 'Caffeine streams')
    require(imported['examples'] == [established(354, 'truncate-fix'), established(359, 'contents-fix')], 'guards')
    return dict(assignments=len(rows), jobs=len(receipts), finiteSides=grades,
                architectureTaskReadings=readings, step5=run['verdict'])


if __name__ == '__main__' and sys.argv[1:2] == ['--roster']:
    print(json.dumps(check_roster(Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT), indent=2))
elif __name__ == '__main__':
    answer = dict(lang1519=lang(), caffeine1990=tables(), examples=[
        established(354, 'truncate-fix'), established(359, 'contents-fix')])
    print(json.dumps(answer, ensure_ascii=False, indent=2))
