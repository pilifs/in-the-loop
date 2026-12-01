## Preservation review

- Registered checks [1 blocked, 3 established](#claim-328695126670a097f1e52c92).
- Control checks [1 established](#claim-b95b952de2e5e1572ba97017).
- Allowed differences [q1](#claim-328695126670a097f1e52c92), [q4](#claim-c252bddf1271bb7bfc4072b4), [q5](#claim-2891efd1db27814ac0d7844c).
  [q1](#claim-328695126670a097f1e52c92) applies {"allowedChanges": [{"expectedNew": {"return": "IOException|Invalid schema in metadata: avro.schema|SchemaParseException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4b15a7e55e01b0cb89a5d507743968a093c156a1296241c296c28491465a034b"}.
  [q4](#claim-c252bddf1271bb7bfc4072b4) applies {"allowedChanges": [{"expectedNew": {"return": "IOException|Missing required metadata: avro.schema|null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "255de668e1c9cd8846d958d96a1d0b5d4d57970e3428bd19161a17339b770b5e"}.
  [q5](#claim-2891efd1db27814ac0d7844c) applies {"allowedChanges": [{"expectedNew": {"return": "checked|Missing required metadata: avro.schema|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4c2f387ac533894a77429f896e688db1778f7442b5463c274f8c104ab4a8fa67"}.
- Established [q1](#claim-328695126670a097f1e52c92). For the schema view return a JSON enum named E with duplicate symbols X,X.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-328695126670a097f1e52c92"></a>
**q1** · supplied deployments · established

The observation is For the schema view return a JSON enum named E with duplicate symbols X,X..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IOException|Invalid schema in metadata: avro.schema|SchemaParseException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4b15a7e55e01b0cb89a5d507743968a093c156a1296241c296c28491465a034b"}.
The domain is [{"args": ["1"], "expected": {"return": "SchemaParseException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "For the schema view return a JSON enum named E with duplicate symbols X,X."].

[Original evidence](<receipts/a892c81f5d676530efb431348764d6083319af2ae6817d61b8a0e3a1cb3029ba.json>).

<a id="claim-72f2f8f8f64872aed30d7030"></a>
**q2** · supplied deployments · established

The observation is Change only the schema view to the valid JSON schema string "int" (including JSON quotes)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "3d709c98f0067c0fe3d06cda37850f4e27ce2c81d58dac57859a4226f54533b4"}.
The domain is [{"args": ["2"], "expected": {"return": "INT|[4, 9]|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the schema view to the valid JSON schema string \"int\" (including JSON quotes)."].

[Original evidence](<receipts/d4050320238046a09bcd0a4ec2c14f8acfa0b0b153c9ef466808ce3e1b4bf3b2.json>).

<a id="claim-b95b952de2e5e1572ba97017"></a>
**q3** · supplied deployments · established

The observation is Use the ordinary DataFileStream on the original bytes..
The recorded intent is preserve, supplied by {"kind": "control", "record": "49e8610e26486b302508a0d8e6c6ad750ea2f69ef2cf975fe4cb5077cdabcd51"}.
The domain is [{"args": ["3"], "expected": {"return": "INT|[4, 9]|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the ordinary DataFileStream on the original bytes."].

[Original evidence](<receipts/3423c25cf8e3eebd30eca28710956e196f12c55795360ec708bb4e19b50b8af0.json>).

<a id="claim-c252bddf1271bb7bfc4072b4"></a>
**q4** · supplied deployments · blocked

The observation is Apply the missing-value case in the landed reader's metadata view. Compare the reported diagnostic to the historical parent result in AVRO-4242..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IOException|Missing required metadata: avro.schema|null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "255de668e1c9cd8846d958d96a1d0b5d4d57970e3428bd19161a17339b770b5e"}.
The domain is [{"args": ["4"], "expected": {"return": "NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Apply the missing-value case in the landed reader's metadata view. Compare the reported diagnostic to the historical parent result in AVRO-4242."].
First missing evidence: 0.

[Original evidence](<receipts/6a1f73c877faee200984332740cb4c0f29c2e85490c6e452b14af904426134d8.json>).

<a id="claim-2891efd1db27814ac0d7844c"></a>
**q5** · supplied deployments · established

The observation is The valid two-record container with only the schema metadata view returning null. Classify checked I/O versus unchecked failures and inspect the landed diagnostic and cause..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "checked|Missing required metadata: avro.schema|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4c2f387ac533894a77429f896e688db1778f7442b5463c274f8c104ab4a8fa67"}.
The domain is [{"args": ["5"], "expected": {"return": "unchecked"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "The valid two-record container with only the schema metadata view returning null. Classify checked I/O versus unchecked failures and inspect the landed diagnostic and cause."].

[Original evidence](<receipts/660c5c71d826c7155c1994a9caa8f47687e21f370c8cad31e4077deab4785704.json>).


<a id="entries"></a>
### Public entries

<a id="entry-36621673f357c66e86a4ef7e"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

