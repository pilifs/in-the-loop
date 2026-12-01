## Preservation review

- Registered checks [3 established](#claim-097b769bb84a0a154149bed1).
- Control checks [1 established](#claim-4ec9afcdc750b99a51bc3aa6).
- Allowed differences [q1](#claim-097b769bb84a0a154149bed1), [q2](#claim-df75b06373f4d6b1564802c5), [q4](#claim-6c58f32ac3a03e6b6ed1ed3c).
  [q1](#claim-097b769bb84a0a154149bed1) applies {"allowedChanges": [{"expectedNew": {"return": "[C, B, A]|c|[a]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "889b46bf66073f3f9779c1cb0342a5dc88e14729de68b5d1eea0f60c6eed11d9"}.
  [q2](#claim-df75b06373f4d6b1564802c5) applies {"allowedChanges": [{"expectedNew": {"return": "[A, B, C]|a|[c]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "8cf4bd01733dd56601bcedd613ab3067dde75a3d1aa08942dc0268a8443f26e2"}.
  [q4](#claim-6c58f32ac3a03e6b6ed1ed3c) applies {"allowedChanges": [{"expectedNew": {"return": "[C, B, A]|c|[b, a]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "7629d36ec4f05a60aeb9073bd2693ec7ffe539c932c4ece7ce09df02e217b589"}.
- Established [q1](#claim-097b769bb84a0a154149bed1). Register [A,B,C].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-097b769bb84a0a154149bed1"></a>
**q1** · supplied deployments · established

The observation is Register [A,B,C]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[C, B, A]|c|[a]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "889b46bf66073f3f9779c1cb0342a5dc88e14729de68b5d1eea0f60c6eed11d9"}.
The domain is [{"args": ["1"], "expected": {"return": "[C]|c|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Register [A,B,C]."].

[Original evidence](<receipts/8baac080ea381b4c083fea6f30247dc541c71e0af606a79cf6bbaf0f2a4d7d7f.json>).

<a id="claim-df75b06373f4d6b1564802c5"></a>
**q2** · supplied deployments · established

The observation is Reverse only registration to [C,B,A]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[A, B, C]|a|[c]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8cf4bd01733dd56601bcedd613ab3067dde75a3d1aa08942dc0268a8443f26e2"}.
The domain is [{"args": ["2"], "expected": {"return": "[A]|a|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only registration to [C,B,A]."].

[Original evidence](<receipts/cb193bba49c9afd041399478d09152fc4bb9fb73093300acd8713de3ea1772f2.json>).

<a id="claim-4ec9afcdc750b99a51bc3aa6"></a>
**q3** · supplied deployments · established

The observation is All three destroy callbacks succeed, registered [A,B,C]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "d169bab5f7e20ba554b4f8f899dd479f580dd84e8c57369320afaee0b87565be"}.
The domain is [{"args": ["3"], "expected": {"return": "[C, B, A]|ok"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "All three destroy callbacks succeed, registered [A,B,C]."].

[Original evidence](<receipts/2b7b3aeb29544a0429a0c434e3b68f93d6affb93517acbe8eae00093bcd79f71.json>).

<a id="claim-6c58f32ac3a03e6b6ed1ed3c"></a>
**q4** · supplied deployments · established

The observation is For [A,B,C] let all three throw distinct exceptions a,b,c. Also check the actual suppression array's object identities..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[C, B, A]|c|[b, a]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "7629d36ec4f05a60aeb9073bd2693ec7ffe539c932c4ece7ce09df02e217b589"}.
The domain is [{"args": ["4"], "expected": {"return": "[C]|c|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "For [A,B,C] let all three throw distinct exceptions a,b,c. Also check the actual suppression array's object identities."].

[Original evidence](<receipts/e0205fcc043089b33284b249bbc2f3d21cef5343ebd51e974a5b2dd4fb68c0fc.json>).


<a id="entries"></a>
### Public entries

<a id="entry-63e65f008d719fa4996c4cb0"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

