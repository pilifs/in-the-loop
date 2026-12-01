## Preservation review

- Registered checks [4 established](#claim-4ee8feae0bda7cb1c5011397).
- Control checks [1 established](#claim-6a9faf56657c9c0351413a56).
- Allowed differences [q1](#claim-4ee8feae0bda7cb1c5011397), [q2](#claim-22746da3fb3d7b37b95bc69e), [q4](#claim-1424be51ac9c75d0370e1bf0), [q5](#claim-62498c6d9e4b8340d3a49ed8).
  [q1](#claim-4ee8feae0bda7cb1c5011397) applies {"allowedChanges": [{"expectedNew": {"return": "3,1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c6c5e7ce9fbbec1902410fd74d651ee0c8089d62591c056df55aab56f2f8adf7"}.
  [q2](#claim-22746da3fb3d7b37b95bc69e) applies {"allowedChanges": [{"expectedNew": {"return": "-1,1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2f93a20c41728169085495b85372a2ac13f16db816acc70650e88cf94dfdd154"}.
  [q4](#claim-1424be51ac9c75d0370e1bf0) applies {"allowedChanges": [{"expectedNew": {"return": "Some(3),1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "444fda9d8bda6f932e4db1bb8101abf757735ee4eca9f43dff86d899d0457d43"}.
  [q5](#claim-62498c6d9e4b8340d3a49ed8) applies {"allowedChanges": [{"expectedNew": {"return": "-1,2"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c3912a00506555a68581aa7e106c7a7611b78d5b01ed9a38d00f24b28dc19cfd"}.
- Established [q1](#claim-4ee8feae0bda7cb1c5011397). Search for [1,2] in the vector.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-4ee8feae0bda7cb1c5011397"></a>
**q1** · supplied deployments · established

The observation is Search for [1,2] in the vector..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "3,1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c6c5e7ce9fbbec1902410fd74d651ee0c8089d62591c056df55aab56f2f8adf7"}.
The domain is [{"args": ["1"], "expected": {"return": "IllegalStateException,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Search for [1,2] in the vector."].

[Original evidence](<receipts/50fc4e7a54ac61b489edd551c61eae9e3aa966c4105a7228d33b24ba09b19f10.json>).

<a id="claim-22746da3fb3d7b37b95bc69e"></a>
**q2** · supplied deployments · established

The observation is Reverse only the slice element order to [2,1]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "-1,1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2f93a20c41728169085495b85372a2ac13f16db816acc70650e88cf94dfdd154"}.
The domain is [{"args": ["2"], "expected": {"return": "IllegalStateException,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the slice element order to [2,1]."].

[Original evidence](<receipts/7fc1f1395f61b0a27655452d347f6bc34f7080997847aa73c2c75b7f0849afe9.json>).

<a id="claim-6a9faf56657c9c0351413a56"></a>
**q3** · supplied deployments · established

The observation is Use the ordinary repeatable Vavr List.of(1,2) as slice..
The recorded intent is preserve, supplied by {"kind": "control", "record": "fcc8fec1c2521f607498bb2e6bdf08aa9320df3f556998177cf1220021de65ec"}.
The domain is [{"args": ["3"], "expected": {"return": "3"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the ordinary repeatable Vavr List.of(1,2) as slice."].

[Original evidence](<receipts/c20e9fe1b90c3a5420954347216e7cd272028e8084911ba3aa34e2b291b6fc3e.json>).

<a id="claim-1424be51ac9c75d0370e1bf0"></a>
**q4** · supplied deployments · established

The observation is Use a linear Vavr List receiver with the same five elements and call lastIndexOfSliceOption with a fresh one-shot [1,2]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "Some(3),1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "444fda9d8bda6f932e4db1bb8101abf757735ee4eca9f43dff86d899d0457d43"}.
The domain is [{"args": ["4"], "expected": {"return": "IllegalStateException,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a linear Vavr List receiver with the same five elements and call lastIndexOfSliceOption with a fresh one-shot [1,2]."].

[Original evidence](<receipts/7c8df859e0e3ab89a6671d5e65165a2605065297693e425b170bff8ca9ccfcd0.json>).

<a id="claim-62498c6d9e4b8340d3a49ed8"></a>
**q5** · supplied deployments · established

The observation is Use Vector.empty() as receiver, end 0, and a finite, non-Collection Iterable [7,8] with a fresh recording iterator. Inspect how many next() calls lastIndexOfSlice makes..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "-1,2"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c3912a00506555a68581aa7e106c7a7611b78d5b01ed9a38d00f24b28dc19cfd"}.
The domain is [{"args": ["5"], "expected": {"return": "-1,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Vector.empty() as receiver, end 0, and a finite, non-Collection Iterable [7,8] with a fresh recording iterator. Inspect how many next() calls lastIndexOfSlice makes."].

[Original evidence](<receipts/bd3977235fbe579f804d6be48bc8c12d3f218dec2673ad6747af3112e529365b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-d5733f0f6e23b5359bd2a922"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

