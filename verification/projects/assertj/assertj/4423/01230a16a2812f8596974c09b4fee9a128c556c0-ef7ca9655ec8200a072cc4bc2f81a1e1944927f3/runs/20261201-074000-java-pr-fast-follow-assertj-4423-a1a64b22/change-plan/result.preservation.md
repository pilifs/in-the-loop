## Preservation review

- Registered checks [4 established](#claim-2e0269a8e1c3511f6e062c22).
- Control checks [1 established](#claim-c012ac0a0c04b48b7de05c08).
- Allowed differences [q5](#claim-93536b8cc889ac1a1b3e968c).
  [q5](#claim-93536b8cc889ac1a1b3e968c) applies {"allowedChanges": [{"expectedNew": {"return": "absent"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d3b01cb3fd1637b8829c8a581da76e8f14a69aed09e72653b67f46ad4e9c0cce"}.
- Established [q1](#claim-2e0269a8e1c3511f6e062c22). Call hasFragment("part") followed by hasNoFragment() on the returned receiver.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-2e0269a8e1c3511f6e062c22"></a>
**q1** · supplied deployments · established

The observation is Call hasFragment("part") followed by hasNoFragment() on the returned receiver..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "73e226ae505d3385bf72cac715ce3f0a103405765757d6932087521b8d07cbcb"}.
The domain is [{"args": ["1"], "expected": {"return": "absence,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call hasFragment(\"part\") followed by hasNoFragment() on the returned receiver."].

[Original evidence](<receipts/d0a9b5e450143c988500d708b7e7aa46538491017a64f63716f98bbe06d92ca3.json>).

<a id="claim-d331f97dbe9a446191998b96"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of those two assertions on a fresh equivalent receiver..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "52a93a6001eefa4c7b64719c256fef2bddc47b0a2d4534eaf50b52d7ef0e2a69"}.
The domain is [{"args": ["2"], "expected": {"return": "absence,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of those two assertions on a fresh equivalent receiver."].

[Original evidence](<receipts/07ad8079c945cde4bc53cf487050546574b2b947d9a571c5e41c8ae940984fbf.json>).

<a id="claim-c012ac0a0c04b48b7de05c08"></a>
**q3** · supplied deployments · established

The observation is Use the same URI without the #part suffix and call hasNoFragment()..
The recorded intent is preserve, supplied by {"kind": "control", "record": "fb50152dbca19c4954289a6d0eff4dcff0eb254b057edacf48726601a1022e22"}.
The domain is [{"args": ["3"], "expected": {"return": "same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the same URI without the #part suffix and call hasNoFragment()."].

[Original evidence](<receipts/d9e946c17a0b3037c8d73a80f526637422fe2c4f3c4b53134d0774365a82f899.json>).

<a id="claim-f01746d9b7a8ef0019bac3b7"></a>
**q4** · supplied deployments · established

The observation is Hold the decoded fragment fixed and encode its p as %70. Call hasFragment("part") and hasFragment("%70art") independently..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "656a14ad8ab1a363d3693bf644e69546e098424f0aca90dc3ac9f672dece9573"}.
The domain is [{"args": ["4"], "expected": {"return": "decoded=true,raw rejected"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Hold the decoded fragment fixed and encode its p as %70. Call hasFragment(\"part\") and hasFragment(\"%70art\") independently."].

[Original evidence](<receipts/3afa673eafacfffb05e62531f953af1e2ca55abfa414838d3de5e5f1a861ff87.json>).

<a id="claim-93536b8cc889ac1a1b3e968c"></a>
**q5** · supplied deployments · established

The observation is Read AbstractUriAssert.class.getDeclaredField("uris") and inspect its modifiers and declared type when it exists..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "absent"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d3b01cb3fd1637b8829c8a581da76e8f14a69aed09e72653b67f46ad4e9c0cce"}.
The domain is [{"args": ["5"], "expected": {"return": "true,org.assertj.core.internal.Uris"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Read AbstractUriAssert.class.getDeclaredField(\"uris\") and inspect its modifiers and declared type when it exists."].

[Original evidence](<receipts/ea90aff88ba30e9d685308b0d3a6800aa6b9ac5b832ecfaa9b3942b5be32ed1b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-e9a6753882f5abbcb4e37342"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

