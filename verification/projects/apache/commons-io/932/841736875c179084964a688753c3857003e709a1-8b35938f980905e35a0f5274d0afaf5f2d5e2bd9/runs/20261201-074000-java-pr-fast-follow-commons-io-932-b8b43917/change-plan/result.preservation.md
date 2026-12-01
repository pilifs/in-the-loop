## Preservation review

- Registered checks [3 established](#claim-2e138c1374ed3149585fa225).
- Control checks [1 established](#claim-480cf3b080a3783181b55354).
- Allowed differences [q1](#claim-2e138c1374ed3149585fa225), [q2](#claim-133e0bd1ffe57f0e4e2539ee).
  [q1](#claim-2e138c1374ed3149585fa225) applies {"allowedChanges": [{"expectedNew": {"return": "1,-1,99"}, "input": 0}]}. Source {"kind": "selected claim", "record": "76a64bbbe2da92f1667550eb62f548b4ef0c1afabd52bac0a71be3193b9d25fa"}.
  [q2](#claim-133e0bd1ffe57f0e4e2539ee) applies {"allowedChanges": [{"expectedNew": {"return": "1,-1,99"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5ea5f0217fcd45b1c6a92fd3a16f134e4650da0db1f1c91edb3d5f7d868d652e"}.
- Established [q1](#claim-2e138c1374ed3149585fa225). Use `n = Long.MAX_VALUE` at index 2.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-2e138c1374ed3149585fa225"></a>
**q1** · supplied deployments · established

The observation is Use `n = Long.MAX_VALUE` at index 2..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,-1,99"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "76a64bbbe2da92f1667550eb62f548b4ef0c1afabd52bac0a71be3193b9d25fa"}.
The domain is [{"args": ["1"], "expected": {"return": "-1,98,99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `n = Long.MAX_VALUE` at index 2."].

[Original evidence](<receipts/9239944933d9eed9c6acc1d933a90b8fe4ad625e9160bfb4da29d54b258163c0.json>).

<a id="claim-133e0bd1ffe57f0e4e2539ee"></a>
**q2** · supplied deployments · established

The observation is Change only the request to `Long.MAX_VALUE - 1`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,-1,99"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5ea5f0217fcd45b1c6a92fd3a16f134e4650da0db1f1c91edb3d5f7d868d652e"}.
The domain is [{"args": ["2"], "expected": {"return": "-2,97,99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the request to `Long.MAX_VALUE - 1`."].

[Original evidence](<receipts/a605a611b5cebdb4fdd7fce4a76867208dbdbe8206a5f38e113fb407742ec62a.json>).

<a id="claim-480cf3b080a3783181b55354"></a>
**q3** · supplied deployments · established

The observation is From the same mark request exactly 1..
The recorded intent is preserve, supplied by {"kind": "control", "record": "c31334ef03f145eaea6e62f8f9968c0c321ddf777db84429d0cf4048e356fbcd"}.
The domain is [{"args": ["3"], "expected": {"return": "1,-1,99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "From the same mark request exactly 1."].

[Original evidence](<receipts/8dda6851340e7bf93b20d78bf7944b5440de1fa9f77f9525f112fcf568f56ae2.json>).

<a id="claim-390fa56842c72411552bd20e"></a>
**q4** · supplied deployments · established

The observation is Back the reader with `StringBuilder("abc")`. After marking at index 2 shrink it to length 1, request the maximum skip, then restore `bc` and read..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "37451110f2f77b094ffdcdff21d03a2df35f5905baa7a78d92519cca497205ac"}.
The domain is [{"args": ["4"], "expected": {"return": "0,99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Back the reader with `StringBuilder(\"abc\")`. After marking at index 2 shrink it to length 1, request the maximum skip, then restore `bc` and read."].

[Original evidence](<receipts/75e0df0cbcc3294e4f6de07d98dca89b8e9beeb5684611004b9db01f2afee129.json>).


<a id="entries"></a>
### Public entries

<a id="entry-cb5209de9d2a78b4848c675a"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

