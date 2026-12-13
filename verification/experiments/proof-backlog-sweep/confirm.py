"""Offline checks on imported receipts and the Caffeine stream control. No job submission."""
import base64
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


if __name__ == '__main__':
    answer = dict(lang1519=lang(), caffeine1990=tables(), examples=[
        established(354, 'truncate-fix'), established(359, 'contents-fix')])
    print(json.dumps(answer, ensure_ascii=False, indent=2))
