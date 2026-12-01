## Preservation review

- Registered checks [3 established](#claim-e88a7c3e1cc1850ced12511e).
- Control checks [1 established](#claim-592279267ff7e3e1a1f83ed6).
- Allowed differences none recorded explicitly.
- Established [q1](#claim-e88a7c3e1cc1850ced12511e). 01 02 03, maximum four characters per line
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-e88a7c3e1cc1850ced12511e"></a>
**q1** · supplied deployments · established

The observation is 01 02 03, maximum four characters per line.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "6e5cbfd24866aa4c3a372086c0bd86e34c51ac58befe5414de74fad63ac0a5ac"}.
The domain is [{"args": ["1"], "expected": {"return": "\"AQID~\""}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "01 02 03, maximum four characters per line"].

[Original evidence](<receipts/965db347911130836a14eba39561517b75e43121f71ebcdec4895c7310af739f.json>).

<a id="claim-5b6d72e7e90c6c3fb4ea0ff1"></a>
**q2** · supplied deployments · established

The observation is Reverse only the input bytes to 03 02 01.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "96a708e62b695b40e8a4ba8aa2d1cad7b58f272db9b480add07e739e8cc69d3b"}.
The domain is [{"args": ["2"], "expected": {"return": "\"AwIB~\""}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the input bytes to 03 02 01"].

[Original evidence](<receipts/2301a9f5179c5bb0fe9f5d0def743ac0f251ec57e90ed30f035be650cb9373b2.json>).

<a id="claim-592279267ff7e3e1a1f83ed6"></a>
**q3** · supplied deployments · established

The observation is Use just 01 02 with the same settings.
The recorded intent is preserve, supplied by {"kind": "control", "record": "429c760e5c3335b6703c8e477d6b36430fc7fb9f12ddc1e0da34e4fb371684e4"}.
The domain is [{"args": ["3"], "expected": {"return": "\"AQI=\""}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use just 01 02 with the same settings"].

[Original evidence](<receipts/52dcec7027067ce136050a85b8da69a290c63184e3c516e9aa7c25888e25891d.json>).

<a id="claim-f659966a61c09f0b148deec8"></a>
**q4** · supplied deployments · established

The observation is Use the intent bytes with the default two-argument encode(input,false) on the same variant and decode the resulting sextets after removing the final two-character backslash-n separator.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "cdbf3b62f944b0c4f043097890fe7997b87c88bfdfbf94e96c8b64ad7b6b44ef"}.
The domain is [{"args": ["4"], "expected": {"return": "AQID\\n|[1, 2, 3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the intent bytes with the default two-argument encode(input,false) on the same variant and decode the resulting sextets after removing the final two-character backslash-n separator"].

[Original evidence](<receipts/ebd3de8f4b6a94d14b9658d26ebae50ffd7bb4bdd8c1f0d63fad2290ffecf048.json>).


<a id="entries"></a>
### Public entries

<a id="entry-6fb4e6fa2fa0c237b1253729"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

