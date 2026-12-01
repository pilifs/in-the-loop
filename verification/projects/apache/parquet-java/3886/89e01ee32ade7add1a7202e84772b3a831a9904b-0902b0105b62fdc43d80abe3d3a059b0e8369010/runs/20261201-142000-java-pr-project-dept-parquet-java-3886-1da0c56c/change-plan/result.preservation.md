## Preservation review

- Registered checks [3 established](#claim-b1e6f86e14e7fbb93d261e8f).
- Control checks [1 established](#claim-5c243531df6083d28781516d).
- Allowed differences [q101](#claim-b1e6f86e14e7fbb93d261e8f), [q102](#claim-22895ce4e5345705a889f055), [q104](#claim-faa5afe434fcce20eee9c9f6).
  [q101](#claim-b1e6f86e14e7fbb93d261e8f) applies {"allowedChanges": [{"expectedNew": {"return": "L:[g1, b]:BINARY:BINARY"}, "input": 0}]}. Source {"kind": "selected claim", "record": "df3347c24321b30973ee6d64dc3f026691ebfeb4a4a6e9e7b9b6a61df3b5ca2c"}.
  [q102](#claim-22895ce4e5345705a889f055) applies {"allowedChanges": [{"expectedNew": {"return": "R:[g1, b]:INT32:BINARY"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ca671eedf55e5d8304dbc8867edb428927365da61a6a35552cf6a6d21cb842f1"}.
  [q104](#claim-faa5afe434fcce20eee9c9f6) applies {"allowedChanges": [{"expectedNew": {"return": "L:[g1, b]:BINARY:BINARY|true|OPTIONAL|true|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6029b4e72a6e166bab8ac7592266c2bb41eb0272786b71a8f7aaac1b9dc8ce5a"}.
- Established [q101](#claim-b1e6f86e14e7fbb93d261e8f). Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. L.union(R,false)
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-b1e6f86e14e7fbb93d261e8f"></a>
**q101** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. L.union(R,false).
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "L:[g1, b]:BINARY:BINARY"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "df3347c24321b30973ee6d64dc3f026691ebfeb4a4a6e9e7b9b6a61df3b5ca2c"}.
The domain is [{"args": ["1"], "expected": {"return": "IncompatibleSchemaModificationException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. L.union(R,false)"].

[Original evidence](<receipts/9f9d81fdb51783e06b7e93d04fb0db08194458e0d4be705e2343f14f7f28dbfb.json>).

<a id="claim-22895ce4e5345705a889f055"></a>
**q102** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the ordered pair of input schemas..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "R:[g1, b]:INT32:BINARY"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ca671eedf55e5d8304dbc8867edb428927365da61a6a35552cf6a6d21cb842f1"}.
The domain is [{"args": ["2"], "expected": {"return": "IncompatibleSchemaModificationException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the ordered pair of input schemas."].

[Original evidence](<receipts/c3b4f5a58a71314a3ebaefedb49bd56724a15f52d5523dec8ecabcf212fd646f.json>).

<a id="claim-5c243531df6083d28781516d"></a>
**q103** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Set strict=true for L.union(R,true)..
The recorded intent is preserve, supplied by {"kind": "control", "record": "e342ead44b24a24b78be3aae9803e29d901baade49fa14a57afc5e439d16d1c2"}.
The domain is [{"args": ["3"], "expected": {"return": "IncompatibleSchemaModificationException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Set strict=true for L.union(R,true)."].

[Original evidence](<receipts/fc3b9fe5e7ed0398672f9a0ffc9046cc73f57c1a1391ceafb5edf77e05f96055.json>).

<a id="claim-faa5afe434fcce20eee9c9f6"></a>
**q104** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. For the original call re-read both input schemas after completion or failure. On the merge also look up b by its name and by its position in g..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "L:[g1, b]:BINARY:BINARY|true|OPTIONAL|true|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6029b4e72a6e166bab8ac7592266c2bb41eb0272786b71a8f7aaac1b9dc8ce5a"}.
The domain is [{"args": ["4"], "expected": {"return": "IncompatibleSchemaModificationException|true|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. For the original call re-read both input schemas after completion or failure. On the merge also look up b by its name and by its position in g."].

[Original evidence](<receipts/f441596eaa93339aad468e8adbef2fcb50ebb7dcea66bfdd9236a7403796db8e.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c6618be10393bb6caf7527c8"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

