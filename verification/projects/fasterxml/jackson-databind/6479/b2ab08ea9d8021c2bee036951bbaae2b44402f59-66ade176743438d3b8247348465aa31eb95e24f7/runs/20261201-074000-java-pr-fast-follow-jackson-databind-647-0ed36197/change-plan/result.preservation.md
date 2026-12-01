## Preservation review

- Registered checks [3 established](#claim-06a671e7035b635a95cba81c).
- Control checks [1 established](#claim-4636ce79290dcfcffaa6e9f7).
- Allowed differences [q1](#claim-06a671e7035b635a95cba81c), [q4](#claim-58023ca9dba2db681bade651).
  [q1](#claim-06a671e7035b635a95cba81c) applies {"allowedChanges": [{"expectedNew": {"return": "9007199254740993"}, "input": 0}]}. Source {"kind": "selected claim", "record": "03a8f8992b1ed1128a60f139572d15a6394632125d68779d66839f4eda5eef23"}.
  [q4](#claim-58023ca9dba2db681bade651) applies {"allowedChanges": [{"expectedNew": {"return": "9007199254740993,true,9007199254740993"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9dd8d84baeba912671c0cc74a633bf951e51795570217bed40c01f6182427b52"}.
- Established [q1](#claim-06a671e7035b635a95cba81c). Set the counter to `9007199254740993` (2⁵³+1).
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-06a671e7035b635a95cba81c"></a>
**q1** · supplied deployments · established

The observation is Set the counter to `9007199254740993` (2⁵³+1)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "9007199254740993"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "03a8f8992b1ed1128a60f139572d15a6394632125d68779d66839f4eda5eef23"}.
The domain is [{"args": ["1"], "expected": {"return": "9007199254740992"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set the counter to `9007199254740993` (2⁵³+1)."].

[Original evidence](<receipts/ddc5920a5d9ac8fa3125f5206d1b93c4773d7da09077dc24c18fcd827b16c089.json>).

<a id="claim-c49b59af0821a5156d6c0c66"></a>
**q2** · supplied deployments · established

The observation is Change only the counter value to `9007199254740992` (2⁵³)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "a292adcf5203c4fcf512902586631bfcc2cb53ff66427d98493069f240b28c14"}.
The domain is [{"args": ["2"], "expected": {"return": "9007199254740992"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the counter value to `9007199254740992` (2⁵³)."].

[Original evidence](<receipts/bcfe9d40fcdf1ed029c436bbec6d6bf12f178b77fcc63f11322d3ea913227fd4.json>).

<a id="claim-4636ce79290dcfcffaa6e9f7"></a>
**q3** · supplied deployments · established

The observation is Wrap a custom `Number` whose `doubleValue()` is `2.5` and `longValue()` is `2`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "5c87ea3ff25bb77c9c3a094f27119526cb4aec131b40e783f0e4beac0744cd04"}.
The domain is [{"args": ["3"], "expected": {"return": "2.5"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Wrap a custom `Number` whose `doubleValue()` is `2.5` and `longValue()` is `2`."].

[Original evidence](<receipts/9efa55e27b6b1d1224d91351308938e662e1259de6d5b28b01de9712eb05fbde.json>).

<a id="claim-58023ca9dba2db681bade651"></a>
**q4** · supplied deployments · established

The observation is At 2⁵³+1 read the same node via `asDecimal(BigDecimal.ZERO)` and `asDecimalOpt()`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "9007199254740993,true,9007199254740993"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9dd8d84baeba912671c0cc74a633bf951e51795570217bed40c01f6182427b52"}.
The domain is [{"args": ["4"], "expected": {"return": "9007199254740992,true,9007199254740992"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "At 2⁵³+1 read the same node via `asDecimal(BigDecimal.ZERO)` and `asDecimalOpt()`."].

[Original evidence](<receipts/04a20291394bc3b9ba2e71999108eded20721a33a47953fc0f99e9ea0bca19dd.json>).


<a id="entries"></a>
### Public entries

<a id="entry-1884ca1bda5c128abe53172a"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

