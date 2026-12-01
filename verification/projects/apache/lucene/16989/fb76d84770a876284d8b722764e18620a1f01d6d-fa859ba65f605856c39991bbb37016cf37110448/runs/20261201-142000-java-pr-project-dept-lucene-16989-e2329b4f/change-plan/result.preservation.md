## Preservation review

- Registered checks [3 established](#claim-0317bf79c1280406e1110046).
- Control checks [1 established](#claim-c2a9e0409c490e8c289926e9).
- Allowed differences none recorded explicitly.
- Established [q2](#claim-0317bf79c1280406e1110046). Reverse only that relative order to [tag becomes eligible, publish metadata generation]. Keep the target segment, field names and values fixed.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-0317bf79c1280406e1110046"></a>
**q2** · supplied deployments · established

The observation is Reverse only that relative order to [tag becomes eligible, publish metadata generation]. Keep the target segment, field names and values fixed..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "1a4ea2d795de4b852dbaa2ba88c08c6a2e46ac7f1fc4e94606418228fe7f81a7"}.
The domain is [{"args": ["2"], "expected": {"return": "[NUMERIC,BINARY]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only that relative order to [tag becomes eligible, publish metadata generation]. Keep the target segment, field names and values fixed."].

[Original evidence](<receipts/df185d889193901dae7fa274409da07301f98496ef527219b4ed4adb292f4d04.json>).

<a id="claim-c2a9e0409c490e8c289926e9"></a>
**q3** · supplied deployments · established

The observation is Publish only the numeric change in a segment where tag has never been requested. Use a separate seed segment with tag="c"..
The recorded intent is preserve, supplied by {"kind": "control", "record": "f50fd6a021d0b3d4d8adf56cf22f3c4b634baa35456795c838e94a416951d6e0"}.
The domain is [{"args": ["3"], "expected": {"return": "[NUMERIC,absent]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Publish only the numeric change in a segment where tag has never been requested. Use a separate seed segment with tag=\"c\"."].

[Original evidence](<receipts/685e821f13442aae8599e2f093297895d3945795af0cabc74ebade237cf62d08.json>).

<a id="claim-4dd25da6e10674f137ca7ab6"></a>
**q4** · supplied deployments · established

The observation is On a completed update history, capture a DirectoryReader before changing target A.tag, then update it to a, commit and open an independent reader. Read A and seed C by unique term and map the hit to its leaf before each advanceExact..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9847afb4f0840f5c3f248d37f6a130307ca5272e2399d42c20c907743148160f"}.
The domain is [{"args": ["4"], "expected": {"return": "absent,1|c,absent|a,7|c,absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a completed update history, capture a DirectoryReader before changing target A.tag, then update it to a, commit and open an independent reader. Read A and seed C by unique term and map the hit to its leaf before each advanceExact."].

[Original evidence](<receipts/723a310590e25e53b03b5febb894b74b5eaf514afe29fae8044ae902b5284f95.json>).

<a id="claim-ce3be4617666ac1026f1eecb"></a>
**q5** · supplied deployments · established

The observation is Inspect the public FieldInfosFormat.write signature and the target segment’s numeric-only metadata publication on the registered serial history..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "d4e8c99a29d14be0cfc63dbd1d956e715c8e6728e2ca96218a31e280fc7df1fc"}.
The domain is [{"args": ["5"], "expected": {"return": "[Directory, SegmentInfo, String, FieldInfos, IOContext]|[NUMERIC,absent]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Inspect the public FieldInfosFormat.write signature and the target segment’s numeric-only metadata publication on the registered serial history."].

[Original evidence](<receipts/7573ed8eda05438806eaf3a7f8fab337d329f48dfb10c23f98aa5fe32cd22c13.json>).


<a id="entries"></a>
### Public entries

<a id="entry-d19922be499dc2c661111676"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

