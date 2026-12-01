## Preservation review

- Registered checks [1 blocked, 3 established](#claim-2c0488d4a230353ba75f803f).
- Control checks [1 blocked](#claim-4a728c40751177c257dd9264).
- Allowed differences [q1](#claim-2c0488d4a230353ba75f803f), [q4](#claim-71ece62ccebffc6b691db379), [q5](#claim-d7db892639fb49cdd3b5cbd8).
  [q1](#claim-2c0488d4a230353ba75f803f) applies {"allowedChanges": [{"expectedNew": {"return": "true|b|b"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b8544043329e79e9d4273d0e6ad98ae61fe93913f62aaa05fe9d35b857b079a2"}.
  [q4](#claim-71ece62ccebffc6b691db379) applies {"allowedChanges": [{"expectedNew": {"return": "true|b|b"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6fedd83112514b32ae5ab50604ffba93d559ee489d40d27c0fce60e29e1b6047"}.
  [q5](#claim-d7db892639fb49cdd3b5cbd8) applies {"allowedChanges": [{"expectedNew": {"return": "false|b|null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "30c3512549df8148482a2eb4e62bedd042d3c609147e41d1dca82b45caf9e64a"}.
- Established [q1](#claim-2c0488d4a230353ba75f803f). supportsUpdate returns null.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-2c0488d4a230353ba75f803f"></a>
**q1** · supplied deployments · established

The observation is supportsUpdate returns null..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|b|b"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b8544043329e79e9d4273d0e6ad98ae61fe93913f62aaa05fe9d35b857b079a2"}.
The domain is [{"args": ["1"], "expected": {"return": "NullPointerException|a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "supportsUpdate returns null."].

[Original evidence](<receipts/1369cdaf5fe383f949926052bad114b7361f5c1e2ee5c99e2bb1cffa876c6503.json>).

<a id="claim-67049ec52cd9345af0bbb649"></a>
**q2** · supplied deployments · blocked

The observation is Change only the update opinion to Boolean.TRUE..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9ae2e577f00ae65fc9fb31fbce546f2fed0c5d2d387569429108a660b5db12d2"}.
The domain is [{"args": ["2"], "expected": {"return": "true|b|b"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the update opinion to Boolean.TRUE."].
First missing evidence: 0.

[Original evidence](<receipts/82604da8df5dd2c0f552128f6b783e007920ec09af47e07422fe11a34f4ce6d1.json>).

<a id="claim-4a728c40751177c257dd9264"></a>
**q3** · supplied deployments · blocked

The observation is Use Boolean.FALSE with the same input..
The recorded intent is preserve, supplied by {"kind": "control", "record": "9d01d5f25fff6664e51b81f65a3ed66902799801f77aa3314984e4a00e0e5651"}.
The domain is [{"args": ["3"], "expected": {"return": "true|b|b"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Boolean.FALSE with the same input."].
First missing evidence: 0.

[Original evidence](<receipts/2b45c0f6e0680fa6d25a129dd8457c219d30368c06124c762422cb05fbcc78b3.json>).

<a id="claim-71ece62ccebffc6b691db379"></a>
**q4** · supplied deployments · established

The observation is Keep the null opinion and add a second Java alias pointing to the original holder. Read that alias immediately after the call..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|b|b"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6fedd83112514b32ae5ab50604ffba93d559ee489d40d27c0fce60e29e1b6047"}.
The domain is [{"args": ["4"], "expected": {"return": "NullPointerException|a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the null opinion and add a second Java alias pointing to the original holder. Read that alias immediately after the call."].

[Original evidence](<receipts/32cbb5e51ed125ec92878c723af9a8c20a47d4e2c43e956d7c3bd642d3cef4e6.json>).

<a id="claim-d7db892639fb49cdd3b5cbd8"></a>
**q5** · supplied deployments · established

The observation is Keep the null opinion and change the holder's initial value to null..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false|b|null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "30c3512549df8148482a2eb4e62bedd042d3c609147e41d1dca82b45caf9e64a"}.
The domain is [{"args": ["5"], "expected": {"return": "NullPointerException|null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the null opinion and change the holder's initial value to null."].

[Original evidence](<receipts/1c127934371472e7b4dec4cbb1cf552efca1e87d49eda6f79c23ef5be37c84f9.json>).


<a id="entries"></a>
### Public entries

<a id="entry-2c89b95c0d3d01098aeb83d4"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

