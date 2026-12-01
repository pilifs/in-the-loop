## Preservation review

- Registered checks [1 blocked, 6 established](#claim-fe3fd25e33fab4cc5c32e7d9).
- Control checks [1 blocked, 1 established](#claim-d6ef9fbeb88f4778368ff405).
- Allowed differences [q1](#claim-fe3fd25e33fab4cc5c32e7d9), [q4](#claim-d6a473f7052b1559d454d06a), [q5](#claim-4c89f5fe0fe28b407a60e7d1), [q9](#claim-8f49a7411bda74a91f180843).
  [q1](#claim-fe3fd25e33fab4cc5c32e7d9) applies {"allowedChanges": [{"expectedNew": {"return": "true|b|b"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b8544043329e79e9d4273d0e6ad98ae61fe93913f62aaa05fe9d35b857b079a2"}.
  [q4](#claim-d6a473f7052b1559d454d06a) applies {"allowedChanges": [{"expectedNew": {"return": "true|b|b"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6fedd83112514b32ae5ab50604ffba93d559ee489d40d27c0fce60e29e1b6047"}.
  [q5](#claim-4c89f5fe0fe28b407a60e7d1) applies {"allowedChanges": [{"expectedNew": {"return": "false|b|null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "30c3512549df8148482a2eb4e62bedd042d3c609147e41d1dca82b45caf9e64a"}.
  [q9](#claim-8f49a7411bda74a91f180843) applies {"allowedChanges": [{"expectedNew": {"return": "true|b|b|[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "139f7219ba05f68ca01039e1b306229d8b9815e4d3bfe11c1e009b9d9dbb7a6d"}.
- Established [q1](#claim-fe3fd25e33fab4cc5c32e7d9). supportsUpdate returns null.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-fe3fd25e33fab4cc5c32e7d9"></a>
**q1** · supplied deployments · established

The observation is supportsUpdate returns null..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|b|b"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b8544043329e79e9d4273d0e6ad98ae61fe93913f62aaa05fe9d35b857b079a2"}.
The domain is [{"args": ["1"], "expected": {"return": "NullPointerException|a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "supportsUpdate returns null."].

[Original evidence](<receipts/0d22b6debb6910f82e67257c6dcdc3b240da49b2d3c13dd765321ed7eaf9aede.json>).

<a id="claim-826e430513915829ab6f434a"></a>
**q2** · supplied deployments · blocked

The observation is Change only the update opinion to Boolean.TRUE..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9ae2e577f00ae65fc9fb31fbce546f2fed0c5d2d387569429108a660b5db12d2"}.
The domain is [{"args": ["2"], "expected": {"return": "true|b|b"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the update opinion to Boolean.TRUE."].
First missing evidence: 0.

[Original evidence](<receipts/8f069246aff4ffcffd26ba9542697fd150e736e51e2f2eba3564dc0943050cb7.json>).

<a id="claim-d6ef9fbeb88f4778368ff405"></a>
**q3** · supplied deployments · blocked

The observation is Use Boolean.FALSE with the same input..
The recorded intent is preserve, supplied by {"kind": "control", "record": "9d01d5f25fff6664e51b81f65a3ed66902799801f77aa3314984e4a00e0e5651"}.
The domain is [{"args": ["3"], "expected": {"return": "true|b|b"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Boolean.FALSE with the same input."].
First missing evidence: 0.

[Original evidence](<receipts/cf8af2b5f7512f192abb2500c342d76a49b2ea241531f1b72daeb68877aa8345.json>).

<a id="claim-d6a473f7052b1559d454d06a"></a>
**q4** · supplied deployments · established

The observation is Keep the null opinion and add a second Java alias pointing to the original holder. Read that alias immediately after the call..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|b|b"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6fedd83112514b32ae5ab50604ffba93d559ee489d40d27c0fce60e29e1b6047"}.
The domain is [{"args": ["4"], "expected": {"return": "NullPointerException|a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the null opinion and add a second Java alias pointing to the original holder. Read that alias immediately after the call."].

[Original evidence](<receipts/0237f0460e84c1dfb5f508dc1df772ff43b5930772223bc96ecb8e6600165eed.json>).

<a id="claim-4c89f5fe0fe28b407a60e7d1"></a>
**q5** · supplied deployments · established

The observation is Keep the null opinion and change the holder's initial value to null..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false|b|null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "30c3512549df8148482a2eb4e62bedd042d3c609147e41d1dca82b45caf9e64a"}.
The domain is [{"args": ["5"], "expected": {"return": "NullPointerException|null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the null opinion and change the holder's initial value to null."].

[Original evidence](<receipts/9e72ada5841e0c117c0dadaa94f8ae80d6ef4a719377c29f338ed8352f6bcc07.json>).

<a id="claim-fcf244430d4c19d617a748fe"></a>
**q6** · supplied deployments · established

The observation is Non-updating reader with explicit AtomicReference<String> type, JSON string b, and a separate holder containing a..
The recorded intent is preserve, supplied by {"kind": "control", "record": "a3349bb3847e36d2ad789da7a56383f60be903c5d0e97df837557796c8ca7952"}.
The domain is [{"args": ["6"], "expected": {"return": "b|a|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Non-updating reader with explicit AtomicReference<String> type, JSON string b, and a separate holder containing a."].

[Original evidence](<receipts/b24ecb231596bd23d4bf4631a1cdc7fa3c8628b32fa628ade3f1faf6574cad85.json>).

<a id="claim-f53c77e875d8d7825f857616"></a>
**q7** · supplied deployments · established

The observation is Supply the AtomicReference<String> JavaType to readerFor(...).withValueToUpdate(holder). The registered StringDeserializer reports true and records every supportsUpdate call..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "245b46ae2df94c0e950be04714cd91130e0ece191ec7f41dd312f6c8ec036303"}.
The domain is [{"args": ["7"], "expected": {"return": "true|b|b|[true]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply the AtomicReference<String> JavaType to readerFor(...).withValueToUpdate(holder). The registered StringDeserializer reports true and records every supportsUpdate call."].

[Original evidence](<receipts/c47483fa5687dfc23851bc5812e202ab675b23b53113d301bed17a7047567c19.json>).

<a id="claim-4a918a17ae08ebdac86011d1"></a>
**q8** · supplied deployments · established

The observation is Supply the AtomicReference<String> JavaType to readerFor(...).withValueToUpdate(holder). The registered StringDeserializer reports false and records every supportsUpdate call..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "3fd688a951e6b5c2b47d2aae0a408dd34905b613ace55cb6426bf29d1d1ed6c2"}.
The domain is [{"args": ["8"], "expected": {"return": "true|b|b|[false]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply the AtomicReference<String> JavaType to readerFor(...).withValueToUpdate(holder). The registered StringDeserializer reports false and records every supportsUpdate call."].

[Original evidence](<receipts/1c806c8e5b9519dc4344cfcef282bd3fcb962348ad3f09b7ef0630f99b6747f2.json>).

<a id="claim-8f49a7411bda74a91f180843"></a>
**q9** · supplied deployments · established

The observation is Use readerForUpdating on a plain AtomicReference with a false-opinion recording StringDeserializer. Record callback invocations alongside outcome and independent alias..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|b|b|[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "139f7219ba05f68ca01039e1b306229d8b9815e4d3bfe11c1e009b9d9dbb7a6d"}.
The domain is [{"args": ["9"], "expected": {"return": "NullPointerException|a|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use readerForUpdating on a plain AtomicReference with a false-opinion recording StringDeserializer. Record callback invocations alongside outcome and independent alias."].

[Original evidence](<receipts/4e03f4350dd40ff297404b0437648824293346b4be228a31e241a7c142fca5cc.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8abe4f4e02f235493572d5f5"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

