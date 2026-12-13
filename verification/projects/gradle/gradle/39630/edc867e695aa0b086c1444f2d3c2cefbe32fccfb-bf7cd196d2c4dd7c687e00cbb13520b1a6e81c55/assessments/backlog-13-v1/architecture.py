"""Independent per-pin consumers for Gradle #39630. Never run outside the prepared job."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / 'jobs'))
import case_task

TASKS = ['checkBinaryCompatibility', 'checkSinceForNonPublicApi']
PREFIX = ':architecture-test:'
RECEIPT = 'org/gradle/build-receipt.properties'
MEMBER = 'org/gradle/api/Action.class'
SPEC = 'verification/setups/proof-campaign-replays/cases/gradle-39630.json'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(ok, why):
    if not ok:
        raise ValueError(why)


def prepare(source, path, trial):
    """Pack every variant identically, starting from the original build, never a preceding variant."""
    members = {}
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(path, 'w') as dest:
        for info in src.infolist():
            data = src.read(info)
            if trial == 'timestamp' and info.filename == RECEIPT:
                data, count = re.subn(rb'(?m)^(buildTimestamp(?:Iso)?=)([0-9]{4})',
                                      lambda m: m[1] + str(int(m[2]) + 1).encode(), data)
                require(count == 2, 'expected the two timestamp fields')
            if trial == 'class' and info.filename == MEMBER:
                require(data.count(b'Action.java') == 1, 'missing Action source file attribute')
                data = data.replace(b'Action.java', b'ActIon.java')
            members[info.filename] = hashlib.sha256(data).hexdigest()
            dest.writestr(info, data)
    require(MEMBER in members and RECEIPT in members, 'different base-services layout')
    return members


def task_status(text, task):
    name = re.escape(PREFIX + task)
    match = re.search(r'^> Task ' + name + r'(?: ([A-Z-]+))?[ \t]*$', text, re.M)
    key = re.search(r"Build cache key for task '" + name + r"' is ([0-9a-f]+)", text)
    return dict(status=(match[1] or 'EXECUTED') if match else 'UNOBSERVED',
                key=key[1] if key else None,
                stored=bool(re.search(r"Stored cache entry for task '" + name + "'", text)),
                loaded=bool(re.search(r"Loaded cache entry for task '" + name + "'", text)))


def outputs(paths):
    return {str(f): sha(f) for p in paths for f in ([p] if p.is_file() else sorted(p.rglob('*'))) if f.is_file()}


def run(side, work, record, save):
    handoff = read(HERE / 'handoff.json')
    spec = read(ROOT / SPEC)
    key = os.environ['ITL_READINESS_KEY']
    require(key == handoff['tasks'][0]['receiptKey'] and sha(ROOT / handoff['lock']) == handoff['lockSha256'],
            'wrong operation or input lock')
    require(not case_task.another_spec(SPEC, spec), 'case spec differs from receipt')
    env = dict(os.environ, GRADLE_USER_HOME=str(work / 'home'))
    jdks = []
    for jdk in spec['jdks']:
        home = Path(jdk['path']).expanduser()
        got = case_task.release_of(home)
        require(got['version'] == jdk['version'], 'JDK release changed')
        env['JDK' + str(jdk['feature'])] = env['JAVA' + str(jdk['feature']) + '_HOME'] = str(home)
        jdks.append(str(home))
        if jdk['id'] == spec['jdk']:
            env['JAVA_HOME'] = str(home)
    view = Path(env['ITL_READINESS_VIEW'])
    distribution, = (view / 'downloads').glob('gradle-*-bin.zip')
    with zipfile.ZipFile(distribution) as dist:
        dist.extractall(work / 'dist')
    gradle, = (work / 'dist').glob('gradle-*/bin/gradle')
    gradle.chmod(0o755)
    tree = work / 'original'
    revision = spec['revisions'][side]
    case_task.checkout(os.path.expanduser(spec['mirror']), revision, tree)
    record.update(revision=revision, receipt=key, distribution=distribution.name,
                  distributionSha256=sha(distribution), jdks=spec['jdks'],
                  verificationMetadata=sha(tree / 'gradle/verification-metadata.xml'))
    cmd = [gradle, '-I', env['ITL_READINESS_GRADLE_INIT'], '-I', HERE / 'observe.gradle',
           '--no-daemon', '--console=plain', '--max-workers=4', '--no-configuration-cache',
           '--no-scan', '--info', '--build-cache', '--dependency-verification=strict',
           '-Dorg.gradle.isolated-projects=false', '-Pkotlin.compiler.execution.strategy=in-process',
           '-PbuildTimestamp=20261213000000+0000',
           '-Porg.gradle.java.installations.auto-detect=false', '-Porg.gradle.java.installations.auto-download=false',
           '-Porg.gradle.java.installations.paths=' + ','.join(jdks), '-Dmaven.repo.local=' + str(work / 'empty')]

    def build(stage, args, **evidence):
        folder = work / ('capture-' + stage)
        folder.mkdir()
        log = folder / 'gradle.log'
        print(stage, flush=True)
        with log.open('wb') as f:
            proc = subprocess.run([*cmd, *args], cwd=tree, env=dict(env, OBSERVATIONS=str(folder)),
                                  stdout=f, stderr=subprocess.STDOUT)
        text = log.read_text(errors='replace')
        row = dict(stage=stage, exit=proc.returncode, logSha256=sha(log), tasks={}, **evidence)
        record['steps'].append(row)
        for task in TASKS:
            if stage != 'input':
                entry = row['tasks'][task] = task_status(text, task)
                outcome = folder / (task + '.status')
                if outcome.is_file():
                    entry['console'] = entry['status']
                    entry['status'] = outcome.read_text().strip()
        save()
        if proc.returncode:
            reason = text.partition('* What went wrong:')[2].partition('* Try:')[0]
            raise ValueError(stage + ' failed ' + (reason or text[-1400:])[:1400])
        return folder, row

    build('input', [':base-services:jar'])
    jar = Path((work / 'capture-input/input').read_text())
    rel = jar.relative_to(tree)
    original = work / 'base-services.jar'
    shutil.copyfile(jar, original)
    record['originalJar'] = sha(original)
    clear = set()
    for trial in ['producer', 'timestamp', 'class', 'relocation']:
        if trial == 'relocation':
            tree = tree.rename(work / 'relocated')
        for i, path in enumerate(sorted(clear, key=lambda p: len(p.parts))):
            if (tree / path).exists():
                (tree / path).rename(work / f'removed-{trial}-{i}')
        require(all(not (tree / path).exists() for path in clear), 'output left in place')
        jar = tree / rel
        variant = work / (trial + '.jar')
        members = prepare(original, variant, trial)
        if trial == 'producer':
            baseline = members
        changed = {k: v for k, v in members.items() if baseline.get(k) != v}
        require(set(changed) == {'timestamp': {RECEIPT}, 'class': {MEMBER}}.get(trial, set()), 'unexpected delta')
        expected = sha(variant)
        env.update(CONTROLLED_ARCHIVE=str(variant), EXPECTED_PATH=str(jar))
        folder, row = build(trial, ['--continue', *(PREFIX + t for t in TASKS)],
                   location=tree.name, jar=str(rel), jarSha256=expected, changed=changed,
                   cleared=sorted(map(str, clear)), receiptMember=members[RECEIPT], classMember=members[MEMBER],
                   otherMembers=hashlib.sha256(json.dumps({k: v for k, v in members.items()
                       if k not in (RECEIPT, MEMBER)}, sort_keys=True).encode()).hexdigest())
        require(sha(jar) == expected, 'the build replaced the controlled input')
        clear = set()
        hashes = {}
        for task in TASKS:
            entry = row['tasks'][task]
            groups = {k: [] for k in ('archive', 'path', 'output')}
            for line in (folder / task).read_text().splitlines():
                role, filename = line.split('\t')
                groups[role].append(Path(filename))
            require(jar in groups['archive'] and jar in groups['path'], 'controlled JAR outside task inputs')
            for role in ('archive', 'path'):
                others = []
                for f in groups[role]:
                    if f == jar:
                        others.append((f.name, 'controlled'))
                        continue
                    if f not in hashes:
                        hashes[f] = sha(f) if f.is_file() else sorted((str(Path(k).relative_to(f)), v)
                                                                     for k, v in outputs([f]).items())
                    others.append((f.name, hashes[f]))
                entry[role] = dict(count=len(others), index=groups[role].index(jar),
                                   restSha256=hashlib.sha256(json.dumps(others).encode()).hexdigest())
            paths = [p.relative_to(tree) for p in groups['output']]
            require(paths and all('build' in p.parts and '..' not in p.parts for p in paths), 'unknown output root')
            entry['declared'] = sorted(map(str, paths))
            clear.update(paths)
            entry['outputs'] = {str(Path(p).relative_to(tree)): v for p, v in outputs(groups['output']).items()}
        save()


if __name__ == '__main__':
    side = sys.argv[1]
    out = HERE / 'runs' / os.environ['VERIFY_JOB_ID'] / 'result.json'
    out.parent.mkdir(parents=True)
    record = dict(schema='gradle-cache-trials/v1', side=side, job=os.environ['VERIFY_JOB_ID'], steps=[],
                  inputs={p: sha(HERE / p) for p in ('architecture.py', 'observe.gradle', 'plan.json', 'handoff.json')})

    def save():
        out.write_text(json.dumps(record, indent=2) + '\n')

    try:
        # The isolated job owns its temporary directory. A single-use daemon
        # can still be closing its cache while Python removes the directory.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
            run(side, Path(scratch), record, save)
    except Exception as exc:
        record['blocker'] = str(exc)[:1800]
        raise
    finally:
        save()
