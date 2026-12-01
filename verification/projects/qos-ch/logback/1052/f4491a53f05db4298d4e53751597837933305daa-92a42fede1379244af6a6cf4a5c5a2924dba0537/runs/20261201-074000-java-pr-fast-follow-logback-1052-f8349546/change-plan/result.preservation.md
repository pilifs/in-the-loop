## Preservation review

- Registered checks [4 established](#claim-023337fca56b8102dafc7e6f).
- Control checks [1 established](#claim-b85a6d23c87d04956516dc06).
- Allowed differences [q1](#claim-023337fca56b8102dafc7e6f), [q2](#claim-9d6126dce4a4496dbb5bc5aa), [q4](#claim-cea20d0c8408060fb32e5a78), [q5](#claim-e23d697929f41d7a429723ea).
  [q1](#claim-023337fca56b8102dafc7e6f) applies {"allowedChanges": [{"expectedNew": {"return": "1,null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c7ae3ab7770ff071663c9a127b619d132af28df6eaef31daf5fb15d7073b41d2"}.
  [q2](#claim-9d6126dce4a4496dbb5bc5aa) applies {"allowedChanges": [{"expectedNew": {"return": "null,0,1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "00d40326c3a9233f1a5787abd08d794ae378245c70321a9f7d33e1eeb15a81ad"}.
  [q4](#claim-cea20d0c8408060fb32e5a78) applies {"allowedChanges": [{"expectedNew": {"return": "1,null,null,1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e11b5c0f2dcfb91f0b81f86fb251450609f33d06080f8f94da0984e7e3c5fe0d"}.
  [q5](#claim-e23d697929f41d7a429723ea) applies {"allowedChanges": [{"expectedNew": {"return": "true,1,null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "919df595c9426ef35669a6b67e318ddf5d93ac719fe8f1fee2ed4087e77a91bc"}.
- Established [q1](#claim-023337fca56b8102dafc7e6f). Call start, read statuses, then encode.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-023337fca56b8102dafc7e6f"></a>
**q1** · supplied deployments · established

The observation is Call start, read statuses, then encode..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c7ae3ab7770ff071663c9a127b619d132af28df6eaef31daf5fb15d7073b41d2"}.
The domain is [{"args": ["1"], "expected": {"return": "0,NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call start, read statuses, then encode."].

[Original evidence](<receipts/b2bbe35c1bb2aa29ec39579e8761f4b85577d10f69cdb2a178dc3c9ddbe32536.json>).

<a id="claim-9d6126dce4a4496dbb5bc5aa"></a>
**q2** · supplied deployments · established

The observation is Reverse only start and encode. Read statuses after each operation..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "null,0,1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "00d40326c3a9233f1a5787abd08d794ae378245c70321a9f7d33e1eeb15a81ad"}.
The domain is [{"args": ["2"], "expected": {"return": "NullPointerException,0,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only start and encode. Read statuses after each operation."].

[Original evidence](<receipts/153a360084f66556066b13e813773c65c73d1b2bf7f43258abd0871946d97044.json>).

<a id="claim-b85a6d23c87d04956516dc06"></a>
**q3** · supplied deployments · established

The observation is Install a layout that returns the event string, then use the original call order..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4c174bd89ce495024a679556d91c55feb937d9b1c0e7e81df295a413a9b79287"}.
The domain is [{"args": ["3"], "expected": {"return": "0,6f6e65"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Install a layout that returns the event string, then use the original call order."].

[Original evidence](<receipts/6b57fbb9a6b517ecfe06f7fb0322886ef9bbfef3074c40c6e6c18630108ef3e2.json>).

<a id="claim-cea20d0c8408060fb32e5a78"></a>
**q4** · supplied deployments · established

The observation is On the original unset receiver, call start once and encode two different events consecutively..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,null,null,1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e11b5c0f2dcfb91f0b81f86fb251450609f33d06080f8f94da0984e7e3c5fe0d"}.
The domain is [{"args": ["4"], "expected": {"return": "0,NullPointerException,NullPointerException,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the original unset receiver, call start once and encode two different events consecutively."].

[Original evidence](<receipts/e6a46d0618fe35739fac6fd7ca453518673f085158aac364197a4d40df1eccbd.json>).

<a id="claim-e23d697929f41d7a429723ea"></a>
**q5** · supplied deployments · established

The observation is Call start on the invalid encoder; check isStarted(), then attempt encoding a known event whenever it reports true..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,1,null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "919df595c9426ef35669a6b67e318ddf5d93ac719fe8f1fee2ed4087e77a91bc"}.
The domain is [{"args": ["5"], "expected": {"return": "true,0,NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call start on the invalid encoder; check isStarted(), then attempt encoding a known event whenever it reports true."].

[Original evidence](<receipts/892f7c4d835e5e503a287bed016278b4ca1e7269ab97a8e338b54171443a7595.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c6ae08e136022d04184afb94"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

