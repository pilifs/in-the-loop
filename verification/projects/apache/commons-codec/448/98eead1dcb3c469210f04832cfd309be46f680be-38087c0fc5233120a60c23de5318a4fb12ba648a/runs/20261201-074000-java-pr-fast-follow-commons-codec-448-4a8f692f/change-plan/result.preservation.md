## Preservation review

- Registered checks [4 established](#claim-d1ade87a0d945ee29c16f04a).
- Control checks [1 established](#claim-e57ebb292dc8c7bc4db92142).
- Allowed differences [q1](#claim-d1ade87a0d945ee29c16f04a), [q2](#claim-d0b228694bf3315afa160757), [q4](#claim-301700e16c88ecc59bd6b1d4).
  [q1](#claim-d1ade87a0d945ee29c16f04a) applies {"allowedChanges": [{"expectedNew": {"return": "false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3c5e8dd2626b1b515babc3b0d2a2fe26358484fd586243e5f3e949b79bdddc5c"}.
  [q2](#claim-d0b228694bf3315afa160757) applies {"allowedChanges": [{"expectedNew": {"return": "false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "62a8acefe5a015091ea7d381d2ad67f2bf6404dec879c6018d1bc89332b09910"}.
  [q4](#claim-301700e16c88ecc59bd6b1d4) applies {"allowedChanges": [{"expectedNew": {"return": "false||"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e15018c66104a731cff07f504ae5a1cc130fb7fec0771e4e14a66e15e2d11e04"}.
- Established [q1](#claim-d1ade87a0d945ee29c16f04a). Compare `"--"` with `"Smith"`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-d1ade87a0d945ee29c16f04a"></a>
**q1** · supplied deployments · established

The observation is Compare `"--"` with `"Smith"`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3c5e8dd2626b1b515babc3b0d2a2fe26358484fd586243e5f3e949b79bdddc5c"}.
The domain is [{"args": ["1"], "expected": {"return": "StringIndexOutOfBoundsException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Compare `\"--\"` with `\"Smith\"`."].

[Original evidence](<receipts/77146392ee77dffe4b06eef86555230bde1907b7851f69e678e506e680621a04.json>).

<a id="claim-d0b228694bf3315afa160757"></a>
**q2** · supplied deployments · established

The observation is Reverse only the positions of those two names..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "62a8acefe5a015091ea7d381d2ad67f2bf6404dec879c6018d1bc89332b09910"}.
The domain is [{"args": ["2"], "expected": {"return": "StringIndexOutOfBoundsException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the positions of those two names."].

[Original evidence](<receipts/2b2a904497e74472dca97d6c06322962a770035e92f7fecfad76b63defe32ed0.json>).

<a id="claim-e57ebb292dc8c7bc4db92142"></a>
**q3** · supplied deployments · established

The observation is Compare `"Smith"` with `"SMITH"`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "e840caa360f303ee96bc8294ec250840e90ff6e3d2384eefc2c3eb23b3679ab5"}.
The domain is [{"args": ["3"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Compare `\"Smith\"` with `\"SMITH\"`."].

[Original evidence](<receipts/31fb24071e46b92a21ffdb19a442c3d34f24248daa7b9d3977f5ae54b9b01112.json>).

<a id="claim-301700e16c88ecc59bd6b1d4"></a>
**q4** · supplied deployments · established

The observation is Compare `"--"` with `".,"` and independently read `encode` for each..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false||"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e15018c66104a731cff07f504ae5a1cc130fb7fec0771e4e14a66e15e2d11e04"}.
The domain is [{"args": ["4"], "expected": {"return": "StringIndexOutOfBoundsException||"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Compare `\"--\"` with `\".,\"` and independently read `encode` for each."].

[Original evidence](<receipts/77f5c82cc201e35deb8ff6f4a1f870b673a58ed214faa52993dd246e065bb310.json>).

<a id="claim-f55d4197930dbc72e22d5352"></a>
**q5** · supplied deployments · established

The observation is Compare `"--"` with itself. Also read its encoding..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "24e39161796dd8b196f5702a54583cc1bbd14953909a4d21b7f0c50aeadb0c51"}.
The domain is [{"args": ["5"], "expected": {"return": "true||"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Compare `\"--\"` with itself. Also read its encoding."].

[Original evidence](<receipts/b81776ca1317d034ac32ffaf3751190e3d2a52ef940c6388b8c6303c84ba0944.json>).


<a id="entries"></a>
### Public entries

<a id="entry-1346f56b60d2d54541e28a15"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

