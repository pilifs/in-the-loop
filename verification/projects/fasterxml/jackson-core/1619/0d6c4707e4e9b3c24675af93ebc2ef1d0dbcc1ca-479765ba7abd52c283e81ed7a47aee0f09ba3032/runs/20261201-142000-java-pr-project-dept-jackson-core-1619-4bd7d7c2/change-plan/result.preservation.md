## Preservation review

- Registered checks [4 established](#claim-3d489e707512268224a2c22c).
- Control checks [1 established](#claim-da4843d02f35cb30d3ab8c70).
- Allowed differences [q1](#claim-3d489e707512268224a2c22c), [q2](#claim-f2c81db0535de9caeac37eb7), [q4](#claim-1fa1c7e33c11c7c730505572).
  [q1](#claim-3d489e707512268224a2c22c) applies {"allowedChanges": [{"expectedNew": {"return": "[1, 2, 3]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "cf4666bbae7cdbb36dbd285b32e3ac47527a3cdbaf841862a6c3b254ef67509c"}.
  [q2](#claim-f2c81db0535de9caeac37eb7) applies {"allowedChanges": [{"expectedNew": {"return": "[3, 1, 2]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "edfff1de3bef16d9383419b009850b2d81058155a86e88282afe183b9060b055"}.
  [q4](#claim-1fa1c7e33c11c7c730505572) applies {"allowedChanges": [{"expectedNew": {"return": "[1, 2, 3]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e0d1ca7222b5ea0b59bc346dda7c23c78216bad2dde977f00992555ce10ae1af"}.
- Established [q1](#claim-3d489e707512268224a2c22c). Sequence [A,B]
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-3d489e707512268224a2c22c"></a>
**q1** · supplied deployments · established

The observation is Sequence [A,B].
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1, 2, 3]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "cf4666bbae7cdbb36dbd285b32e3ac47527a3cdbaf841862a6c3b254ef67509c"}.
The domain is [{"args": ["1"], "expected": {"return": "[1, 2]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Sequence [A,B]"].

[Original evidence](<receipts/3e8e0efc5a5ff9b381e1e775aead48625a085aee9820a3ed09d9db0d0305de32.json>).

<a id="claim-f2c81db0535de9caeac37eb7"></a>
**q2** · supplied deployments · established

The observation is Reverse only the component parser order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[3, 1, 2]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "edfff1de3bef16d9383419b009850b2d81058155a86e88282afe183b9060b055"}.
The domain is [{"args": ["2"], "expected": {"return": "[3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the component parser order."].

[Original evidence](<receipts/b733912afc70927dc3581d3541815b7710a78baf3d00f37cc3aa26a01ba09c43.json>).

<a id="claim-da4843d02f35cb30d3ab8c70"></a>
**q3** · supplied deployments · established

The observation is Drive [A,B] by calling nextToken on the sequence directly..
The recorded intent is preserve, supplied by {"kind": "control", "record": "642a3e5c6e7ae1e0966a1edee7d2a4c7d16282cc61bbaf625385824be01c9d39"}.
The domain is [{"args": ["3"], "expected": {"return": "[1, 2, 3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Drive [A,B] by calling nextToken on the sequence directly."].

[Original evidence](<receipts/91c0deee687a9905fe35a0f58a2a6c5299b43380fafe862aec4c51d73b30f7da.json>).

<a id="claim-1fa1c7e33c11c7c730505572"></a>
**q4** · supplied deployments · established

The observation is Have the context's readValue(JsonParser,Class) callback record the same integers, and call readValueAs(Object.class) on [A,B]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[1, 2, 3]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e0d1ca7222b5ea0b59bc346dda7c23c78216bad2dde977f00992555ce10ae1af"}.
The domain is [{"args": ["4"], "expected": {"return": "[1, 2]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Have the context's readValue(JsonParser,Class) callback record the same integers, and call readValueAs(Object.class) on [A,B]."].

[Original evidence](<receipts/ce5cbd15cd1589b0e731de8a25ffe2984751d204d7c859f06042885e7e6c7e91.json>).

<a id="claim-b7008a90748b8c5cf63283e1"></a>
**q5** · supplied deployments · established

The observation is Drive a fresh [A,B] by public nextValue() until it returns null. Then call nextToken() once..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "bc8e9ae55f89d5df683b7ff36df07bfbd92ce553489bb97d36c78c0cd6257dda"}.
The domain is [{"args": ["5"], "expected": {"return": "[1, 2]|3"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Drive a fresh [A,B] by public nextValue() until it returns null. Then call nextToken() once."].

[Original evidence](<receipts/c775e2317b69bac17639063e4bedefb2a2bd50dc53eb1c883e07db24640cbcc7.json>).


<a id="entries"></a>
### Public entries

<a id="entry-9a677a00ca1cd99f6c1bb2a5"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

