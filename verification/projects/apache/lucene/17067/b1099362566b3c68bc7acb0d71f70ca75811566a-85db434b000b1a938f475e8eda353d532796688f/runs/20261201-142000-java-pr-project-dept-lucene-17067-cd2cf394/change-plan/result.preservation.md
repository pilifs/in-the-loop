## Preservation review

- Registered checks [4 established](#claim-a752d8996d40e49da859a866).
- Control checks [1 established](#claim-c5a44ca8e0c5fc1ecf0cb64c).
- Allowed differences [q1](#claim-a752d8996d40e49da859a866), [q2](#claim-4e4414f092760eb9b05c06ff), [q4](#claim-772b7a48d6a855c73b657785).
  [q1](#claim-a752d8996d40e49da859a866) applies {"allowedChanges": [{"expectedNew": {"return": "[1.0, 2.0, 77.0]|2.0|[bulk[0, 1]]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "bbb221432e2c3b72ba522f526ae2b65abd2428ec3a07bf249c8895cb53f4128d"}.
  [q2](#claim-4e4414f092760eb9b05c06ff) applies {"allowedChanges": [{"expectedNew": {"return": "[2.0, 1.0, 77.0]|2.0|[bulk[1, 0]]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "fef8203c435c214f1256ce561a6a88b282e7838aeb1444cc121af54f8ff2b249"}.
  [q4](#claim-772b7a48d6a855c73b657785) applies {"allowedChanges": [{"expectedNew": {"return": "[1.0, -1.0, 77.0]|1.0|[bulk[0]]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b8f44919a1d49671b017c3ca119a4d345e922c32db97385c05ecbb311cc73a8c"}.
- Established [q1](#claim-a752d8996d40e49da859a866). Nodes [0,1], numNodes=2, scores initially [-1,-1,77].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a752d8996d40e49da859a866"></a>
**q1** · supplied deployments · established

The observation is Nodes [0,1], numNodes=2, scores initially [-1,-1,77]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1.0, 2.0, 77.0]|2.0|[bulk[0, 1]]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "bbb221432e2c3b72ba522f526ae2b65abd2428ec3a07bf249c8895cb53f4128d"}.
The domain is [{"args": ["1"], "expected": {"return": "[1.0, 2.0, 77.0]|2.0|[score0, score1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Nodes [0,1], numNodes=2, scores initially [-1,-1,77]."].

[Original evidence](<receipts/517f02c7732f15111f0ce01d8b85de81e45e3d08a6829a98669a8bdfd1c3fd44.json>).

<a id="claim-4e4414f092760eb9b05c06ff"></a>
**q2** · supplied deployments · established

The observation is Reverse only the nodes to [1,0]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[2.0, 1.0, 77.0]|2.0|[bulk[1, 0]]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "fef8203c435c214f1256ce561a6a88b282e7838aeb1444cc121af54f8ff2b249"}.
The domain is [{"args": ["2"], "expected": {"return": "[2.0, 1.0, 77.0]|2.0|[score1, score0]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the nodes to [1,0]."].

[Original evidence](<receipts/722bf04ff41a5e415a86c71027d6caeb426fb750e8670a5a29183407a5209223.json>).

<a id="claim-c5a44ca8e0c5fc1ecf0cb64c"></a>
**q3** · supplied deployments · established

The observation is Call score(1) directly..
The recorded intent is preserve, supplied by {"kind": "control", "record": "d3f30f7cac5f693b91ef5c7b7f85dc7aecde2f8d1991c69ff03a25d980287a7a"}.
The domain is [{"args": ["3"], "expected": {"return": "2.0|[score1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call score(1) directly."].

[Original evidence](<receipts/8fdfb3eed207af54a84758cf3a6db5d800f3d55a120f8eaff92d093525af22fb.json>).

<a id="claim-772b7a48d6a855c73b657785"></a>
**q4** · supplied deployments · established

The observation is Keep [0,1] but pass numNodes=1. Read back the full destination and the maximum..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1.0, -1.0, 77.0]|1.0|[bulk[0]]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b8f44919a1d49671b017c3ca119a4d345e922c32db97385c05ecbb311cc73a8c"}.
The domain is [{"args": ["4"], "expected": {"return": "[1.0, -1.0, 77.0]|1.0|[score0]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep [0,1] but pass numNodes=1. Read back the full destination and the maximum."].

[Original evidence](<receipts/93b6b2a1f41d820ed467026f26fd374e0784a7aae630253bd57ff62c441b092a.json>).

<a id="claim-2f890b7ed324fcd66082f378"></a>
**q5** · supplied deployments · established

The observation is Through the public fixed-target float-array overload of the same wrapper supply a FlatVectorsScorer whose return implements RandomVectorScorer directly, outside the nested AbstractRandomVectorScorer base class..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "eb5b0224885f0d54a85093e9d2a227a7706d06f6c50fc947e3f54fc03f560318"}.
The domain is [{"args": ["5"], "expected": {"return": "ClassCastException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Through the public fixed-target float-array overload of the same wrapper supply a FlatVectorsScorer whose return implements RandomVectorScorer directly, outside the nested AbstractRandomVectorScorer base class."].

[Original evidence](<receipts/9a1787dc5953dce93de91428b30b6c07fc00813b581d5522d33b27b58e500702.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8b67ac4c0df7a08fa8def878"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

