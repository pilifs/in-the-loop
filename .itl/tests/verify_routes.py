"""Independent route control from the Pool protocol and original attempt receipts."""
from pathlib import Path
import sys
import tomllib

ITL = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ITL.parent / 'engine/python'), str(ITL / 'projects/java/python')]
import project_pool
from itl_inference import decode, require, route_path
from itl_questions import QuestionIndex, compare_frequency, evaluate


def verify():
    h = project_pool.project()
    folder = ITL / 'projects/java'
    settings = tomllib.loads((ITL / 'project.toml').read_text())['projects']['java']
    require(h.revision == settings['sha256'] and h.export() == (folder / 'fixtures' / settings['fixture']).read_bytes(),
            'Pool fixture differs from public sources')
    spec = decode((folder / 'questions/settled.json').read_bytes())
    trial = project_pool.pool_status.trial
    receipts = [decode(line) for line in project_pool.pool_status.RECEIPTS.read_bytes().splitlines()[1:]]
    attempts = {row['id']: row for row in receipts}
    roster = [(wave, i, task) for wave, tasks in enumerate(trial.schedule(status=True))
              for i, task in enumerate(tasks) if task['item'] == 'diagnostic-26']
    require([f'{w}-{i}-ask' for w, i, _ in roster] == spec['roster'], 'wrong schedule')
    expected = {source: {} for source in ('primary-1', 'diagnostic-26')}
    filtered = {source: {} for source in expected}
    decisions = {}
    for wave, i, task in roster:
        prefix = f'{wave}-{i}-'
        target = 'reading/' + prefix + 'status'
        ask = attempts.get(prefix + 'ask')
        status = attempts.get(prefix + 'status')
        if not status:
            require(i == 3 and 2 <= wave <= 5 and ask['error'] == 'timeout', 'unexpected missing decision')
            for source in expected:
                expected[source][target] = filtered[source][target] = 'blocked'
            continue
        selected = task['order']['ABC'.index(ask['answer']['pick'])]
        decisions[target] = selected
        # Packet rules: all asks cite the diagnostic; plan and coverage cite
        # primary directly; a non-plan status packet includes the status text.
        # The status text projects the diagnostic and the registration, not the
        # primary search. These are protocol facts, independent of ledger links.
        expected['primary-1'][target] = 'bypass_only' if selected in ('plan', 'coverage') else 'neither'
        expected['diagnostic-26'][target] = 'bypass_only' if selected == 'plan' else 'both'
        for source in expected:
            filtered[source][target] = 'neither'
    # The recorded menu choice supplies a grouping field. It is independent
    # of the graph routes computed below, and can be missing on a timeout.
    grouped = evaluate(h, spec, dict(group_by=['route']))
    counts = {}
    for group in grouped['breakdown']['groups']:
        choice = group['key'][0] if group['key'] is not None else None
        for case in group['ids']:
            target = 'reading/' + case.removesuffix('ask') + 'status'
            require(decisions.get(target) == choice, f'wrong recorded choice at {case}')
        counts[choice] = group['counts']
    require(counts == {
        'plan': dict(expected=5, unexpected=0, unresolved=0),
        'replay': dict(expected=2, unexpected=0, unresolved=0),
        'coverage': dict(expected=0, unexpected=1, unresolved=0),
        None: dict(expected=0, unexpected=0, unresolved=4),
    }, 'changed grouping by menu choice')
    for source in expected:
        result = evaluate(h, spec, dict(source=source, via='status/diagnostic-26'))
        routes = result['routes']
        require(routes['targets'] == expected[source], f'wrong routes from {source}')
        alternative = evaluate(h, dict(spec, routes=dict(source=source, via='status/diagnostic-26',
                                                        exclude_labels=['prepared fields only'])), {})
        require(alternative['routes']['targets'] == filtered[source], f'wrong filtered routes from {source}')
        delta = compare_frequency(result, alternative)
        require(not delta['details'] and result['unexpected_ids'] == ['3-2-ask']
                and result['cases'] == alternative['cases'], 'link exclusions changed historical answers')
        require(len(delta['routes']['reclassified']) == (6 if source == 'primary-1' else 8),
                'wrong count of changed paths')
        for target, classification in expected[source].items():
            for through in (True, False):
                witness = route_path(routes, target, through=through)
                present = classification in (('through_only', 'both') if through else ('bypass_only', 'both'))
                require(bool(witness) == present, f'wrong witness availability at {target}')
                if witness:
                    event = target.removeprefix('reading/')
                    if through:
                        links = [('from', source, 'source field'),
                                 ('from', 'status/diagnostic-26', 'prepared fields only')]
                    else:
                        links = [('from', source, 'prepared fields only')]
                    links.append(('uses', event, 'recorded reply'))
                    require([tuple(step['link']) for step in witness] == links
                            and [step['id'] for step in witness] == (['status/diagnostic-26'] if through else [])
                            + [event, target], f'different path at {target}')
                    for step in witness:
                        require(h[step['id']]['links'][step['position']] == step['link'], 'wrong link occurrence')
    require(decisions['reading/0-2-status'] == 'replay' and decisions['reading/3-2-status'] == 'coverage',
            'changed lookup choices')
    index = QuestionIndex(h)
    for key in ('reports', 'review', 'settled'):
        index.add(key, decode((folder / f'questions/{key}.json').read_bytes()))
    lookup = index.lookup('status/diagnostic-26')
    attached = [target for target, choice in decisions.items() if choice != 'plan']
    for name, study in lookup['studies'].items():
        require([m['record']['id'] for m in study['matches']] == attached, f'wrong status targets for {name}')
        for hit in study['matches']:
            target = hit['record']['id']
            event = target.removeprefix('reading/')
            original = attempts[event]['answer']
            require(hit['case'] == event.removesuffix('status') + 'ask' and hit['path'] == 'reached' and not hit['direct']
                    and hit['record']['value'] == original[study['measure']], f'wrong reading at {target}')
            if name == 'settled':
                require((hit['state'] == 'unexpected') == (original['parent'] == 'established'), 'wrong flag')
            else:
                require(hit['arm'] == 'status', 'wrong arm')
    print('Pool · primary search reaches 6, diagnostic reaches 8, 4 timeouts. '
          'At 0-2 only the diagnostic has a path. At 3-2 the primary path bypasses the attachment.')


if __name__ == '__main__':
    verify()
