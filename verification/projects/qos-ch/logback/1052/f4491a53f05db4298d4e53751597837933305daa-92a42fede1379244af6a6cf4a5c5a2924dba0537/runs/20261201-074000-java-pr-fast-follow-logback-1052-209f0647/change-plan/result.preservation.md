## Preservation review

- Registered checks [1 blocked, 3 established](#claim-5aee76d13f98205c07cd6458).
- Control checks [1 established](#claim-41c5493f70ca77dac4ac6bba).
- Allowed differences [q1](#claim-5aee76d13f98205c07cd6458), [q2](#claim-198abc3230a6c598eda829c1), [q4](#claim-3f2c61b970a0b12384bd4368), [q5](#claim-b77aa46c3d8e06d5da3f27af).
  [q1](#claim-5aee76d13f98205c07cd6458) applies {"allowedChanges": [{"expectedNew": {"return": "1,null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c7ae3ab7770ff071663c9a127b619d132af28df6eaef31daf5fb15d7073b41d2"}.
  [q2](#claim-198abc3230a6c598eda829c1) applies {"allowedChanges": [{"expectedNew": {"return": "null,0,1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "00d40326c3a9233f1a5787abd08d794ae378245c70321a9f7d33e1eeb15a81ad"}.
  [q4](#claim-3f2c61b970a0b12384bd4368) applies {"allowedChanges": [{"expectedNew": {"return": "1,null,null,1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e11b5c0f2dcfb91f0b81f86fb251450609f33d06080f8f94da0984e7e3c5fe0d"}.
  [q5](#claim-b77aa46c3d8e06d5da3f27af) applies {"allowedChanges": [{"expectedNew": {"return": "true,1,null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "919df595c9426ef35669a6b67e318ddf5d93ac719fe8f1fee2ed4087e77a91bc"}.
- Established [q1](#claim-5aee76d13f98205c07cd6458). Call start, read statuses, then encode.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-5aee76d13f98205c07cd6458"></a>
**q1** · supplied deployments · established

The observation is Call start, read statuses, then encode..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c7ae3ab7770ff071663c9a127b619d132af28df6eaef31daf5fb15d7073b41d2"}.
The domain is [{"args": ["1"], "expected": {"return": "0,NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call start, read statuses, then encode."].

[Original evidence](<receipts/25e1cc96aa3e834d2e8c90b2159286676323c74a06e5b183c1e62d2f6a37a8cf.json>).

<a id="claim-198abc3230a6c598eda829c1"></a>
**q2** · supplied deployments · blocked

The observation is Reverse only start and encode. Read statuses after each operation..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "null,0,1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "00d40326c3a9233f1a5787abd08d794ae378245c70321a9f7d33e1eeb15a81ad"}.
The domain is [{"args": ["2"], "expected": {"return": "NullPointerException,0,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only start and encode. Read statuses after each operation."].
First missing evidence: 0.

[Original evidence](<receipts/caee2762340d1941887ffbbfd2075c27eeab1187cc24fdf621e0d914c9de3933.json>).

<a id="claim-41c5493f70ca77dac4ac6bba"></a>
**q3** · supplied deployments · established

The observation is Install a layout that returns the event string, then use the original call order..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4c174bd89ce495024a679556d91c55feb937d9b1c0e7e81df295a413a9b79287"}.
The domain is [{"args": ["3"], "expected": {"return": "0,6f6e65"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Install a layout that returns the event string, then use the original call order."].

[Original evidence](<receipts/f0c820a63322f5caa811c5e5bffab7680dcc886c3fb7816b8e76bd394e7eab16.json>).

<a id="claim-3f2c61b970a0b12384bd4368"></a>
**q4** · supplied deployments · established

The observation is On the original unset receiver, call start once and encode two different events consecutively..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,null,null,1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e11b5c0f2dcfb91f0b81f86fb251450609f33d06080f8f94da0984e7e3c5fe0d"}.
The domain is [{"args": ["4"], "expected": {"return": "0,NullPointerException,NullPointerException,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the original unset receiver, call start once and encode two different events consecutively."].

[Original evidence](<receipts/4aa9ea9f9ce5ee0f7d49b408c5aeb8d0c1a50c10be953c4bf4c05e4806f01225.json>).

<a id="claim-b77aa46c3d8e06d5da3f27af"></a>
**q5** · supplied deployments · established

The observation is Call start on the invalid encoder; check isStarted(), then attempt encoding a known event whenever it reports true..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,1,null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "919df595c9426ef35669a6b67e318ddf5d93ac719fe8f1fee2ed4087e77a91bc"}.
The domain is [{"args": ["5"], "expected": {"return": "true,0,NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call start on the invalid encoder; check isStarted(), then attempt encoding a known event whenever it reports true."].

[Original evidence](<receipts/f807065e16dbb09ba563cd72c7b96fa2d9c623df46af57d86c8f7c017e8dd534.json>).


<a id="entries"></a>
### Public entries

<a id="entry-4f8423956ef6f6af5601d3fd"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

