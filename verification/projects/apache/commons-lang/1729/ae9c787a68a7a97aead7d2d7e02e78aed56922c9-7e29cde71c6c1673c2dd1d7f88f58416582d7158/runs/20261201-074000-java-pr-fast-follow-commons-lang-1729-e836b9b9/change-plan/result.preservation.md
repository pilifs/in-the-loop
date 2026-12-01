## Preservation review

- Registered checks [3 established](#claim-3a381dc730d650486f949b16).
- Control checks [1 established](#claim-f29fca42d2ddca11203ebf3b).
- Allowed differences [q1](#claim-3a381dc730d650486f949b16), [q2](#claim-a407d0e60c68a28ea3c4e086), [q4](#claim-2ebde7f1fbee8746afc89787).
  [q1](#claim-3a381dc730d650486f949b16) applies {"allowedChanges": [{"expectedNew": {"return": "[120783, 57],3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9d53ea0cb8f9763f090751f94721fe66256c07044274641ea23e095d4a571eea"}.
  [q2](#claim-a407d0e60c68a28ea3c4e086) applies {"allowedChanges": [{"expectedNew": {"return": "[57, 120783],3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d9a5795591a5bc4ad73ab813cb99d61de0a417aae1a01156a1ff7211d5a62535"}.
  [q4](#claim-2ebde7f1fbee8746afc89787) applies {"allowedChanges": [{"expectedNew": {"return": "[120783, 57],3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f045bd67101e1e17e787b49517db3044a086b37f66dd11da5ae4fcc42a65545f"}.
- Established [q1](#claim-3a381dc730d650486f949b16). Use the input "a" + D + "9".
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-3a381dc730d650486f949b16"></a>
**q1** · supplied deployments · established

The observation is Use the input "a" + D + "9"..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[120783, 57],3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9d53ea0cb8f9763f090751f94721fe66256c07044274641ea23e095d4a571eea"}.
The domain is [{"args": ["1"], "expected": {"return": "[57],1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the input \"a\" + D + \"9\"."].

[Original evidence](<receipts/b672d9d9c2b46352af43596bbff0407a3d5bd769b6e99a2dc169918225dc8849.json>).

<a id="claim-a407d0e60c68a28ea3c4e086"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the two digit tokens, using "a9" + D..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[57, 120783],3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d9a5795591a5bc4ad73ab813cb99d61de0a417aae1a01156a1ff7211d5a62535"}.
The domain is [{"args": ["2"], "expected": {"return": "[57],1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the two digit tokens, using \"a9\" + D."].

[Original evidence](<receipts/e709c4eb46520c7a3eb7f0dd7f4380b4be216c4612b0bc46044a3667ecd80286.json>).

<a id="claim-f29fca42d2ddca11203ebf3b"></a>
**q3** · supplied deployments · established

The observation is Pass "a" followed by Devanagari digit U+0967 and ASCII 9..
The recorded intent is preserve, supplied by {"kind": "control", "record": "6ef1e6306a09aaa79b0bc81a4528319419abb4ce60dc446167fee7ce3d4b8401"}.
The domain is [{"args": ["3"], "expected": {"return": "[2407, 57],2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass \"a\" followed by Devanagari digit U+0967 and ASCII 9."].

[Original evidence](<receipts/d0ada130ca5d6566b4429af5806d29c8fe15c96ecffcf1bb69a8efd3531315ab.json>).

<a id="claim-2ebde7f1fbee8746afc89787"></a>
**q4** · supplied deployments · established

The observation is Insert a stray high surrogate separated from D by x immediately before D in the main input..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[120783, 57],3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f045bd67101e1e17e787b49517db3044a086b37f66dd11da5ae4fcc42a65545f"}.
The domain is [{"args": ["4"], "expected": {"return": "[57],1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Insert a stray high surrogate separated from D by x immediately before D in the main input."].

[Original evidence](<receipts/7163231f0c6299dd09a4a34ae4f6f53e0b2e4107dfbf7536612256732d56bf5b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b9adeb499c68b07d6220076c"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

