## Preservation review

- Registered checks [4 established](#claim-1ce818612fe51c2c60cf59a5).
- Control checks [1 established](#claim-f195afafeb9bf55ca89e0a8c).
- Allowed differences [q1](#claim-1ce818612fe51c2c60cf59a5), [q2](#claim-06b319bd3631f04736962ab3), [q4](#claim-8555a8b9527fc41e9bca7d54).
  [q1](#claim-1ce818612fe51c2c60cf59a5) applies {"allowedChanges": [{"expectedNew": {"return": "1|1|2|2|[30, 20]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "61a14b922cbca496f738e72bab008585cf74f53b0d1f9758401169f1809923fd"}.
  [q2](#claim-06b319bd3631f04736962ab3) applies {"allowedChanges": [{"expectedNew": {"return": "1|1|2|2|[30, 20]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "182f79d9a3fde1b424f4a77ed33c8ba9ad994e4a92ae4948a57cd53b34ebd8f8"}.
  [q4](#claim-8555a8b9527fc41e9bca7d54) applies {"allowedChanges": [{"expectedNew": {"return": "NonWritableChannelException|0|2|2|[10, 20]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "bd2602df893c72490f1f31b17eae5e4b57ce5cbd422d98c9e2e979414ff962b8"}.
- Established [q1](#claim-1ce818612fe51c2c60cf59a5). Options [WRITE,NOFOLLOW_LINKS], using StandardOpenOption and LinkOption.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-1ce818612fe51c2c60cf59a5"></a>
**q1** · supplied deployments · established

The observation is Options [WRITE,NOFOLLOW_LINKS], using StandardOpenOption and LinkOption..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1|1|2|2|[30, 20]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "61a14b922cbca496f738e72bab008585cf74f53b0d1f9758401169f1809923fd"}.
The domain is [{"args": ["1"], "expected": {"return": "ClassCastException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Options [WRITE,NOFOLLOW_LINKS], using StandardOpenOption and LinkOption."].

[Original evidence](<receipts/2aa1039258ace1c921bdde784aca905ba05451167c233a7ad1c7c0294aeab828.json>).

<a id="claim-06b319bd3631f04736962ab3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the options to [NOFOLLOW_LINKS,WRITE]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1|1|2|2|[30, 20]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "182f79d9a3fde1b424f4a77ed33c8ba9ad994e4a92ae4948a57cd53b34ebd8f8"}.
The domain is [{"args": ["2"], "expected": {"return": "ClassCastException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the options to [NOFOLLOW_LINKS,WRITE]."].

[Original evidence](<receipts/3aa9122faf6a49db7f62f9ad057adf2e5fea97d1b6ae8a87110d64516478b35d.json>).

<a id="claim-f195afafeb9bf55ca89e0a8c"></a>
**q3** · supplied deployments · established

The observation is Use READ alone. Attempt a write, then read..
The recorded intent is preserve, supplied by {"kind": "control", "record": "8c8e8c89714d26690c4eaea593d3eba52ca087cec394ed6ba47135f67c0dd119"}.
The domain is [{"args": ["3"], "expected": {"return": "NonWritableChannelException|0|2|2|[10, 20]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use READ alone. Attempt a write, then read."].

[Original evidence](<receipts/57925d77bd0a63668f07e6921271ed620330195f0f5ee4795ab0a265fb5df3f6.json>).

<a id="claim-8555a8b9527fc41e9bca7d54"></a>
**q4** · supplied deployments · established

The observation is With [NOFOLLOW_LINKS,READ], observe the same read-only post-failure state..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "NonWritableChannelException|0|2|2|[10, 20]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "bd2602df893c72490f1f31b17eae5e4b57ce5cbd422d98c9e2e979414ff962b8"}.
The domain is [{"args": ["4"], "expected": {"return": "ClassCastException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "With [NOFOLLOW_LINKS,READ], observe the same read-only post-failure state."].

[Original evidence](<receipts/b26b7e29083ce895ef70f3e89dc61f5aff84585b82ae5bed1bd396190668adb0.json>).

<a id="claim-e84c1c37b19852f3f33d3018"></a>
**q5** · supplied deployments · established

The observation is Use APPEND alone and write [30] immediately to the existing two-byte array..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "22898ec4da1a496cf08d802135d616837113794f37a3a951a63ea954af9b8382"}.
The domain is [{"args": ["5"], "expected": {"return": "1|1|2|2|[30, 20]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use APPEND alone and write [30] immediately to the existing two-byte array."].

[Original evidence](<receipts/56d6f6b90130465fff6493a6e3d0d6c6e0f17d853e0925e1047114ca98579f9e.json>).


<a id="entries"></a>
### Public entries

<a id="entry-d637645864575fd797e54d40"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

