## Preservation review

- Registered checks [3 established](#claim-896efcea0eb5e3e171263374).
- Control checks [1 established](#claim-5a16a9a7df0ca4a27b2b126f).
- Allowed differences [q1](#claim-896efcea0eb5e3e171263374), [q4](#claim-4db17fc7963b24effdaa4603).
  [q1](#claim-896efcea0eb5e3e171263374) applies {"allowedChanges": [{"expectedNew": {"return": "true|0d0a"}, "input": 0}]}. Source {"kind": "selected claim", "record": "8d3c38d0df41e592e7e5c595ba042ad13791ce354add1ae179066e5a810abd34"}.
  [q4](#claim-4db17fc7963b24effdaa4603) applies {"allowedChanges": [{"expectedNew": {"return": "~"}, "input": 0}]}. Source {"kind": "selected claim", "record": "aa4d75f1c1530fb546e5b9a834ddae0cf953bb28e20bfd91360a1954d10a5cbe"}.
- Established [q1](#claim-896efcea0eb5e3e171263374). Message returns null parameters and text plain.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-896efcea0eb5e3e171263374"></a>
**q1** · supplied deployments · established

The observation is Message returns null parameters and text plain..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|0d0a"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8d3c38d0df41e592e7e5c595ba042ad13791ce354add1ae179066e5a810abd34"}.
The domain is [{"args": ["1"], "expected": {"return": "NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Message returns null parameters and text plain."].

[Original evidence](<receipts/f7cb013a6f2ea0e655028df109a7d7f67d2796f33c23eae27a8ee32da83d70b1.json>).

<a id="claim-2c4bf39ea4f0805d09810ced"></a>
**q2** · supplied deployments · established

The observation is Change only the parameters result from null to new Object[0]..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "560fb840bb86eaf94bdcb3707a2cc822b9be5ef620c60474c0fc1c997b3bdb93"}.
The domain is [{"args": ["2"], "expected": {"return": "true|0d0a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the parameters result from null to new Object[0]."].

[Original evidence](<receipts/6f7e7f7acf9628ecf4b1b4cc0580ea2e280d5dd5fb4aad61eb859a6a6e2f872b.json>).

<a id="claim-5a16a9a7df0ca4a27b2b126f"></a>
**q3** · supplied deployments · established

The observation is Return a two-element array [A,B]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "1925e9d8f61bc0cd44efd764265ad42908379c57e535e88df106c2479a82525a"}.
The domain is [{"args": ["3"], "expected": {"return": "true|412c420d0a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Return a two-element array [A,B]."].

[Original evidence](<receipts/b305ed69774af42d1c1562b415677754df149546ef70a3020a26a1530cc056f5.json>).

<a id="claim-4db17fc7963b24effdaa4603"></a>
**q4** · supplied deployments · established

The observation is Use the intent event with CsvParameterLayout.createLayout(CSVFormat.DEFAULT.withRecordSeparator("~"))..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "~"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "aa4d75f1c1530fb546e5b9a834ddae0cf953bb28e20bfd91360a1954d10a5cbe"}.
The domain is [{"args": ["4"], "expected": {"return": "NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the intent event with CsvParameterLayout.createLayout(CSVFormat.DEFAULT.withRecordSeparator(\"~\"))."].

[Original evidence](<receipts/49637b259d8723dd2b8037d1dce8a27664359623b68dab73d32563fdd4cc3a64.json>).


<a id="entries"></a>
### Public entries

<a id="entry-1b269d36d0baaeef91098ee5"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

