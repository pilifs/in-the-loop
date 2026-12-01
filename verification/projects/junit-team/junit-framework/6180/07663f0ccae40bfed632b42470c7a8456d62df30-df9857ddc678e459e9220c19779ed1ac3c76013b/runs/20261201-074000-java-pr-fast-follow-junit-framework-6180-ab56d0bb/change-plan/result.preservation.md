## Preservation review

- Registered checks [3 established](#claim-27913be9251c9b4062d840d3).
- Control checks [1 established](#claim-15c5e64cea6a0a319573f214).
- Allowed differences [q1](#claim-27913be9251c9b4062d840d3), [q2](#claim-baa5f7def5500f8a389e5dba), [q4](#claim-85e7afbea7f7b6c77c1ef2b8).
  [q1](#claim-27913be9251c9b4062d840d3) applies {"allowedChanges": [{"expectedNew": {"return": "de-DE,de-DE,de-DE|en-US,fr-FR,ja-JP|0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a13ca4f26162b3e71b37ece67d2b02809fbfa000aa1e0dce8dd0d466ba4364ca"}.
  [q2](#claim-baa5f7def5500f8a389e5dba) applies {"allowedChanges": [{"expectedNew": {"return": "de-DE,de-DE,de-DE|en-US,en-US,ja-JP|0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "176d74312d3972cc7970ffbe3c59ebd22289c5f76d6504c60fa6a6ddd8787f9d"}.
  [q4](#claim-85e7afbea7f7b6c77c1ef2b8) applies {"allowedChanges": [{"expectedNew": {"return": "de-DE,de-DE,de-DE|en-US,fr-FR,ja-JP|1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c6225b38e7c8807b936af60fc7df5927d4246772a058094d7f287f71853184d8"}.
- Established [q1](#claim-27913be9251c9b4062d840d3). Use the baseline-setting order described above.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-27913be9251c9b4062d840d3"></a>
**q1** · supplied deployments · established

The observation is Use the baseline-setting order described above..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "de-DE,de-DE,de-DE|en-US,fr-FR,ja-JP|0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a13ca4f26162b3e71b37ece67d2b02809fbfa000aa1e0dce8dd0d466ba4364ca"}.
The domain is [{"args": ["1"], "expected": {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the baseline-setting order described above."].

[Original evidence](<receipts/7d11447324035005fbd8efd0cc56aa56ae1391236318e9bbb2623fbb78eee6b1.json>).

<a id="claim-baa5f7def5500f8a389e5dba"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of setDefault(US) and setDefault(DISPLAY,FRANCE), keeping the FORMAT call last..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "de-DE,de-DE,de-DE|en-US,en-US,ja-JP|0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "176d74312d3972cc7970ffbe3c59ebd22289c5f76d6504c60fa6a6ddd8787f9d"}.
The domain is [{"args": ["2"], "expected": {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of setDefault(US) and setDefault(DISPLAY,FRANCE), keeping the FORMAT call last."].

[Original evidence](<receipts/7db58ae1f50d406c90e3706bb69865783912e2bc43e71fca0a1858bf8be70202.json>).

<a id="claim-15c5e64cea6a0a319573f214"></a>
**q3** · supplied deployments · established

The observation is Start with all defaults US and apply the same annotation..
The recorded intent is preserve, supplied by {"kind": "control", "record": "9f1f72a1d044fe9726633a2dc10669441d8e0b3697bbacf5801a0a4270c7b79b"}.
The domain is [{"args": ["3"], "expected": {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Start with all defaults US and apply the same annotation."].

[Original evidence](<receipts/e5c9364d1e5f6b111d6a08ae5ca4023135891b3e49da2dacdba181b0f44a9ca9.json>).

<a id="claim-85e7afbea7f7b6c77c1ef2b8"></a>
**q4** · supplied deployments · established

The observation is Keep the original three distinct defaults, but make the annotated test fail intentionally after recording all three. Observe the launcher summary and process state..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "de-DE,de-DE,de-DE|en-US,fr-FR,ja-JP|1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c6225b38e7c8807b936af60fc7df5927d4246772a058094d7f287f71853184d8"}.
The domain is [{"args": ["4"], "expected": {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the original three distinct defaults, but make the annotated test fail intentionally after recording all three. Observe the launcher summary and process state."].

[Original evidence](<receipts/68f0a14fe6f0a0d099323c4611483507c8f89c41966aee558a76095714457e90.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c75eb5adb3efecb712679e0b"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

