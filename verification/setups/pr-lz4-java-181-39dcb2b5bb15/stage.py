"""Expose the two sealed Ant builds in the public review's inventory format."""
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
JOB = '20261213-100000-proof-follow-ups-lz4-pr181-lz4-pr181-27021d24'
RECORD = Path('verification/results/2026/12/13') / JOB / 'result.json'


def inputs():
    case = json.loads((HERE / 'request.json').read_bytes())['cases'][0]
    items = case['tasks'][0]['operation']['reads']
    paths = {Path(item['path']).stem.removeprefix('lz4-java-'): item for item in items}
    result = json.loads(RECORD.read_bytes())
    if result['id'] != JOB or result['status'] != 'passed':
        raise ValueError('required the successful three-pin setup')
    key = result['readiness'][0]['key']
    ready = Path('verification/readiness')
    pins = json.loads((ready / f'{key}.json').read_bytes())['describes']['revisions']
    if (not key.startswith('c197432e29be') or pins['base'] != case['revisions']['parent']
            or pins['head'] != case['revisions']['fix']):
        raise ValueError('the sealed builds belong to another comparison')
    receipt = json.loads(next((ready / 'receipts').glob('f6a03a02680d*.json')).read_bytes())
    if receipt['state'] != 'ready':
        raise ValueError('release archives unavailable')
    files = {Path(row['path']).name: row['sha256'] for row in result['outputs'] + receipt['bundle']['files']}
    if set(paths) != {'base', 'mask', 'head', '1.7.1', '1.8.0'}:
        raise ValueError('incomplete block compatibility matrix')
    for item in paths.values():
        jar = Path(item['path']).expanduser()
        if not sha256(jar.read_bytes()).hexdigest() == item['sha256'] == files[jar.name]:
            raise ValueError(f'{jar.name} differs from the collected evidence')
    return {alias: Path(item['path']).expanduser() for alias, item in paths.items()}


def main():
    jars = inputs()
    case = json.loads((HERE / 'request.json').read_bytes())['cases'][0]
    out = Path(os.environ['ITL_READINESS_OUT'])
    out.mkdir(exist_ok=True, parents=True)
    for side, alias in [('parent', 'base'), ('fix', 'head')]:
        jar = jars[alias]
        data = jar.read_bytes()
        with ZipFile(jar) as archive:
            members = {name: sha256(archive.read(name)).hexdigest()
                       for name in archive.namelist() if not name.endswith('/')}
        if root := os.getenv('CASE_JARS_TO'):
            folder = Path(root) / side
            folder.mkdir(parents=True, exist_ok=True)
            (folder / jar.name).write_bytes(data)
        original = {'name': jar.name, 'bytes': len(data), 'sha256': sha256(data).hexdigest(),
                    'members': members, 'changedClasses': {n: h for n, h in members.items()
                    if n.startswith(('net/jpountz/xxhash/StreamingXXHash32.', 'net/jpountz/xxhash/StreamingXXHash32$',
                                     'net/jpountz/lz4/LZ4BlockInputStream', 'net/jpountz/lz4/LZ4BlockOutputStream'))}}
        record = {'case': case['case'], 'step': side, 'revision': case['revisions'][side],
                  'collector': JOB, 'jars': [original]}
        (out / f'artifacts-{side}.json').write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    main()
