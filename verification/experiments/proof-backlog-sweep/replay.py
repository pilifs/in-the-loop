"""Backlog 13's retained-archive adapter for the ordinary public comparison and review."""
from pathlib import Path
import os
import shutil
import sys
import tempfile
import zipfile

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / 'llm-dlc/tools'), str(ROOT / 'examples/tools')]
from project_evidence import (digest, load, original_jars, pinned_runtime, registered_plan, route_task,
                              task_receipt, verify_public_runtime, within, work_key, write)
from project_environment import admission
from project_pr import folder
from project_worker import rebuilt_jar
from targets import public_comparison, runtime_jdk
import classpath


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, expected):
    path = Path(path).expanduser()
    require(digest(path.read_bytes()) == expected, 'input changed ' + str(path))
    return path


def materialize(directory, plan, handoff, locations, cache, result):
    """Keep the resolution build and the independently repeated setup build distinguishable."""
    task = route_task(plan, handoff)
    setup = original_jars(handoff, task)
    companion = next(t for t in handoff['tasks'] if t['receiptKey'] == locations['key'])
    receipt = task_receipt(ROOT, companion)
    require(receipt['operation']['describes']['revisions'] == plan['revisions'], 'runtime pins differ')
    registered = pinned_runtime(ROOT, plan)
    runtime = load(directory / 'public/runtime.json')
    pins = runtime['deployments']['pins']
    if locations.get('module'):
        actual = classpath.written(receipt, locations['module'])
        require(actual['classpath'] == pins['classpath'], 'runtime order changed')
    changes, bound = [], {}
    for side, order in pins['classpath'].items():
        manifest = locations['inventories'][side]
        sealed = next(o for o in receipt['offline']['outputs'] if o['path'] == f'artifacts-{side}.json')
        require(manifest['sha256'] == sealed['sha256'], 'other resolution inventory')
        source = load(checked(manifest['file'], sealed['sha256']))
        require(source['revision'] == plan['revisions'][side] and source['case'] == handoff['setup']['case'],
                'wrong source for ' + side)
        built = {v['name']: v for v in source['jars']}
        prior = {v['name']: v for v in setup[side]}
        if not locations.get('module'):
            require([Path(f).name for f in order] == list(built), 'launcher closure changed')
        bound[side] = []
        for name in order:
            selected = locations['archives'][name]
            sha = selected['sha256']
            path = checked(selected['path'], sha)
            dest = within(cache, name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                checked(dest, sha)
            else:
                shutil.copyfile(path, dest)
            if dest.name in built:
                require(built[dest.name]['sha256'] == sha, 'foreign resolution archive')
            if dest.name in prior and sha != prior[dest.name]['sha256']:
                # The old JUnit runtime inventory lists hashes for whole JARs only.
                # Compare its OutputDir.class directly with the original landed-tests inventory.
                fresh = dict(built[dest.name])
                if 'changedClasses' not in fresh:
                    with zipfile.ZipFile(dest) as jar:
                        fresh['changedClasses'] = {k: digest(jar.read(k)) for k in prior[dest.name]['changedClasses']}
                changes.append({'side': side, **rebuilt_jar(dest, prior[dest.name], sha, fresh)})
            runtime['sha256'][name] = sha
            bound[side].append({'file': name, 'sha256': sha})
    verify_public_runtime(registered, runtime, changes)
    result.update(classpath={'pins': bound}, resolution=receipt['key'])
    return runtime, changes


def run(directory, key, adapter, selection):
    require(work_key(ROOT, directory) == key, 'caller registration changed')
    checked(__file__, adapter)
    locations = load(checked(directory / 'retained.json', selection))
    require(os.environ['ITL_READINESS_KEY'] == locations['view'], 'wrong isolated consumer view')
    pair = load(directory / 'comparison.json')
    require(ROOT / folder(pair) == directory, 'other assessment')
    plan = registered_plan(directory, pair)
    handoff = load(directory / 'handoff.json')
    checked(ROOT / handoff['lock'], handoff['lockSha256'])
    gate = admission(ROOT, pair, plan, handoff)
    require(not gate['blocked'], str(gate['blocked']))
    job = os.environ['VERIFY_JOB_ID']
    out = directory / 'runs' / job
    out.mkdir(parents=True, exist_ok=False)
    record = dict(schema='project-execution/v1', job=job, url=pair['url'], revisions=plan['revisions'],
                  planSha256=digest((directory / 'plan.json').read_bytes()),
                  handoffSha256=digest((directory / 'handoff.json').read_bytes()), roleAdmission=gate,
                  adapterSha256=adapter, selectionSha256=selection, workKey=key, rows=[])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            cache = work / 'cache'
            cache.mkdir()
            runtime, changes = materialize(directory, plan, handoff, locations, cache, record)
            if changes:
                write(out / 'fresh-builds.json', changes)
                record['freshBuilds'] = 'fresh-builds.json'
            jdk = Path(handoff['jdk']['path']).expanduser()
            os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk))
            case = work / 'public'
            shutil.copytree(directory / 'public', case)
            write(case / 'runtime.json', runtime)
            write(out / 'runtime.json', runtime)
            obs = public_comparison.replay(case, record=True, authored=True)
            write(out / 'observations.json', obs)
            rows = obs['deployments']['pins']['observations']
            require(len(rows) == 2 * len(plan['claims']), 'missing registered side')
            record.update(observations='observations.json', jdk=runtime_jdk.release(jdk)['JAVA_VERSION'],
                          rows=[dict(claim=r['id'], side=r['side'], kind='finite', outcome=r['outcome']) for r in rows])
    except Exception as exc:
        record['blocker'] = str(exc)[:1200]
        raise
    finally:
        write(out / 'execution.json', record)


if __name__ == '__main__':
    run((ROOT / sys.argv[1]).resolve(), *sys.argv[2:])
