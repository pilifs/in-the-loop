## Preservation review

- Registered checks [3 established](#claim-a598d7e3cc4a140287e31292).
- Control checks [1 established](#claim-624a31034d9af9df7deec7e8).
- Allowed differences [q1](#claim-a598d7e3cc4a140287e31292), [q2](#claim-f0c3e5bf413076ceba1444ee), [q4](#claim-a612dc2e93a5f40f1a92bb09).
  [q1](#claim-a598d7e3cc4a140287e31292) applies {"allowedChanges": [{"expectedNew": {"return": "absent"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2158ea674213acdeacea9b26f4f775f164867f539bce59ee77437f0110663732"}.
  [q2](#claim-f0c3e5bf413076ceba1444ee) applies {"allowedChanges": [{"expectedNew": {"return": "absent"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9478fa9fefb8be698b7ec8b4586399ee59a699fb5f2ef0508003323d4b549b8f"}.
  [q4](#claim-a612dc2e93a5f40f1a92bb09) applies {"allowedChanges": [{"expectedNew": {"return": "[label]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "62df4285e68dcb5437424fe7fd0d3fdaf998f49af6a3061050c53186a9e07704"}.
- Established [q1](#claim-a598d7e3cc4a140287e31292). Look up id.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a598d7e3cc4a140287e31292"></a>
**q1** · supplied deployments · established

The observation is Look up id..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "absent"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2158ea674213acdeacea9b26f4f775f164867f539bce59ee77437f0110663732"}.
The domain is [{"args": ["1"], "expected": {"return": "getId|true|42"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Look up id."].

[Original evidence](<receipts/99be7eb451306fa14b29706b9ebf73dd524149638dd008ec20391d37e8ab74a3.json>).

<a id="claim-f0c3e5bf413076ceba1444ee"></a>
**q2** · supplied deployments · established

The observation is Change only the lookup name from id to active..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "absent"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9478fa9fefb8be698b7ec8b4586399ee59a699fb5f2ef0508003323d4b549b8f"}.
The domain is [{"args": ["2"], "expected": {"return": "isActive|true|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the lookup name from id to active."].

[Original evidence](<receipts/94eb3ec6a0fdc224ac66f60d6140cd9203c1666b4bd3d86fb90216331ce9a658.json>).

<a id="claim-624a31034d9af9df7deec7e8"></a>
**q3** · supplied deployments · established

The observation is Look up label and invoke its read method on a new Bean..
The recorded intent is preserve, supplied by {"kind": "control", "record": "736dbdd25f58a100f642122b840ccb1ceb40231b4f3d5ee3103ea6ee0b830d29"}.
The domain is [{"args": ["3"], "expected": {"return": "getLabel|false|L"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Look up label and invoke its read method on a new Bean."].

[Original evidence](<receipts/3b24f9145e3f68ba4b26f2f866700e01daf60a77840358e79ffd6e9d6df25faf.json>).

<a id="claim-a612dc2e93a5f40f1a92bb09"></a>
**q4** · supplied deployments · established

The observation is Enumerate BeanUtils.getPropertyDescriptors on the same class, retaining just active,id,label in encounter order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[label]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "62df4285e68dcb5437424fe7fd0d3fdaf998f49af6a3061050c53186a9e07704"}.
The domain is [{"args": ["4"], "expected": {"return": "[active, id, label]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Enumerate BeanUtils.getPropertyDescriptors on the same class, retaining just active,id,label in encounter order."].

[Original evidence](<receipts/746e62f84f1084d704fe160373013a1cbab0783c24efc8d594b7a7305b422d26.json>).


<a id="entries"></a>
### Public entries

<a id="entry-51d19c14765623a821f5ce7e"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

