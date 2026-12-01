## Preservation review

- Registered checks [3 established](#claim-260ebc1f141c2909d593f203).
- Control checks [1 established](#claim-083038904a8d1cf612836d28).
- Allowed differences [q1](#claim-260ebc1f141c2909d593f203), [q4](#claim-800b2926de6c1b9fa416cf2a).
  [q1](#claim-260ebc1f141c2909d593f203) applies {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "7222dcd073f5167b2e0199532416bdfa9b288058e06394fa6d0c2277a475248a"}.
  [q4](#claim-800b2926de6c1b9fa416cf2a) applies {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d26d8f544ea22f566c10975f0f10ab4888bb1ff4226dc80a7feb226f78f57cbe"}.
- Established [q1](#claim-260ebc1f141c2909d593f203). Read `{"a":1,"b":2}`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-260ebc1f141c2909d593f203"></a>
**q1** · supplied deployments · established

The observation is Read `{"a":1,"b":2}`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "7222dcd073f5167b2e0199532416bdfa9b288058e06394fa6d0c2277a475248a"}.
The domain is [{"args": ["1"], "expected": {"return": "[START_OBJECT, 2, END_OBJECT, EOF]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Read `{\"a\":1,\"b\":2}`."].

[Original evidence](<receipts/94dbce56bcbb18db26f0d875d48d825646c3f8254270196eb3863bd2bb9dd496.json>).

<a id="claim-0c27d36a0a5bf1e982030241"></a>
**q2** · supplied deployments · established

The observation is Reverse only input member order to `{"b":2,"a":1}`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "29b13b7bf86b51faa64bda2cc17cbbd6cd94994db1dbfcbd77777e8570599dbb"}.
The domain is [{"args": ["2"], "expected": {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only input member order to `{\"b\":2,\"a\":1}`."].

[Original evidence](<receipts/d8d775c2cb91f9905d9a85452c009229cc0b3bf4b90783f0dbe0866b946ec011.json>).

<a id="claim-083038904a8d1cf612836d28"></a>
**q3** · supplied deployments · established

The observation is For the original object use `INCLUDE_ALL_AND_PATH`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "6444df7e21d5e22d5153085ff5980e901b30326c84013af954ef036d3d89fa01"}.
The domain is [{"args": ["3"], "expected": {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "For the original object use `INCLUDE_ALL_AND_PATH`."].

[Original evidence](<receipts/32de14f0bc34fd9620fdf4ec1cfbd9eae6e06e344be7e9d0cd3bd0cb370fe0e8.json>).

<a id="claim-800b2926de6c1b9fa416cf2a"></a>
**q4** · supplied deployments · established

The observation is Copy the original-order filtered events in order to a real in-memory JSON generator and parse the output again..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[START_OBJECT, b, 2, END_OBJECT, EOF]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d26d8f544ea22f566c10975f0f10ab4888bb1ff4226dc80a7feb226f78f57cbe"}.
The domain is [{"args": ["4"], "expected": {"return": "writer rejected"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Copy the original-order filtered events in order to a real in-memory JSON generator and parse the output again."].

[Original evidence](<receipts/10063fa1cb8033c83e4c74074268fcb5a3df2ae2464fd1f8091e561245cb48da.json>).


<a id="entries"></a>
### Public entries

<a id="entry-09d4797c111dbb4fbd043008"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

