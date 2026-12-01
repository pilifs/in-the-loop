## Preservation review

- Registered checks [3 established](#claim-860e73d9400160858f84b91a).
- Control checks [1 established](#claim-35eaf7ecf4a091cbf4b0e3c0).
- Allowed differences [q1](#claim-860e73d9400160858f84b91a), [q4](#claim-33ecde2aafe36a5505efd0c9).
  [q1](#claim-860e73d9400160858f84b91a) applies {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1409e35fd25f4d039941f4d40deb0f40cf83965d999098a27d0ead3d6f50678d"}.
  [q4](#claim-33ecde2aafe36a5505efd0c9) applies {"allowedChanges": [{"expectedNew": {"return": "100000000000000000000"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3fcda816df3205c376c3f254f30f16088c06d500b2fc899f78a3832953747d1a"}.
- Established [q1](#claim-860e73d9400160858f84b91a). Use x = 0x1.0p63, exactly +2^63.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-860e73d9400160858f84b91a"></a>
**q1** · supplied deployments · established

The observation is Use x = 0x1.0p63, exactly +2^63..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1409e35fd25f4d039941f4d40deb0f40cf83965d999098a27d0ead3d6f50678d"}.
The domain is [{"args": ["1"], "expected": {"return": "Long/9223372036854775807"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use x = 0x1.0p63, exactly +2^63."].

[Original evidence](<receipts/90af7a52008fcc40a65503872eb56d14e5b4a4935e57728ffc57c06c66ec1b93.json>).

<a id="claim-fba96070bf884e143af014cb"></a>
**q2** · supplied deployments · established

The observation is Change only the sign, x = -0x1.0p63..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "61398180dd8b9f546f31cb9ebb65b1cb57cd6c2993c75314e2ba7220ca5ffd7c"}.
The domain is [{"args": ["2"], "expected": {"return": "Long/-9223372036854775808"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the sign, x = -0x1.0p63."].

[Original evidence](<receipts/12f66aef09058af2ac0db3c591836dc6099929e8887ceba8578edf8162fa45b2.json>).

<a id="claim-35eaf7ecf4a091cbf4b0e3c0"></a>
**q3** · supplied deployments · established

The observation is Use -1.75 with the same target..
The recorded intent is preserve, supplied by {"kind": "control", "record": "837a1205c2b66236644ee577a973bf06aeb979e8793fd7d1725f7c5cee18ccd7"}.
The domain is [{"args": ["3"], "expected": {"return": "Long/-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use -1.75 with the same target."].

[Original evidence](<receipts/355522d9fa02ce1e6f19241cf53ee3d0e46aa892a850c0fb0f7b98eba32a70a5.json>).

<a id="claim-33ecde2aafe36a5505efd0c9"></a>
**q4** · supplied deployments · established

The observation is At public DefaultConversionService.convert, hold the source 1.0e20 fixed and target BigInteger.class..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "100000000000000000000"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3fcda816df3205c376c3f254f30f16088c06d500b2fc899f78a3832953747d1a"}.
The domain is [{"args": ["4"], "expected": {"return": "9223372036854775807"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "At public DefaultConversionService.convert, hold the source 1.0e20 fixed and target BigInteger.class."].

[Original evidence](<receipts/3ac1db3dd86cfed90e9dee1687e1f41be1c319f37a66086933edb40952d77bca.json>).


<a id="entries"></a>
### Public entries

<a id="entry-48c6c905dcd666cc4a10a893"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

