## Preservation review

- Registered checks [1 established, 2 refuted](#claim-cce3448f1599983d7736ff94).
- Control checks [1 established](#claim-200ec316262937d8ea14447f).
- Allowed differences [q1](#claim-cce3448f1599983d7736ff94), [q2](#claim-04c69e39a96d7b56d35ddcea).
  [q1](#claim-cce3448f1599983d7736ff94) applies {"allowedChanges": [{"expectedNew": {"return": "[A-in, A-out, after]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4378011e129d3874c537b5bf7ec6b041d500fa2fc77f0ee6625d3947bd321581"}.
  [q2](#claim-04c69e39a96d7b56d35ddcea) applies {"allowedChanges": [{"expectedNew": {"return": "[B, A-in, A-out, after]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "50191d08c28e91aed30b702a448525e232f255818d13c1a1292f203274b96cf5"}.
- Established [q4](#claim-1d5ba463d8d682a5db7f30f7). Move the cancellation into the test body between markers T-in and T-out. Keep both before callbacks non-cancelling and the same cleanup.
- Refuted [q1](#claim-cce3448f1599983d7736ff94). Input ["1"] gave {"return": "[A-in, A-out, B, test, after]"} on the parent and {"return": "[A-in, A-out]"} on the landing runtime.
- Refuted [q2](#claim-04c69e39a96d7b56d35ddcea). Input ["2"] gave {"return": "[B, A-in, A-out, test, after]"} on the parent and {"return": "[B, A-in, A-out]"} on the landing runtime.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-cce3448f1599983d7736ff94"></a>
**q1** · supplied deployments · refuted

The observation is Register A then B..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[A-in, A-out, after]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4378011e129d3874c537b5bf7ec6b041d500fa2fc77f0ee6625d3947bd321581"}.
The domain is [{"args": ["1"], "expected": {"return": "[A-in, A-out, B, test, after]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Register A then B."].
Witness: {"arguments": ["1"], "expected": {"return": "[A-in, A-out, B, test, after]"}, "id": "68d6fb4507e0c8004343724d72b8f044ca692df00f3d68a23f1e60f67b2ef1ff", "input": 0, "intendedChange": {"return": "[A-in, A-out, after]"}, "new": {"return": "[A-in, A-out]"}, "old": {"return": "[A-in, A-out, B, test, after]"}, "status": "refuted"}.

[Original evidence](<receipts/5047c750acbb79787ed3efc8c3bf79d49e6237fac8c837cff42f3636a6c38680.json>).

<a id="claim-04c69e39a96d7b56d35ddcea"></a>
**q2** · supplied deployments · refuted

The observation is Reverse only the @ExtendWith registration order to B then A..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[B, A-in, A-out, after]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "50191d08c28e91aed30b702a448525e232f255818d13c1a1292f203274b96cf5"}.
The domain is [{"args": ["2"], "expected": {"return": "[B, A-in, A-out, test, after]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the @ExtendWith registration order to B then A."].
Witness: {"arguments": ["2"], "expected": {"return": "[B, A-in, A-out, test, after]"}, "id": "3ec6a42b5ecfba7726c1af5d931be0098e35cd5f2808ceee3609e0b8ce962e82", "input": 0, "intendedChange": {"return": "[B, A-in, A-out, after]"}, "new": {"return": "[B, A-in, A-out]"}, "old": {"return": "[B, A-in, A-out, test, after]"}, "status": "refuted"}.

[Original evidence](<receipts/852af2ae4b706c51ee18860069c6f44c559502498ae68ca955ece3ce7616fb62.json>).

<a id="claim-200ec316262937d8ea14447f"></a>
**q3** · supplied deployments · established

The observation is Use the A-then-B registration with A recording the same two markers but leaving the token untouched..
The recorded intent is preserve, supplied by {"kind": "control", "record": "76dce1565845d88c5b6ac4a100792f7529d1f7d084cf96b401cd450b73973873"}.
The domain is [{"args": ["3"], "expected": {"return": "[A-in, A-out, B, test, after]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the A-then-B registration with A recording the same two markers but leaving the token untouched."].

[Original evidence](<receipts/5b24481ba6ed249771ca4ed08f1e499210e40a8837181b01721503fa86e03907.json>).

<a id="claim-1d5ba463d8d682a5db7f30f7"></a>
**q4** · supplied deployments · established

The observation is Move the cancellation into the test body between markers T-in and T-out. Keep both before callbacks non-cancelling and the same cleanup..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "c614a70419c7415cd5b717ce1f6668894d2debf9fd7054a4259a132abdbed94c"}.
The domain is [{"args": ["4"], "expected": {"return": "[A-in, A-out, B, T-in, T-out, after]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Move the cancellation into the test body between markers T-in and T-out. Keep both before callbacks non-cancelling and the same cleanup."].

[Original evidence](<receipts/1c32f80f105766895cb4caea64eb4e7e11388e0083e2a30fe7ca301f02f71422.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b369dc08029b0636c08f594f"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

