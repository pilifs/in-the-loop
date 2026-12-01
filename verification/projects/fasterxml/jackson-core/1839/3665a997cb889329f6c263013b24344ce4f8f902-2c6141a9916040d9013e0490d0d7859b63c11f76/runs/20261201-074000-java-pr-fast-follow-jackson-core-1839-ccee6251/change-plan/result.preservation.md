## Preservation review

- Registered checks [3 established](#claim-59a66c3d1573b11229900ff9).
- Control checks [1 established](#claim-dc4e08ac49a575c1dd38765f).
- Allowed differences [q1](#claim-59a66c3d1573b11229900ff9), [q2](#claim-f1ee60fea544f59b7fdf989f), [q4](#claim-89bb1b2860a988b31942d663).
  [q1](#claim-59a66c3d1573b11229900ff9) applies {"allowedChanges": [{"expectedNew": {"return": "[A=none, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "08e45867d864518385e2dd5c9261f487e1b4aa4fe878064a36cf696ba90debe6"}.
  [q2](#claim-f1ee60fea544f59b7fdf989f) applies {"allowedChanges": [{"expectedNew": {"return": "[B=none, A=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "fe5c19f8df2c0e9c52ffec9e12c95e9b4a179c4da00d872bf3b443e2fe968ed3"}.
  [q4](#claim-89bb1b2860a988b31942d663) applies {"allowedChanges": [{"expectedNew": {"return": "[]|[START_OBJECT, a, START_OBJECT, END_OBJECT, END_OBJECT]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "06e4788802caa8e631271ce817c59ff15d0d2c892ad5cb08599635db7af32312"}.
- Established [q1](#claim-59a66c3d1573b11229900ff9). Enter empty A then empty B and record their filter states.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-59a66c3d1573b11229900ff9"></a>
**q1** · supplied deployments · established

The observation is Enter empty A then empty B and record their filter states..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[A=none, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "08e45867d864518385e2dd5c9261f487e1b4aa4fe878064a36cf696ba90debe6"}.
The domain is [{"args": ["1"], "expected": {"return": "[A=inherited, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Enter empty A then empty B and record their filter states."].

[Original evidence](<receipts/c7454b55f8b93512dfba58bf15f65d779878553b39a2fb6851ee2bab3af2715c.json>).

<a id="claim-f1ee60fea544f59b7fdf989f"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the two object markers..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[B=none, A=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "fe5c19f8df2c0e9c52ffec9e12c95e9b4a179c4da00d872bf3b443e2fe968ed3"}.
The domain is [{"args": ["2"], "expected": {"return": "[B=inherited, A=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the two object markers."].

[Original evidence](<receipts/b59984d8870e5a33d07a5281cfb837e657577f3563b60aa8f5ea1603ca3a88e1.json>).

<a id="claim-dc4e08ac49a575c1dd38765f"></a>
**q3** · supplied deployments · established

The observation is Use a root TokenFilter.INCLUDE_ALL with the original order of empty markers..
The recorded intent is preserve, supplied by {"kind": "control", "record": "f31108a3262b48e4a809d34b485cec683e534dc7413854feb208684c038f8cb0"}.
The domain is [{"args": ["3"], "expected": {"return": "[A=all, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, START_OBJECT, END_OBJECT, END_ARRAY]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a root TokenFilter.INCLUDE_ALL with the original order of empty markers."].

[Original evidence](<receipts/c9d45beb1b919d221609651d50c133974b997a359c926192927b2ce10f3e9047.json>).

<a id="claim-89bb1b2860a988b31942d663"></a>
**q4** · supplied deployments · established

The observation is Exercise the size-hint overload on the included path: use INCLUDE_NON_NULL, pointer /a/x, and write an object containing an empty object under a, starting that inner object with writeStartObject(marker,0). Read the output with a fresh parser..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[]|[START_OBJECT, a, START_OBJECT, END_OBJECT, END_OBJECT]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "06e4788802caa8e631271ce817c59ff15d0d2c892ad5cb08599635db7af32312"}.
The domain is [{"args": ["4"], "expected": {"return": "[]|[START_OBJECT, END_OBJECT]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exercise the size-hint overload on the included path: use INCLUDE_NON_NULL, pointer /a/x, and write an object containing an empty object under a, starting that inner object with writeStartObject(marker,0). Read the output with a fresh parser."].

[Original evidence](<receipts/132ff98527f92153dbe28036c685378ccc5e7362e1cf753b0ed62cd688ccab2c.json>).


<a id="entries"></a>
### Public entries

<a id="entry-34e06174254cbb87b9998811"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

