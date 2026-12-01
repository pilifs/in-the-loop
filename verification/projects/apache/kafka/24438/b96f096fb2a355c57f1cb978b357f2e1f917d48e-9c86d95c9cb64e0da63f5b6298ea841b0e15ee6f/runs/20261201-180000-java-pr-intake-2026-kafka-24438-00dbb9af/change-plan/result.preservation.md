## Preservation review

- Registered checks [4 established](#claim-c8c557da386d9e44ec7e69ad).
- Control checks [1 established](#claim-e1523066bb629a954cb2c940).
- Allowed differences [q1](#claim-c8c557da386d9e44ec7e69ad), [q2](#claim-a5ca1df8e897b300c7e5a777).
  [q1](#claim-c8c557da386d9e44ec7e69ad) applies {"allowedChanges": [{"expectedNew": {"return": "absent|25"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2ffda67505f48677507958f85aeecb9ff1d8d7764a0f3f10af306c9645946981"}.
  [q2](#claim-a5ca1df8e897b300c7e5a777) applies {"allowedChanges": [{"expectedNew": {"return": "absent|17"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e219f701be34f8b8bc794637efc029f81bd058b59dc06d5a2082eb6f65868f81"}.
- Established [q1](#claim-c8c557da386d9e44ec7e69ad). Inspect the Java 25 JUnit setup invocation
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-c8c557da386d9e44ec7e69ad"></a>
**q1** · supplied deployments · established

The observation is Inspect the Java 25 JUnit setup invocation.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "absent|25"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2ffda67505f48677507958f85aeecb9ff1d8d7764a0f3f10af306c9645946981"}.
The domain is [{"args": ["1"], "expected": {"return": "DEVELOCITY_ACCESS_KEY|25"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Inspect the Java 25 JUnit setup invocation"].

[Original evidence](<receipts/f18c797d4205896cc436c5caac38676d8bfe37c702e1c078f1371f6cc42cb677.json>).

<a id="claim-a5ca1df8e897b300c7e5a777"></a>
**q2** · supplied deployments · established

The observation is Change only the matrix's Java version from 25 to 17.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "absent|17"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e219f701be34f8b8bc794637efc029f81bd058b59dc06d5a2082eb6f65868f81"}.
The domain is [{"args": ["2"], "expected": {"return": "DEVELOCITY_ACCESS_KEY|17"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the matrix's Java version from 25 to 17"].

[Original evidence](<receipts/479afd745bcac59722f8e6d9513d111d33517b40b6c1e1d2363cb11592577f9b.json>).

<a id="claim-e1523066bb629a954cb2c940"></a>
**q3** · supplied deployments · established

The observation is Inspect the Gradle setup in the separate `validate` job.
The recorded intent is preserve, supplied by {"kind": "control", "record": "3654c8981446dda2910e0189b878fc9f4913fcf6b5b0c9d816c50c1a0678ecd6"}.
The domain is [{"args": ["3"], "expected": {"return": "DEVELOCITY_ACCESS_KEY|25"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Inspect the Gradle setup in the separate `validate` job"].

[Original evidence](<receipts/24aeebefa74203e6c21a9be91546211c98a1696174125d2cd176581c21755995.json>).

<a id="claim-d5b6e4434a3f53902edba137"></a>
**q4** · supplied deployments · established

The observation is Follow the Java 25, nonflaky, ordinary JUnit artifact into the completion workflow. Give its selector a fixture page containing, in sequence, a JUnit XML artifact, this scan and a distinct Java 17 scan.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "efb61e4531b93dca7b934692b8ea4821108dd3409dea67a224c3e7493780df9e"}.
The domain is [{"args": ["4"], "expected": {"return": "build-scan-25-noflaky-nonew|[build-scan-25-noflaky-nonew, build-scan-17-noflaky-nonew]|build-scan-25-noflaky-nonew@314|true|DEVELOCITY_ACCESS_KEY"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Follow the Java 25, nonflaky, ordinary JUnit artifact into the completion workflow. Give its selector a fixture page containing, in sequence, a JUnit XML artifact, this scan and a distinct Java 17 scan"].

[Original evidence](<receipts/9bcde7703f6dfb76e997c7e9ae00367441f7fe9a0fa1cdc5f31a28df957d8998.json>).

<a id="claim-200399280fe2071da35bfc63"></a>
**q5** · supplied deployments · established

The observation is Supply a synthetic paginated artifact listing. Put the Java 25 scan on page one and the Java 17 scan only on the linked next page. Inspect the configured request and resulting matrix input.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "312e3b75e2e5f5467c7447fb90c20730ac8a10167bc6d1160198f6238bc26b77"}.
The domain is [{"args": ["5"], "expected": {"return": "pages=1|[build-scan-25-noflaky-nonew]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply a synthetic paginated artifact listing. Put the Java 25 scan on page one and the Java 17 scan only on the linked next page. Inspect the configured request and resulting matrix input"].

[Original evidence](<receipts/3425b317d090d93aa33ddf35663dc14d9ac3e8fa538bc74600860790dd053740.json>).


<a id="entries"></a>
### Public entries

<a id="entry-77574bf3872e969fa3bc1bfd"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

