## Preservation review

- Registered checks [2 established, 2 refuted](#claim-915aaa1ef3d363a58c2eca49).
- Control checks [1 established](#claim-62c3f4168a38545be3a84cfe).
- Allowed differences [q1](#claim-915aaa1ef3d363a58c2eca49), [q2](#claim-b88cca2b6149ee4fe574bf96), [q5](#claim-55c6ac909791564d6efbb6e8).
  [q1](#claim-915aaa1ef3d363a58c2eca49) applies {"allowedChanges": [{"expectedNew": {"return": "[A-in, A-out, after]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4378011e129d3874c537b5bf7ec6b041d500fa2fc77f0ee6625d3947bd321581"}.
  [q2](#claim-b88cca2b6149ee4fe574bf96) applies {"allowedChanges": [{"expectedNew": {"return": "[B, A-in, A-out, after]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "50191d08c28e91aed30b702a448525e232f255818d13c1a1292f203274b96cf5"}.
  [q5](#claim-55c6ac909791564d6efbb6e8) applies {"allowedChanges": [{"expectedNew": {"return": "[A-in, A-out, after-callback]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a476a936dba37b0a6ace1986ab3d7790e7964ea81a4305ef6fe92d88f046f44c"}.
- Established [q4](#claim-7bb36964ba6d4ce1b7acd419). Move the cancellation into the test body between markers T-in and T-out. Keep both before callbacks non-cancelling and the same cleanup.
- Refuted [q1](#claim-915aaa1ef3d363a58c2eca49). Input ["1"] gave {"return": "[A-in, A-out, B, test, after]"} on the parent and {"return": "[A-in, A-out]"} on the landing runtime.
- Refuted [q2](#claim-b88cca2b6149ee4fe574bf96). Input ["2"] gave {"return": "[B, A-in, A-out, test, after]"} on the parent and {"return": "[B, A-in, A-out]"} on the landing runtime.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-915aaa1ef3d363a58c2eca49"></a>
**q1** · supplied deployments · refuted

The observation is Register A then B..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[A-in, A-out, after]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4378011e129d3874c537b5bf7ec6b041d500fa2fc77f0ee6625d3947bd321581"}.
The domain is [{"args": ["1"], "expected": {"return": "[A-in, A-out, B, test, after]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Register A then B."].
Witness: {"arguments": ["1"], "expected": {"return": "[A-in, A-out, B, test, after]"}, "id": "3f827b90f2c09ef673323a922b5d3879b5e6b090fe609528b8fb831b998eb947", "input": 0, "intendedChange": {"return": "[A-in, A-out, after]"}, "new": {"return": "[A-in, A-out]"}, "old": {"return": "[A-in, A-out, B, test, after]"}, "status": "refuted"}.

[Original evidence](<receipts/5b8f169d56df35356b2797fac039ed853d2749e3aa1ada508ec318be20698ca4.json>).

<a id="claim-b88cca2b6149ee4fe574bf96"></a>
**q2** · supplied deployments · refuted

The observation is Reverse only the @ExtendWith registration order to B then A..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[B, A-in, A-out, after]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "50191d08c28e91aed30b702a448525e232f255818d13c1a1292f203274b96cf5"}.
The domain is [{"args": ["2"], "expected": {"return": "[B, A-in, A-out, test, after]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the @ExtendWith registration order to B then A."].
Witness: {"arguments": ["2"], "expected": {"return": "[B, A-in, A-out, test, after]"}, "id": "23aa583dbac8f18609d0f6002a2c297c3e028bd8f47ea1c2306f1a2b0e926ff3", "input": 0, "intendedChange": {"return": "[B, A-in, A-out, after]"}, "new": {"return": "[B, A-in, A-out]"}, "old": {"return": "[B, A-in, A-out, test, after]"}, "status": "refuted"}.

[Original evidence](<receipts/e8364874198958658f171922860e048f68ff3f3654f60c60540742ec643c66fc.json>).

<a id="claim-62c3f4168a38545be3a84cfe"></a>
**q3** · supplied deployments · established

The observation is Use the A-then-B registration with A recording the same two markers but leaving the token untouched..
The recorded intent is preserve, supplied by {"kind": "control", "record": "76dce1565845d88c5b6ac4a100792f7529d1f7d084cf96b401cd450b73973873"}.
The domain is [{"args": ["3"], "expected": {"return": "[A-in, A-out, B, test, after]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the A-then-B registration with A recording the same two markers but leaving the token untouched."].

[Original evidence](<receipts/c336dbdbf8a35b28591cb0c85c29e220128e3fd64044ffae1564be9147b86e77.json>).

<a id="claim-7bb36964ba6d4ce1b7acd419"></a>
**q4** · supplied deployments · established

The observation is Move the cancellation into the test body between markers T-in and T-out. Keep both before callbacks non-cancelling and the same cleanup..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "c614a70419c7415cd5b717ce1f6668894d2debf9fd7054a4259a132abdbed94c"}.
The domain is [{"args": ["4"], "expected": {"return": "[A-in, A-out, B, T-in, T-out, after]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Move the cancellation into the test body between markers T-in and T-out. Keep both before callbacks non-cancelling and the same cleanup."].

[Original evidence](<receipts/f6890a3274aeb60bb1ad4b9585d3b71006c0419c46723cf1067cac0ed397e8cd.json>).

<a id="claim-55c6ac909791564d6efbb6e8"></a>
**q5** · supplied deployments · established

The observation is The A-then-B cancellation history, with an AfterEachCallback on the same extension A and a separately observable annotated AfterEach method..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[A-in, A-out, after-callback]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a476a936dba37b0a6ace1986ab3d7790e7964ea81a4305ef6fe92d88f046f44c"}.
The domain is [{"args": ["5"], "expected": {"return": "[A-in, A-out, B, test, after, after-callback]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "The A-then-B cancellation history, with an AfterEachCallback on the same extension A and a separately observable annotated AfterEach method."].

[Original evidence](<receipts/018c47903df32d464a72361f38b7220bdc9311bb40c53a58308f46cd9a8c3861.json>).


<a id="entries"></a>
### Public entries

<a id="entry-51cfc1da3e4f790fb09f84d9"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

