## Preservation review

- Registered checks [4 established](#claim-5e07620bc29a9d97e3c872c2).
- Control checks [1 established](#claim-19075740011c85be8909f89c).
- Allowed differences [q1](#claim-5e07620bc29a9d97e3c872c2), [q4](#claim-a0d74e0496713aac46767986).
  [q1](#claim-5e07620bc29a9d97e3c872c2) applies {"allowedChanges": [{"expectedNew": {"return": "[1, 2, 3, 4],false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "594d35ec9336b50e5f9db81217c64e996b4a6446623dc3fcc2c5d76388b5090f"}.
  [q4](#claim-a0d74e0496713aac46767986) applies {"allowedChanges": [{"expectedNew": {"return": "[2, 3, 4],false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ca71239743ea84bdeb6cd1bf8320a42b3c4091cee0e06033c7cf9521a9613b0a"}.
- Established [q1](#claim-5e07620bc29a9d97e3c872c2). Place the probed inner iterator first and the plain list second.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-5e07620bc29a9d97e3c872c2"></a>
**q1** · supplied deployments · established

The observation is Place the probed inner iterator first and the plain list second..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1, 2, 3, 4],false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "594d35ec9336b50e5f9db81217c64e996b4a6446623dc3fcc2c5d76388b5090f"}.
The domain is [{"args": ["1"], "expected": {"return": "[1, 2],false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Place the probed inner iterator first and the plain list second."].

[Original evidence](<receipts/cdfa79a7f189c512e21c7798cc97d5fd9ba9c436e5678c34f8048dedd57a2028.json>).

<a id="claim-3ac6a88c58178cd7d28635e7"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two outer arguments, retaining the same initial probe..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "cd09bff30774d8c1c5e877795a43e89853c503af6e7d2387923c3122f673ac9b"}.
The domain is [{"args": ["2"], "expected": {"return": "[3, 4, 1, 2],false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two outer arguments, retaining the same initial probe."].

[Original evidence](<receipts/0c0c3e11679efd5bb12ee70a35ebc93ecbcdc99400f4f5aa31cc70563e4d5551.json>).

<a id="claim-19075740011c85be8909f89c"></a>
**q3** · supplied deployments · established

The observation is Use the original outer order and leave the inner iterator unprobed..
The recorded intent is preserve, supplied by {"kind": "control", "record": "f4121b9c7171351f3c23c099d5b8589e55f9c85e8c717e83439ca3909b5a6e31"}.
The domain is [{"args": ["3"], "expected": {"return": "[1, 2, 3, 4],false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the original outer order and leave the inner iterator unprobed."].

[Original evidence](<receipts/d2ef136ce4566adc58f28dee954152f4465e00e0f9b0f240f1c5deaf30ad74d3.json>).

<a id="claim-a0d74e0496713aac46767986"></a>
**q4** · supplied deployments · established

The observation is Consume 1 via next() on the fresh inner iterator, then nest it first..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[2, 3, 4],false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ca71239743ea84bdeb6cd1bf8320a42b3c4091cee0e06033c7cf9521a9613b0a"}.
The domain is [{"args": ["4"], "expected": {"return": "[2],false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Consume 1 via next() on the fresh inner iterator, then nest it first."].

[Original evidence](<receipts/52ad9fd8f830feefb0c5bbf89ddee9fddbe58863ded94a888427e6e06d4f8d76.json>).

<a id="claim-aa0ce5aef3b401a474dac8ee"></a>
**q5** · supplied deployments · established

The observation is Fully drain the single-chunk iterator and explicitly see hasNext() return false. Call its instance concat(List.of(3).iterator()) and drain the returned iterator..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4eb65fffa2f0d5be41c336add01d5b2919c938b580c36aebf90b6f4d78ff1af6"}.
The domain is [{"args": ["5"], "expected": {"return": "[],false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Fully drain the single-chunk iterator and explicitly see hasNext() return false. Call its instance concat(List.of(3).iterator()) and drain the returned iterator."].

[Original evidence](<receipts/7d5fb116c4566c96ce2afdf6cae1d933fc378f75586b238818d477aa63dd7917.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b8bf9e949930bbf7540748a1"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

