"""One VF-015 step 5 under auto. Keep a refused verdict separate from a failed job."""
from pathlib import Path
import hashlib
import io
import json
import os
import subprocess
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
HEX = 'org/apache/commons/codec/binary/Hex.class'
READ_SOURCES = '447acd8c3fcc056a8e2a0d06cea29a7fa968ad6635b584a4b9e22e3d9014510c'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan = json.loads((HERE / 'registration.json').read_bytes())
    home = Path(plan['jdk']['path']).expanduser()
    # The first job could open both commits but the partial mirror lacked
    # 64 blobs per side. Check the full mirror against those same two trees.
    operation = json.loads(Path('verification/readiness', READ_SOURCES + '.json').read_bytes())
    if (os.environ['ITL_READINESS_KEY'] != READ_SOURCES or
            operation['describes']['revisions'] != plan['revisions'] or
            operation['reads'][1]['sha256'] != plan['jdk']['treeSha256']):
        raise ValueError('wrong source or JDK view')
    mirror = Path(operation['reads'][0]).expanduser()
    env = dict(os.environ, JAVA_HOME=str(home), PATH=str(home / 'bin') + ':' + os.environ['PATH'],
               GIT_NO_LAZY_FETCH='1')
    old = Path(plan['previous'])
    original = old / 'outputs/verification/.work-109/work-ascii/harness/EquivalenceHarness.java'
    if sha(old / 'result.json') != plan['previousReceipt'] or sha(original) != plan['archive']['harness/EquivalenceHarness.java']:
        raise ValueError('the original step 5 harness changed')
    out = HERE / 'runs' / os.environ['VERIFY_JOB_ID']
    out.mkdir(parents=True)
    record = dict(job=out.name, registration=sha(HERE / 'registration.json'),
                  libTree=env['JVMCONTRACT_LIB_TREE'], jdkRelease=sha(home / 'release'),
                  checker=sha(Path(env['JVMCONTRACT'])), readiness=READ_SOURCES, inputs={})
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for side, pin in plan['revisions'].items():
            git = ['git', '-C', mirror]
            listing = subprocess.check_output([*git, 'ls-tree', '-r', pin, 'src/main/java'], env=env)
            digest = hashlib.sha256(listing).hexdigest()
            if digest != operation['describes']['listingSha256'][side]:
                raise ValueError('source tree changed on ' + side)
            data = subprocess.check_output([*git, 'archive', pin, 'src/main/java'], env=env)
            source = work / ('src-' + side)
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                archive.extractall(source, filter='data')
            classes = work / side
            subprocess.run([home / 'bin/javac', '-proc:none', '-parameters', '-g', '-nowarn', '-d',
                            classes, *sorted(source.rglob('*.java'))], check=True, env=env)
            inventory = {str(p.relative_to(classes)): sha(p) for p in sorted(classes.rglob('*.class'))}
            record['inputs'][side] = dict(revision=pin, listingSha256=digest, hex=inventory[HEX], count=len(inventory),
                                          sha256=hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest())
        result = subprocess.run([env['JVMCONTRACT'], *plan['command']], env=env, cwd=work, capture_output=True)
        if result.returncode not in (0, 1) or not result.stdout.strip():
            raise RuntimeError(result.stderr.decode(errors='replace')[-1200:])
        verdict = json.loads(result.stdout)
        if (verdict.get('verdict') not in ('verified', 'unverifiable', 'violation') or
                result.returncode != int(verdict['verdict'] != 'verified')):
            raise ValueError('missing structured decision')
        (out / 'outcome.json').write_bytes(result.stdout)
        search = verdict.get('search') or {}
        record.update(exit=result.returncode, verdict=verdict['verdict'], problem=verdict.get('problem'),
                      search={k: search.get(k) for k in ['engine','checker','fallback','unwind',
                                                        'maxArrayLength','max_array_length','stage','seconds']},
                      outcome=sha(out / 'outcome.json'), comparisons={})
        for name, prior in plan['archive'].items():
            current = work / 'step5' / name
            if current.is_file():
                record['comparisons'][name] = dict(sha256=sha(current), same=sha(current) == prior)
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
        signal = {'verified': '✓', 'unverifiable': '⚠', 'violation': '✗'}[verdict['verdict']]
        print(signal, plan['target'], verdict['verdict'], search.get('engine'), verdict.get('problem'))


if __name__ == '__main__':
    main()
