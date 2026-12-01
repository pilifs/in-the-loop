## Preservation review

- Registered checks [3 established](#claim-317ebb3911a5a27ef39834eb).
- Control checks [1 established](#claim-1fb536408e1a8dd445e1f2b3).
- Allowed differences [q1](#claim-317ebb3911a5a27ef39834eb), [q2](#claim-43f79ed13c925ea2844318a6), [q4](#claim-15a60cfdb663b98d9e5f7ca0).
  [q1](#claim-317ebb3911a5a27ef39834eb) applies {"allowedChanges": [{"expectedNew": {"return": "2|2|3,8|[9, 1, 2]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ffefde98ade12d3edadf60c0ab15f1c7af22af49367de3cbc52ba5165416398d"}.
  [q2](#claim-43f79ed13c925ea2844318a6) applies {"allowedChanges": [{"expectedNew": {"return": "2|2|3,8|[9, 2, 1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6a4cb80ba471069b65b0e36592593233fd184d09b2e23e1a09c1eccae88a26e4"}.
  [q4](#claim-15a60cfdb663b98d9e5f7ca0) applies {"allowedChanges": [{"expectedNew": {"return": "[9, 1, 2, 7]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6ed11e2bad7e622aeb2ffccb8dd56368bc30e2461dfe2203a5e347757843cc26"}.
- Established [q1](#claim-317ebb3911a5a27ef39834eb). One source [1,2] at destination position 1
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-317ebb3911a5a27ef39834eb"></a>
**q1** · supplied deployments · established

The observation is One source [1,2] at destination position 1.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2|2|3,8|[9, 1, 2]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ffefde98ade12d3edadf60c0ab15f1c7af22af49367de3cbc52ba5165416398d"}.
The domain is [{"args": ["1"], "expected": {"return": "2|2|0,3|[9, 1, 2]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "One source [1,2] at destination position 1"].

[Original evidence](<receipts/4ec298c0e876c3829c604bede8e37161b3711fe07e276790cfbea1ba678f2117.json>).

<a id="claim-43f79ed13c925ea2844318a6"></a>
**q2** · supplied deployments · established

The observation is Reverse only the source bytes to [2,1].
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2|2|3,8|[9, 2, 1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6a4cb80ba471069b65b0e36592593233fd184d09b2e23e1a09c1eccae88a26e4"}.
The domain is [{"args": ["2"], "expected": {"return": "2|2|0,3|[9, 2, 1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the source bytes to [2,1]"].

[Original evidence](<receipts/5b7cf79090e7e7e24c7b4002e73c025336bd772c4cec00917f4872afa12d9692.json>).

<a id="claim-1fb536408e1a8dd445e1f2b3"></a>
**q3** · supplied deployments · established

The observation is Keep the payload [1,2], split into two one-byte sources.
The recorded intent is preserve, supplied by {"kind": "control", "record": "36e0a991add6f5624120ec109b41b384675990b8f6da98e238985a978a19a181"}.
The domain is [{"args": ["3"], "expected": {"return": "2|2|3,8|[9, 1, 2]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the payload [1,2], split into two one-byte sources"].

[Original evidence](<receipts/f46e3a9b778f8e7ca26a03397481ce60ba77cb663f239f9bceeed4897c8e745a.json>).

<a id="claim-15a60cfdb663b98d9e5f7ca0"></a>
**q4** · supplied deployments · established

The observation is Following the intent read, put byte 7 then flip once and drain via ByteBuffer.get().
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[9, 1, 2, 7]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6ed11e2bad7e622aeb2ffccb8dd56368bc30e2461dfe2203a5e347757843cc26"}.
The domain is [{"args": ["4"], "expected": {"return": "[7]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Following the intent read, put byte 7 then flip once and drain via ByteBuffer.get()"].

[Original evidence](<receipts/e5c2695243b287f2ac487c0c729a85b32741e2fb4b8b6e2ad3642bf9154d6c90.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8217e3d7fcfa50e11eff8856"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

