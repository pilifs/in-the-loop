## Preservation review

- Registered checks [3 established](#claim-c5209806e32e285b1f135796).
- Control checks [2 established](#claim-bcdb2a80f9a9dcf51e6b3319).
- Allowed differences [q1](#claim-c5209806e32e285b1f135796), [q2](#claim-a8b9438e80a3f79d5956c029), [q3](#claim-bcdb2a80f9a9dcf51e6b3319), [q4](#claim-10469a7c4676c6e9a9e715b2).
  [q1](#claim-c5209806e32e285b1f135796) applies {"allowedChanges": [{"expectedNew": {"return": "pass,pass,assertion,pass|c=[B, A]/b=[A, C]/a=[C, B]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "8286d469a43e23e9c0d86a887ed3a20eff2c45aa4d7eef3e970bee9cb0727b55"}.
  [q2](#claim-a8b9438e80a3f79d5956c029) applies {"allowedChanges": [{"expectedNew": {"return": "pass,pass,pass,pass|a=[B, C]/b=[A, C]/c=[A, B]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "010254405adf49ab7bd5ff4afcc0b2faab3bac3408383563c8f0a2568a9ceca0"}.
  [q3](#claim-bcdb2a80f9a9dcf51e6b3319) applies {"allowedChanges": [{"expectedNew": {"return": "pass,pass,pass,pass|c=[B, A]/b=[C, A]/a=[C, B]"}, "input": 0}]}. Source {"kind": "control", "record": "b231f301c35961ed4c7141b07e8e1128e9ecdc3a6262bd8319c9afc4e0d61079"}.
  [q4](#claim-10469a7c4676c6e9a9e715b2) applies {"allowedChanges": [{"expectedNew": {"return": "pass,pass,pass,pass|a=[B, C]/b=[A, C]/c=[A, B]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6a53fa49119e474ed460da8b05b8bcf60f9ddc08ee6c4f47ba893217eed4aa02"}.
- Established [q1](#claim-c5209806e32e285b1f135796). Samples `[C,B,A]`, diagnostic map
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-c5209806e32e285b1f135796"></a>
**q1** · supplied deployments · established

The observation is Samples `[C,B,A]`, diagnostic map.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "pass,pass,assertion,pass|c=[B, A]/b=[A, C]/a=[C, B]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8286d469a43e23e9c0d86a887ed3a20eff2c45aa4d7eef3e970bee9cb0727b55"}.
The domain is [{"args": ["1"], "expected": {"return": "pass,absent,absent,absent|c=[B, A]/b=[A, C]/a=[C, B]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Samples `[C,B,A]`, diagnostic map"].

[Original evidence](<receipts/925f8f1a427e945350e06d78b5d466225bb4b65d32c930c6a3a9a7e8f866c492.json>).

<a id="claim-a8b9438e80a3f79d5956c029"></a>
**q2** · supplied deployments · established

The observation is Reverse only the three used sample entries to `[A,B,C]`.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "pass,pass,pass,pass|a=[B, C]/b=[A, C]/c=[A, B]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "010254405adf49ab7bd5ff4afcc0b2faab3bac3408383563c8f0a2568a9ceca0"}.
The domain is [{"args": ["2"], "expected": {"return": "pass,absent,absent,absent|a=[B, C]/b=[A, C]/c=[A, B]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the three used sample entries to `[A,B,C]`"].

[Original evidence](<receipts/198439a5fae139cf41c96a382d37665a3a74ebf8b4b67494d9537a273a35db7a.json>).

<a id="claim-bcdb2a80f9a9dcf51e6b3319"></a>
**q3** · supplied deployments · established

The observation is Original samples, ordinary `LinkedHashMap` with no sorting on removal.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "pass,pass,pass,pass|c=[B, A]/b=[C, A]/a=[C, B]"}, "input": 0}]}, supplied by {"kind": "control", "record": "b231f301c35961ed4c7141b07e8e1128e9ecdc3a6262bd8319c9afc4e0d61079"}.
The domain is [{"args": ["3"], "expected": {"return": "pass,absent,absent,absent|c=[B, A]/b=[C, A]/a=[C, B]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Original samples, ordinary `LinkedHashMap` with no sorting on removal"].

[Original evidence](<receipts/51b71a4f20539340367b47c3b47b75ecc1ccc168c67b4d540d5c3797db29843a.json>).

<a id="claim-10469a7c4676c6e9a9e715b2"></a>
**q4** · supplied deployments · established

The observation is Original input order, but a `TreeMap` generator that declares ascending key order in `order`.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "pass,pass,pass,pass|a=[B, C]/b=[A, C]/c=[A, B]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6a53fa49119e474ed460da8b05b8bcf60f9ddc08ee6c4f47ba893217eed4aa02"}.
The domain is [{"args": ["4"], "expected": {"return": "pass,absent,absent,absent|a=[B, C]/b=[A, C]/c=[A, B]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Original input order, but a `TreeMap` generator that declares ascending key order in `order`"].

[Original evidence](<receipts/5b155638ac3868138956ce6d0c32c3981f4a526880e98f5da7f5359934eab1d5.json>).

<a id="claim-cbed4f131cc06e16d648d8a4"></a>
**q5** · supplied deployments · established

The observation is Remove B from a fresh ordinary LinkedHashMap made by the public test generator with C, B, A in insertion order..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7f5fb839f51ca87e3fa940a71437a5a16db3718087a7b5274fd8f81d7b63eb27"}.
The domain is [{"args": ["5"], "expected": {"return": "b|[C=c, A=a]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Remove B from a fresh ordinary LinkedHashMap made by the public test generator with C, B, A in insertion order."].

[Original evidence](<receipts/b1ec58c266a243993d76d5d17c6b957b64dd043723c85ff688c442bbffac8301.json>).


<a id="entries"></a>
### Public entries

<a id="entry-d2df76322212487721d7d661"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

