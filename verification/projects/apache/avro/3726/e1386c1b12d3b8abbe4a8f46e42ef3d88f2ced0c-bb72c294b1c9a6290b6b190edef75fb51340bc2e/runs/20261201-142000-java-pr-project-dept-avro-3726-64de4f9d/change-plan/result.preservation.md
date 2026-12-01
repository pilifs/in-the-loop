## Preservation review

- Registered checks [1 blocked, 2 established](#claim-613f6198d5a59c76c397ccda).
- Control checks [1 established](#claim-163b48e449b35b256ccc1ac1).
- Allowed differences [q1](#claim-613f6198d5a59c76c397ccda), [q4](#claim-1dba2725e71776d316203ed8).
  [q1](#claim-613f6198d5a59c76c397ccda) applies {"allowedChanges": [{"expectedNew": {"return": "IOException|Invalid schema in metadata: avro.schema|SchemaParseException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4b15a7e55e01b0cb89a5d507743968a093c156a1296241c296c28491465a034b"}.
  [q4](#claim-1dba2725e71776d316203ed8) applies {"allowedChanges": [{"expectedNew": {"return": "IOException|Missing required metadata: avro.schema|null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "255de668e1c9cd8846d958d96a1d0b5d4d57970e3428bd19161a17339b770b5e"}.
- Established [q1](#claim-613f6198d5a59c76c397ccda). For the schema view return a JSON enum named E with duplicate symbols X,X.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-613f6198d5a59c76c397ccda"></a>
**q1** · supplied deployments · established

The observation is For the schema view return a JSON enum named E with duplicate symbols X,X..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IOException|Invalid schema in metadata: avro.schema|SchemaParseException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4b15a7e55e01b0cb89a5d507743968a093c156a1296241c296c28491465a034b"}.
The domain is [{"args": ["1"], "expected": {"return": "SchemaParseException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "For the schema view return a JSON enum named E with duplicate symbols X,X."].

[Original evidence](<receipts/79ef350169c4279bca7039832c89dbabc309a3e98ddc487583b6e8c64eedbb21.json>).

<a id="claim-f17286e391701983b28c1784"></a>
**q2** · supplied deployments · established

The observation is Change only the schema view to the valid JSON schema string "int" (including JSON quotes)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "3d709c98f0067c0fe3d06cda37850f4e27ce2c81d58dac57859a4226f54533b4"}.
The domain is [{"args": ["2"], "expected": {"return": "INT|[4, 9]|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the schema view to the valid JSON schema string \"int\" (including JSON quotes)."].

[Original evidence](<receipts/d000566b7ea1852ff516f9144cb00fe93f2384b9cd236e1b9e18e156fa0fd117.json>).

<a id="claim-163b48e449b35b256ccc1ac1"></a>
**q3** · supplied deployments · established

The observation is Use the ordinary DataFileStream on the original bytes..
The recorded intent is preserve, supplied by {"kind": "control", "record": "49e8610e26486b302508a0d8e6c6ad750ea2f69ef2cf975fe4cb5077cdabcd51"}.
The domain is [{"args": ["3"], "expected": {"return": "INT|[4, 9]|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the ordinary DataFileStream on the original bytes."].

[Original evidence](<receipts/d40dad05d99f978ee5e0548f7d6385cb69e3100e4e3b170690c68c05fb3f41f6.json>).

<a id="claim-1dba2725e71776d316203ed8"></a>
**q4** · supplied deployments · blocked

The observation is Apply the missing-value case in the landed reader's metadata view. Compare the reported diagnostic to the historical parent result in AVRO-4242..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IOException|Missing required metadata: avro.schema|null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "255de668e1c9cd8846d958d96a1d0b5d4d57970e3428bd19161a17339b770b5e"}.
The domain is [{"args": ["4"], "expected": {"return": "NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Apply the missing-value case in the landed reader's metadata view. Compare the reported diagnostic to the historical parent result in AVRO-4242."].
First missing evidence: 0.

[Original evidence](<receipts/44c20ed2e825d3f666b70d0b32dd5585a79c795cb52bbb68aca6fba435122ada.json>).


<a id="entries"></a>
### Public entries

<a id="entry-2b3b8cdc3d41fdabc7acc138"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

