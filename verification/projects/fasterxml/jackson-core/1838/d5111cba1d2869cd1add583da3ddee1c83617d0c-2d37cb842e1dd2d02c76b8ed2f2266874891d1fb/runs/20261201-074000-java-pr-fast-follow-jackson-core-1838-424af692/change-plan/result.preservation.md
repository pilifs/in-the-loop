## Preservation review

- Registered checks [1 blocked, 3 established](#claim-de22499bcd30f5030550db2b).
- Control checks [1 established](#claim-c88dda9e284dc64ce77c7980).
- Allowed differences [q1](#claim-de22499bcd30f5030550db2b), [q4](#claim-d9f2ff719a7c1e1aefb74b4c), [q5](#claim-20c629099ec81a73969281f3).
  [q1](#claim-de22499bcd30f5030550db2b) applies {"allowedChanges": [{"expectedNew": {"return": "'green'|true|none,raw"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2c571b3ca93da7e2ebc0c7f8bdfab73e1b2280a5713c4ab49753bd69fa498292"}.
  [q4](#claim-d9f2ff719a7c1e1aefb74b4c) applies {"allowedChanges": [{"expectedNew": {"return": "{'green':'green'}|true|raw,raw"}, "input": 0}]}. Source {"kind": "selected claim", "record": "be8b9d35e52e814cb925c7c40d9e2373584b73630a6dcf4061c3b040ae0948bb"}.
  [q5](#claim-20c629099ec81a73969281f3) applies {"allowedChanges": [{"expectedNew": {"return": "{'green':'green'}|true|raw,raw"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a7ec0efad1cb894ecfbfbb00e9b65b03e872ae88b472b1597fd126dea1ede937"}.
- Established [q1](#claim-de22499bcd30f5030550db2b). Write the recording value once, then close the generator.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-de22499bcd30f5030550db2b"></a>
**q1** · supplied deployments · established

The observation is Write the recording value once, then close the generator..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "'green'|true|none,raw"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2c571b3ca93da7e2ebc0c7f8bdfab73e1b2280a5713c4ab49753bd69fa498292"}.
The domain is [{"args": ["1"], "expected": {"return": "'green'|true|none,quoted"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Write the recording value once, then close the generator."].

[Original evidence](<receipts/e7ddbdb148cde04776c32a94eb2882b8b55907272d61a0ccc0e95bdf2a3d154e.json>).

<a id="claim-1d27d4b611abb429c74dbb4e"></a>
**q2** · supplied deployments · established

The observation is Change only the factory delimiter to the ordinary double quote..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "fb52c53f471776c76313a616088ac5e0567f6af2a488d10d71333617897c383b"}.
The domain is [{"args": ["2"], "expected": {"return": "\"green\"|true|none,quoted"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the factory delimiter to the ordinary double quote."].

[Original evidence](<receipts/95cc8934675c3280912874672ed5fa6814c107a1966a91ac15ffbf1629152116.json>).

<a id="claim-c88dda9e284dc64ce77c7980"></a>
**q3** · supplied deployments · established

The observation is Keep the custom delimiter and write the ordinary Java String overload without the recording wrapper..
The recorded intent is preserve, supplied by {"kind": "control", "record": "9bedda1926167d1b3d6c95a16db352754805feab97002d56364b50ec78c4f06d"}.
The domain is [{"args": ["3"], "expected": {"return": "'green'|true|none,none"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the custom delimiter and write the ordinary Java String overload without the recording wrapper."].

[Original evidence](<receipts/d829fdaadd9a0aaa419bb3f95dbb4f701f9116a7db8983a29478c41a195a6aa9.json>).

<a id="claim-d9f2ff719a7c1e1aefb74b4c"></a>
**q4** · supplied deployments · blocked

The observation is Keep the same benign text and custom delimiter. In a ByteArrayOutputStream generator, write an object with separate recording wrappers for the name green and value green. Compare to both ordinary String overloads and decode as UTF-8..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "{'green':'green'}|true|raw,raw"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "be8b9d35e52e814cb925c7c40d9e2373584b73630a6dcf4061c3b040ae0948bb"}.
The domain is [{"args": ["4"], "expected": {"return": "{'green':'green'}|true|quoted,quoted"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the same benign text and custom delimiter. In a ByteArrayOutputStream generator, write an object with separate recording wrappers for the name green and value green. Compare to both ordinary String overloads and decode as UTF-8."].
First missing evidence: 0.

[Original evidence](<receipts/221d4a332f4f848ecc8bd9478e4123b456edc32fec73705be03610f2272f5ea6.json>).

<a id="claim-20c629099ec81a73969281f3"></a>
**q5** · supplied deployments · established

The observation is Keep the same benign text and custom delimiter. In a ByteArrayOutputStream generator, write an object with separate recording wrappers for the name green and value green. Compare to both ordinary String overloads and decode as UTF-8..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "{'green':'green'}|true|raw,raw"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a7ec0efad1cb894ecfbfbb00e9b65b03e872ae88b472b1597fd126dea1ede937"}.
The domain is [{"args": ["5"], "expected": {"return": "{'green':'green'}|true|quoted,quoted"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the same benign text and custom delimiter. In a ByteArrayOutputStream generator, write an object with separate recording wrappers for the name green and value green. Compare to both ordinary String overloads and decode as UTF-8."].

[Original evidence](<receipts/d114dc2c2f7dbe31a4a7479f238ae888c2b1335562cdc8eba774f4ab38dbfcf7.json>).


<a id="entries"></a>
### Public entries

<a id="entry-7dae7e531b3d7128253f4803"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

