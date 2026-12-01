## Preservation review

- Registered checks [1 blocked, 3 established](#claim-7c4593a6f46df8bceb61752f).
- Control checks [1 established](#claim-8bd626ba7e49685d0e2f2478).
- Allowed differences [q1](#claim-7c4593a6f46df8bceb61752f), [q2](#claim-ea7b22e2e371ab0252f031e2), [q4](#claim-4ac0dfff499d678507e71393), [q5](#claim-f6c92668c771178fa30eadd2).
  [q1](#claim-7c4593a6f46df8bceb61752f) applies {"allowedChanges": [{"expectedNew": {"return": "3,1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c6c5e7ce9fbbec1902410fd74d651ee0c8089d62591c056df55aab56f2f8adf7"}.
  [q2](#claim-ea7b22e2e371ab0252f031e2) applies {"allowedChanges": [{"expectedNew": {"return": "-1,1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2f93a20c41728169085495b85372a2ac13f16db816acc70650e88cf94dfdd154"}.
  [q4](#claim-4ac0dfff499d678507e71393) applies {"allowedChanges": [{"expectedNew": {"return": "Some(3),1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "444fda9d8bda6f932e4db1bb8101abf757735ee4eca9f43dff86d899d0457d43"}.
  [q5](#claim-f6c92668c771178fa30eadd2) applies {"allowedChanges": [{"expectedNew": {"return": "-1,2"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c3912a00506555a68581aa7e106c7a7611b78d5b01ed9a38d00f24b28dc19cfd"}.
- Established [q1](#claim-7c4593a6f46df8bceb61752f). Search for [1,2] in the vector.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-7c4593a6f46df8bceb61752f"></a>
**q1** · supplied deployments · established

The observation is Search for [1,2] in the vector..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "3,1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c6c5e7ce9fbbec1902410fd74d651ee0c8089d62591c056df55aab56f2f8adf7"}.
The domain is [{"args": ["1"], "expected": {"return": "IllegalStateException,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Search for [1,2] in the vector."].

[Original evidence](<receipts/ff49cab6b4f4408a5fcc799b8645828f6aa0e36f1576bc339e5937f0fae27e2b.json>).

<a id="claim-ea7b22e2e371ab0252f031e2"></a>
**q2** · supplied deployments · established

The observation is Reverse only the slice element order to [2,1]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "-1,1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2f93a20c41728169085495b85372a2ac13f16db816acc70650e88cf94dfdd154"}.
The domain is [{"args": ["2"], "expected": {"return": "IllegalStateException,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the slice element order to [2,1]."].

[Original evidence](<receipts/4c4d40109b235614d05f59a5c033523edacfa1162e4b7856c8d65e9a9f41a36c.json>).

<a id="claim-8bd626ba7e49685d0e2f2478"></a>
**q3** · supplied deployments · established

The observation is Use the ordinary repeatable Vavr List.of(1,2) as slice..
The recorded intent is preserve, supplied by {"kind": "control", "record": "fcc8fec1c2521f607498bb2e6bdf08aa9320df3f556998177cf1220021de65ec"}.
The domain is [{"args": ["3"], "expected": {"return": "3"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the ordinary repeatable Vavr List.of(1,2) as slice."].

[Original evidence](<receipts/c71ac164d45ef6e96237d66ce4880d00553ced957d83f8acdbbf6017bd71189a.json>).

<a id="claim-4ac0dfff499d678507e71393"></a>
**q4** · supplied deployments · established

The observation is Use a linear Vavr List receiver with the same five elements and call lastIndexOfSliceOption with a fresh one-shot [1,2]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "Some(3),1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "444fda9d8bda6f932e4db1bb8101abf757735ee4eca9f43dff86d899d0457d43"}.
The domain is [{"args": ["4"], "expected": {"return": "IllegalStateException,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a linear Vavr List receiver with the same five elements and call lastIndexOfSliceOption with a fresh one-shot [1,2]."].

[Original evidence](<receipts/0c239400dd111b8a1f225947e473ee0c8bee1a1566bf742673ba4484505b8499.json>).

<a id="claim-f6c92668c771178fa30eadd2"></a>
**q5** · supplied deployments · blocked

The observation is Use Vector.empty() as receiver, end 0, and a finite, non-Collection Iterable [7,8] with a fresh recording iterator. Inspect how many next() calls lastIndexOfSlice makes..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "-1,2"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c3912a00506555a68581aa7e106c7a7611b78d5b01ed9a38d00f24b28dc19cfd"}.
The domain is [{"args": ["5"], "expected": {"return": "-1,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Vector.empty() as receiver, end 0, and a finite, non-Collection Iterable [7,8] with a fresh recording iterator. Inspect how many next() calls lastIndexOfSlice makes."].
First missing evidence: 0.

[Original evidence](<receipts/e79f4a709a6edd0acaef20cc77e845285d20970503e2926d33b5bdce78ce0246.json>).


<a id="entries"></a>
### Public entries

<a id="entry-f9dcff754c218d889bc92b31"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

