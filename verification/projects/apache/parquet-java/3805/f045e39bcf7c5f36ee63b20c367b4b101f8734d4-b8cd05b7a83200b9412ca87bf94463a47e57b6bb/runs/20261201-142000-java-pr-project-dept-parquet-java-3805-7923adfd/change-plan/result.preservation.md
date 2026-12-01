## Preservation review

- Registered checks [3 established](#claim-eac7e2826d3f632bd1390bdd).
- Control checks [1 established](#claim-63fb4a1abcf02a4ea3a799a4).
- Allowed differences [q101](#claim-eac7e2826d3f632bd1390bdd), [q102](#claim-407f0345c23074b86acecbc0), [q104](#claim-900f09d179c3a1303bd477d5).
  [q101](#claim-eac7e2826d3f632bd1390bdd) applies {"allowedChanges": [{"expectedNew": {"return": "exact|[3, 8]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c5e0fb77d2a6f8c2ee0a0004fdc5f74c4c993ae1fa4f319764ab13fd294dbeb6"}.
  [q102](#claim-407f0345c23074b86acecbc0) applies {"allowedChanges": [{"expectedNew": {"return": "exact|[8, 3]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c58a150aaded0e6890f87155a57435577494ba4007039f09b55836f984604a74"}.
  [q104](#claim-900f09d179c3a1303bd477d5) applies {"allowedChanges": [{"expectedNew": {"return": "exact|[3, 8]|exact|2|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e057ce5f42160f40950c194b4ea1d7827380a6d73c7f3cd4010aff9ec3c3247c"}.
- Established [q101](#claim-eac7e2826d3f632bd1390bdd). Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. After a successful close, call getDataSize()
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-eac7e2826d3f632bd1390bdd"></a>
**q101** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. After a successful close, call getDataSize().
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "exact|[3, 8]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c5e0fb77d2a6f8c2ee0a0004fdc5f74c4c993ae1fa4f319764ab13fd294dbeb6"}.
The domain is [{"args": ["1"], "expected": {"return": "NullPointerException|[3, 8]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. After a successful close, call getDataSize()"].

[Original evidence](<receipts/839baa8cd7122f4b57794c9ff10854ccc4caf105906e95c2ea0981c3186d7bb5.json>).

<a id="claim-407f0345c23074b86acecbc0"></a>
**q102** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the two input rows to 8 then 3.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "exact|[8, 3]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c58a150aaded0e6890f87155a57435577494ba4007039f09b55836f984604a74"}.
The domain is [{"args": ["2"], "expected": {"return": "NullPointerException|[8, 3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the two input rows to 8 then 3"].

[Original evidence](<receipts/ecd535b2498495bfc46b70921e4eebbb992bcfbb8652e338996655618806578f.json>).

<a id="claim-63fb4a1abcf02a4ea3a799a4"></a>
**q103** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Inspect getDataSize immediately after constructing an otherwise identical writer, before writing any row.
The recorded intent is preserve, supplied by {"kind": "control", "record": "59786bd3533bc0f1b2be7be8ee52e606280034f9b5f443d42c875d1cc9dd2221"}.
The domain is [{"args": ["3"], "expected": {"return": "0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Inspect getDataSize immediately after constructing an otherwise identical writer, before writing any row"].

[Original evidence](<receipts/a3687e0c23999e3a79d08b5cda7043a74fdd30cdc570973b818702c8682523bc.json>).

<a id="claim-900f09d179c3a1303bd477d5"></a>
**q104** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Close the original writer a second time and repeat getDataSize; expose the frozen bytes through a seekable in-memory InputFile to ParquetFileReader.open, and read its public getRecordCount().
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "exact|[3, 8]|exact|2|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e057ce5f42160f40950c194b4ea1d7827380a6d73c7f3cd4010aff9ec3c3247c"}.
The domain is [{"args": ["4"], "expected": {"return": "NullPointerException|[3, 8]|NullPointerException|2|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Close the original writer a second time and repeat getDataSize; expose the frozen bytes through a seekable in-memory InputFile to ParquetFileReader.open, and read its public getRecordCount()"].

[Original evidence](<receipts/1e3da8b36f07e84b411b42fa5077f4f3cd5da46f4a820a85236487ddb7ca8244.json>).


<a id="entries"></a>
### Public entries

<a id="entry-33664c2d54ebd288da855ee1"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

