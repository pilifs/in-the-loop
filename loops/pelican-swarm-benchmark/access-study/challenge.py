"""Run the frozen Pelican access challenge on the public table only."""
from collections import Counter
from pathlib import Path
from random import Random
import sys

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent))
from access_review import decode_rows, MODELS
from itl_inference import pin, require

table = (root / "ratings.csv").read_bytes()
parent = (root.parent / "roundtable-study/scores.csv").read_bytes()
require(pin(table) == '95168211d0485541f5e85ecea089d274097669c092d5f17b72873310d1526e4a', "challenge input differs")
require(pin(parent) == 'ad54ac33a39a9b33ff00f489e7174ebed23b05ecb492a4123a2e1119dacd8f3f', "challenge input differs")
h, data = decode_rows(table, parent)
require(h.revision == '3baf79ad37174736c23233386c3be69f1748b8beceaf1f1318ce26d4f4f0a441', "challenge input differs")
require(data['seed'] == 594782 and len(data['cases']) == 950, "challenge input differs")
sample = Random(594782).sample(range(950), 380)
selected = [c for c in data['cases'] if c['selected']]
ranks = {i:j for j,i in enumerate(sample)}
ordered = sorted(sample)
require([i for i,c in enumerate(data['cases']) if c['selected']] == sorted(sample), "challenge input differs")
policies = 'bundled', 'separate'
reasons = 'peer', 'author'
fixed = 'closed', *reasons
panel = Counter()
examples = {}

for model in MODELS:
    for arm in (*fixed, *policies):
        votes = [c['votes'][model][arm] for c in selected]
        print(model, arm, 'calls', sum(v['calls'] for v in votes),
              'choice', dict(Counter(v['request'] for v in votes)))
        if arm in policies:
            for first in reasons:
                print('  first', first, dict(Counter(v['request'] for v in votes if v['first']==first)))
    for metric in ['verdict', 'condition']:
        strata, counts, reach, delta, repeat = (Counter() for _ in range(5))
        for line, c in enumerate(selected, 2):
            votes = c['votes'][model]
            first = reasons[(ranks[ordered[line-2]] + MODELS.index(model))%2]
            require(all(votes[p]['first']==first for p in policies), "challenge input differs")
            def mark(a):
                v = votes[a][metric]
                return v if metric=='verdict' or v=='?' else ('absent' if v=='X' else 'present')
            def example(tag):
                key = (metric, tag)
                if key in examples and examples[key][0] <= line:
                    return
                examples[key] = (line, c['id'], model,
                    ' '.join(votes[a]['request']+'.'+votes[a]['action']+votes[a]['condition']
                             for a in (*fixed, *policies)), c.get('panel_model','-'))
            if '?' in [mark(a) for a in fixed]:
                strata['unresolved'] += 1
                continue
            different = [s for s in reasons if mark(s) != mark('closed')]
            if len(different)!=1:
                strata['both' if different else 'same'] += 1
                continue
            source = different[0]
            strata[source]+=1
            hits = {p:votes[p]['request']==source for p in policies}
            hits.update(peer=source=='peer', author=source=='author', first=source==first)
            reach.update(k for k,v in hits.items() if v)
            for alt in ['bundled','peer']:
                if hits['separate'] != hits[alt]:
                    won = 'gain' if hits['separate'] else 'loss'
                    delta[alt, won] += 1
                    example((alt, won))
            for p in policies:
                counts[source,p,'hit' if hits[p] else 'other' if votes[p]['request'] in reasons else 'neither'] += 1
                if hits[p]:
                    outcome = 'unresolved' if mark(p)=='?' else 'recurs' if mark(p)!=mark('closed') else 'closed'
                    repeat[p,outcome]+=1
                    if outcome=='closed':
                        example((p,'reverts'))
        print(model, metric, 'partition', dict(strata), 'reach', dict(reach), 'gains/losses', dict(delta))
        print('choice', dict(counts), 'routed', dict(repeat))
for line, c in enumerate(selected, 2):
    for model in MODELS:
        v = c['votes'][model]
        marks = [v[a]['action']+v[a]['condition'] for a in policies]
        verdicts = [v[a]['verdict'] for a in policies]
        status = 'chair' if c.get('panel_model')==model else 'omitted'
        category = 'unresolved' if '?' in verdicts else 'split' if len(set(verdicts))>1 else 'same'
        key = status, category, 'distinct' if len(set(marks))>1 else 'identical'
        panel[key]+=1
        examples.setdefault(key, (line,c['id'],model,marks,verdicts,c.get('panel_model','-')))
print('panel',dict(panel))
for k,v in examples.items():
    print(k,v)
print(h.watch_pairs(kind='access',by=['case','model'],arm='arm', left='bundled', right='separate', measure='verdict').directions())
