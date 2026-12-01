## Preservation review

- Registered checks [3 established](#claim-5efb712eec74c0d5e9c3839e).
- Control checks [1 established](#claim-87e531b753bb57ac4a0eaf72).
- Allowed differences [q1](#claim-5efb712eec74c0d5e9c3839e), [q4](#claim-1033004168fdeb593851e9aa).
  [q1](#claim-5efb712eec74c0d5e9c3839e) applies {"allowedChanges": [{"expectedNew": {"return": "false|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4ef03715459706c0b48a20e0e3f08083586a152db88ce5925358330fdb923eb0"}.
  [q4](#claim-1033004168fdeb593851e9aa) applies {"allowedChanges": [{"expectedNew": {"return": "false|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "dffc693419ae7c76c09445b99478d9d0a1906c9b4a66ffa9c160ab833bb77ebd"}.
- Established [q1](#claim-5efb712eec74c0d5e9c3839e). Perform B then M.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-5efb712eec74c0d5e9c3839e"></a>
**q1** · supplied deployments · established

The observation is Perform B then M..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4ef03715459706c0b48a20e0e3f08083586a152db88ce5925358330fdb923eb0"}.
The domain is [{"args": ["1"], "expected": {"return": "true|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Perform B then M."].

[Original evidence](<receipts/8f57270d26d7e3996635c1f8c82585dbf7f88131deba2ec540695d4795d3c7b5.json>).

<a id="claim-2786f482615186f362f54d8c"></a>
**q2** · supplied deployments · established

The observation is Reverse only the operations to M then B..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "96356e437e9f74fec5da2f86811df8b59527f31b0a6c84ca3b1d325f061a93b2"}.
The domain is [{"args": ["2"], "expected": {"return": "true|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the operations to M then B."].

[Original evidence](<receipts/e3ab111d7aafceb6359e4ca2236f9f0707d90f80389a23d4acab47e60ba18e25.json>).

<a id="claim-87e531b753bb57ac4a0eaf72"></a>
**q3** · supplied deployments · established

The observation is Perform B then M but test a concrete org.example.api.Controller fixture..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7efc7f0726b43b6d5b2e4b618d59488e2d1b6a9adc14759d0402a566be2c0643"}.
The domain is [{"args": ["3"], "expected": {"return": "true|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Perform B then M but test a concrete org.example.api.Controller fixture."].

[Original evidence](<receipts/f658a0e5582298b3976cbe9801d49122646667258b8dc2937d6030614bec7931.json>).

<a id="claim-1033004168fdeb593851e9aa"></a>
**q4** · supplied deployments · established

The observation is With B then M use a fresh second builder mutation assignableType(Runnable.class). Test a fixture outside both packages implementing Runnable against the same p and a new build..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "dffc693419ae7c76c09445b99478d9d0a1906c9b4a66ffa9c160ab833bb77ebd"}.
The domain is [{"args": ["4"], "expected": {"return": "true|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "With B then M use a fresh second builder mutation assignableType(Runnable.class). Test a fixture outside both packages implementing Runnable against the same p and a new build."].

[Original evidence](<receipts/d2624e5257eb41aaf6b045ab500daf5372e7dbb8d97c8cef9adccc348b61f9a1.json>).


<a id="entries"></a>
### Public entries

<a id="entry-de90832fda172caff83f9768"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

