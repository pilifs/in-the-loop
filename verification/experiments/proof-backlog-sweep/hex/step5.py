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


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan = json.loads((HERE / 'registration.json').read_bytes())
    home = Path(plan['jdk']['path']).expanduser()
    mirror = Path(plan['mirror']).expanduser()
    env = dict(os.environ, JAVA_HOME=str(home), PATH=str(home / 'bin') + ':' + os.environ['PATH'])
    old = Path(plan['previous'])
    original = old / 'outputs/verification/.work-109/work-ascii/harness/EquivalenceHarness.java'
    if sha(original) != plan['archive']['harness/EquivalenceHarness.java']:
        raise ValueError('the original step 5 harness changed')
    out = HERE / 'runs' / os.environ['VERIFY_JOB_ID']
    out.mkdir(parents=True)
    record = dict(job=out.name, registration=sha(HERE / 'registration.json'),
                  libTree=env['JVMCONTRACT_LIB_TREE'], jdkRelease=sha(home / 'release'),
                  checker=sha(Path(env['JVMCONTRACT'])), inputs={})
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for side, pin in plan['revisions'].items():
            data = subprocess.check_output(['git', '-C', mirror, 'archive', pin, 'src/main/java'])
            source = work / ('src-' + side)
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                archive.extractall(source, filter='data')
            classes = work / side
            subprocess.run([home / 'bin/javac', '-proc:none', '-parameters', '-g', '-nowarn', '-d',
                            classes, *sorted(source.rglob('*.java'))], check=True, env=env)
            inventory = {str(p.relative_to(classes)): sha(p) for p in sorted(classes.rglob('*.class'))}
            record['inputs'][side] = dict(revision=pin, hex=inventory[HEX], count=len(inventory),
                                          sha256=hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest())
        result = subprocess.run([env['JVMCONTRACT'], *plan['command']], env=env, cwd=work, capture_output=True)
        if result.returncode not in (0, 1) or not result.stdout.strip():
            raise RuntimeError(result.stderr.decode(errors='replace')[-1200:])
        verdict = json.loads(result.stdout)
        if verdict.get('verdict') not in ('verified', 'unverifiable', 'violation'):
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
