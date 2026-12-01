## Preservation review

- Registered checks [3 established](#claim-620f741e6f821c259f09739a).
- Control checks [1 established](#claim-0b52511d7b2760cc087c33bf).
- Allowed differences [q1](#claim-620f741e6f821c259f09739a), [q2](#claim-398239706061c1b3daed9fe2), [q4](#claim-95d9716cb288ee9c12f1d2b7).
  [q1](#claim-620f741e6f821c259f09739a) applies {"allowedChanges": [{"expectedNew": {"return": "[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d68c8172fcb69efd085ddc4c363094ce923a947b0a006df3576e60b33e898ba3"}.
  [q2](#claim-398239706061c1b3daed9fe2) applies {"allowedChanges": [{"expectedNew": {"return": "[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5d5bcb9c43dd0e92ef7fbc19902fa47d6bef421c88c9c1ec5a0402c72edd0118"}.
  [q4](#claim-95d9716cb288ee9c12f1d2b7) applies {"allowedChanges": [{"expectedNew": {"return": "[]|[base]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2add37a6ad971c1e1f9115c249b0d4a42cf490df6018b84ee5e11e31b0962f3e"}.
- Established [q1](#claim-620f741e6f821c259f09739a). Hierarchy with directly implemented interfaces [I,J].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-620f741e6f821c259f09739a"></a>
**q1** · supplied deployments · established

The observation is Hierarchy with directly implemented interfaces [I,J]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d68c8172fcb69efd085ddc4c363094ce923a947b0a006df3576e60b33e898ba3"}.
The domain is [{"args": ["1"], "expected": {"return": "[i, j, base]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Hierarchy with directly implemented interfaces [I,J]."].

[Original evidence](<receipts/15b209bfa3d73016541e3d49a2137b5b6e39002bbffc0376c1ba6fff399de905.json>).

<a id="claim-398239706061c1b3daed9fe2"></a>
**q2** · supplied deployments · established

The observation is Reverse only the implements clause to [J,I] on an otherwise identical child..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5d5bcb9c43dd0e92ef7fbc19902fa47d6bef421c88c9c1ec5a0402c72edd0118"}.
The domain is [{"args": ["2"], "expected": {"return": "[j, i, base]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the implements clause to [J,I] on an otherwise identical child."].

[Original evidence](<receipts/dac6552a5e4d8190f33822c685f49a4404bf87c61b5ab13b159f5c008c2b287a.json>).

<a id="claim-0b52511d7b2760cc087c33bf"></a>
**q3** · supplied deployments · established

The observation is Use an ordinary instance override in another child and an annotated instance m in its base, no marked interfaces..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7f16ed1d90a26cfc5fd999e46d464e23153fba3f082cc9539bf9c3961a86d462"}.
The domain is [{"args": ["3"], "expected": {"return": "[base]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use an ordinary instance override in another child and an annotated instance m in its base, no marked interfaces."].

[Original evidence](<receipts/7bf4fa28f39de3f93661e2e5323ca78fd030e2ed8e0c00ad260c2ef8ff4ac60d.json>).

<a id="claim-95d9716cb288ee9c12f1d2b7"></a>
**q4** · supplied deployments · established

The observation is Use the original static child method but select SUPERCLASS. Independently query Base.class.getDeclaredMethod("m") with DIRECT..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[]|[base]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2add37a6ad971c1e1f9115c249b0d4a42cf490df6018b84ee5e11e31b0962f3e"}.
The domain is [{"args": ["4"], "expected": {"return": "[base]|[base]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the original static child method but select SUPERCLASS. Independently query Base.class.getDeclaredMethod(\"m\") with DIRECT."].

[Original evidence](<receipts/97b0e434e1585ccf123cf73a00d5c1bea640a5abca5d6249ca47eeade6075fa5.json>).


<a id="entries"></a>
### Public entries

<a id="entry-10b5f53845166293967e9394"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

