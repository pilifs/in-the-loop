## Preservation review

- Registered checks [3 blocked](#claim-e9bb4a29f8504142f0632575).
- Control checks [1 blocked](#claim-c3b7b7eac0fe160e1681ac17).
- Allowed differences [q1](#claim-e9bb4a29f8504142f0632575), [q2](#claim-2b1c28cca0e5aa6b3248bf41).
  [q1](#claim-e9bb4a29f8504142f0632575) applies {"allowedChanges": [{"expectedNew": {"return": "1,-1,99"}, "input": 0}]}. Source {"kind": "selected claim", "record": "76a64bbbe2da92f1667550eb62f548b4ef0c1afabd52bac0a71be3193b9d25fa"}.
  [q2](#claim-2b1c28cca0e5aa6b3248bf41) applies {"allowedChanges": [{"expectedNew": {"return": "1,-1,99"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5ea5f0217fcd45b1c6a92fd3a16f134e4650da0db1f1c91edb3d5f7d868d652e"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-e9bb4a29f8504142f0632575"></a>
**q1** · supplied deployments · blocked

The observation is Use `n = Long.MAX_VALUE` at index 2..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,-1,99"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "76a64bbbe2da92f1667550eb62f548b4ef0c1afabd52bac0a71be3193b9d25fa"}.
The domain is [{"args": ["1"], "expected": {"return": "-1,98,99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `n = Long.MAX_VALUE` at index 2."].
First missing evidence: 0.

[Original evidence](<receipts/bfeecde62b22d533dd940c26ffba234aaa0f219fcfaaf1eac7b0aff5c79d2023.json>).

<a id="claim-2b1c28cca0e5aa6b3248bf41"></a>
**q2** · supplied deployments · blocked

The observation is Change only the request to `Long.MAX_VALUE - 1`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,-1,99"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5ea5f0217fcd45b1c6a92fd3a16f134e4650da0db1f1c91edb3d5f7d868d652e"}.
The domain is [{"args": ["2"], "expected": {"return": "-2,97,99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the request to `Long.MAX_VALUE - 1`."].
First missing evidence: 0.

[Original evidence](<receipts/0cf2548a570d9f24baae2cf5cb631f7d9e8f58941cae99535a8e09336797e545.json>).

<a id="claim-c3b7b7eac0fe160e1681ac17"></a>
**q3** · supplied deployments · blocked

The observation is From the same mark request exactly 1..
The recorded intent is preserve, supplied by {"kind": "control", "record": "c31334ef03f145eaea6e62f8f9968c0c321ddf777db84429d0cf4048e356fbcd"}.
The domain is [{"args": ["3"], "expected": {"return": "1,-1,99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "From the same mark request exactly 1."].
First missing evidence: 0.

[Original evidence](<receipts/bf4aba72f88af6a36710b1f13d16676da3b4dd9b8cc91351d59b814091730971.json>).

<a id="claim-186e3915b6245f29e89c99b6"></a>
**q4** · supplied deployments · blocked

The observation is Back the reader with `StringBuilder("abc")`. After marking at index 2 shrink it to length 1, request the maximum skip, then restore `bc` and read..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "37451110f2f77b094ffdcdff21d03a2df35f5905baa7a78d92519cca497205ac"}.
The domain is [{"args": ["4"], "expected": {"return": "0,99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Back the reader with `StringBuilder(\"abc\")`. After marking at index 2 shrink it to length 1, request the maximum skip, then restore `bc` and read."].
First missing evidence: 0.

[Original evidence](<receipts/f27636ba1708a1c3eadc402a937d4ac0742cfdc4a3cbbf2b18b636d58c2b2a07.json>).


<a id="entries"></a>
### Public entries

<a id="entry-bbf4971071c28f5b835bca51"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

