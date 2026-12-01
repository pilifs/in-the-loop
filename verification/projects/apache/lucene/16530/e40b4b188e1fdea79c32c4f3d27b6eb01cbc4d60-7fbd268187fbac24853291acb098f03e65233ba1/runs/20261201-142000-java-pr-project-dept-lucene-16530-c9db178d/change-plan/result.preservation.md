## Preservation review

- Registered checks [3 established](#claim-66f1207722e0b4185ae549f0).
- Control checks [1 established](#claim-113623862c101afc16f10e2a).
- Allowed differences [q1](#claim-66f1207722e0b4185ae549f0), [q2](#claim-065eeb845afbfed0c31afbfb), [q4](#claim-c4a6411f8dc89557bb80b802).
  [q1](#claim-66f1207722e0b4185ae549f0) applies {"allowedChanges": [{"expectedNew": {"return": "[x, y]|11|22"}, "input": 0}]}. Source {"kind": "selected claim", "record": "698ef148939c76d89fe4db4a470072390f06d0fe7bb60d2634638c4f8d901ecc"}.
  [q2](#claim-065eeb845afbfed0c31afbfb) applies {"allowedChanges": [{"expectedNew": {"return": "[y, x]|11|22"}, "input": 0}]}. Source {"kind": "selected claim", "record": "7d17e2737d704822a1d2107b8b13ab5b6083283506e167f50dfa66f1da897e1b"}.
  [q4](#claim-c4a6411f8dc89557bb80b802) applies {"allowedChanges": [{"expectedNew": {"return": "true|[x]|[]|11"}, "input": 0}]}. Source {"kind": "selected claim", "record": "46d9bcacf6346c01282f0e1935985c1d7282d462d06044c7d2e1ff69d863a0b2"}.
- Established [q1](#claim-66f1207722e0b4185ae549f0). Copy a→x then b→y
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-66f1207722e0b4185ae549f0"></a>
**q1** · supplied deployments · established

The observation is Copy a→x then b→y.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[x, y]|11|22"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "698ef148939c76d89fe4db4a470072390f06d0fe7bb60d2634638c4f8d901ecc"}.
The domain is [{"args": ["1"], "expected": {"return": "[]|11|22"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Copy a→x then b→y"].

[Original evidence](<receipts/5aa5bad6a9c1d59ae9872e3f583e67c042dc711c7c01eaf65621e505641a2d70.json>).

<a id="claim-065eeb845afbfed0c31afbfb"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the two copy calls.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[y, x]|11|22"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "7d17e2737d704822a1d2107b8b13ab5b6083283506e167f50dfa66f1da897e1b"}.
The domain is [{"args": ["2"], "expected": {"return": "[]|11|22"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the two copy calls"].

[Original evidence](<receipts/c03dcbe72edf5b3137c541dccfc7220bbfdea808a84d7f0ab033b4332a5ce293.json>).

<a id="claim-113623862c101afc16f10e2a"></a>
**q3** · supplied deployments · established

The observation is Create x directly with wrapper.createOutput and write byte 11.
The recorded intent is preserve, supplied by {"kind": "control", "record": "053c31c2c2ce4a9f31a5ff1044b64f25ddfa898b0331c09ffec63fb25f95be76"}.
The domain is [{"args": ["3"], "expected": {"return": "[x]|11"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Create x directly with wrapper.createOutput and write byte 11"].

[Original evidence](<receipts/0f9f6e55729241415bb59df3edfaea3947252554c91a78fe86f0317a7b38e232.json>).

<a id="claim-c4a6411f8dc89557bb80b802"></a>
**q4** · supplied deployments · established

The observation is Make the wrapper's createOutput throw a designated IOException E for the fresh x before allocation; call just copyFrom(a,x).
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|[x]|[]|11"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "46d9bcacf6346c01282f0e1935985c1d7282d462d06044c7d2e1ff69d863a0b2"}.
The domain is [{"args": ["4"], "expected": {"return": "false|[]|[x]|11|11"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Make the wrapper's createOutput throw a designated IOException E for the fresh x before allocation; call just copyFrom(a,x)"].

[Original evidence](<receipts/8302e248ee12620ba6da3e60777d901ce36741e1a2c758fa43e91b4de0aabce3.json>).


<a id="entries"></a>
### Public entries

<a id="entry-81e2998e6675bb3e02c7836c"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

