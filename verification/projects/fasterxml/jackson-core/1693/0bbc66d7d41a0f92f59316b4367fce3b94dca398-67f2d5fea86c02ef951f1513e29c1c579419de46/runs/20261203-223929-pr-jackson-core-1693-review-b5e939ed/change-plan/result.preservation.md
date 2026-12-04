## Preservation review

- Registered checks [8 established](#claim-9f8ddee52e2ac7722fdbdec6).
- Control checks [2 established](#claim-23eb37dabfd74dbd4619fd27).
- Allowed differences [q1](#claim-9f8ddee52e2ac7722fdbdec6), [q2](#claim-25ca8589a1d1f993e1439e75), [q6](#claim-07210050901e85a99cfa8265), [q8](#claim-e84ec8d3a51f8e39a0f22b7e).
  [q1](#claim-9f8ddee52e2ac7722fdbdec6) applies {"allowedChanges": [{"expectedNew": {"return": "File(decorations=1,E[],closed),Path(decorations=1,E[],closed)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "99f6a05351722e84ccd107aaa5d49b8d1d9c53113964485db8938ab5f21b334a"}.
  [q2](#claim-25ca8589a1d1f993e1439e75) applies {"allowedChanges": [{"expectedNew": {"return": "Path(decorations=1,E[],closed),File(decorations=1,E[],closed)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6eb87c6fdda84e60d01fa359cec6cf65a52628b39b9777736339437ea5499070"}.
  [q6](#claim-07210050901e85a99cfa8265) applies {"allowedChanges": [{"expectedNew": {"return": "decorate,backend(sameStream),close,release,catch(E[])"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e28d598c7040bd589d0af550f247f092896510c733e4d619302fb2a4ad3b9fa7"}.
  [q8](#claim-e84ec8d3a51f8e39a0f22b7e) applies {"allowedChanges": [{"expectedNew": {"return": "pool=0,close=1,catch=IllegalArgumentException,pool=0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "187a861adc9f9dee2d6a547ba0adf1431c16dd63f914cd559d123e0e2d7b5067"}.
- Established [q1](#claim-9f8ddee52e2ac7722fdbdec6). Call the File overload, then the Path overload on the same regular file. Probe each captured stream immediately after its call fails.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-9f8ddee52e2ac7722fdbdec6"></a>
**q1** · supplied deployments · established

The observation is Call the File overload, then the Path overload on the same regular file. Probe each captured stream immediately after its call fails..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "File(decorations=1,E[],closed),Path(decorations=1,E[],closed)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "99f6a05351722e84ccd107aaa5d49b8d1d9c53113964485db8938ab5f21b334a"}.
The domain is [{"args": ["q1"], "expected": {"return": "File(decorations=1,E[],91),Path(decorations=1,E[],91)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call the File overload, then the Path overload on the same regular file. Probe each captured stream immediately after its call fails."].

[Original evidence](<receipts/b23c539e85e911609f18ecabb935acfbda4be0b5309ddab3c2677e52eab9585b.json>).

<a id="claim-25ca8589a1d1f993e1439e75"></a>
**q2** · supplied deployments · established

The observation is Reverse only the overload order in Q1, calling Path first and File second. Keep the file, bytes, configuration, callback policy and timing of both probes fixed..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "Path(decorations=1,E[],closed),File(decorations=1,E[],closed)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6eb87c6fdda84e60d01fa359cec6cf65a52628b39b9777736339437ea5499070"}.
The domain is [{"args": ["q2"], "expected": {"return": "Path(decorations=1,E[],91),File(decorations=1,E[],91)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the overload order in Q1, calling Path first and File second. Keep the file, bytes, configuration, callback policy and timing of both probes fixed."].

[Original evidence](<receipts/fb4e2b0e38c3c5ddc29b5d65c2c0aeba7b2df66c4980764958add3535c9f9c0b.json>).

<a id="claim-23eb37dabfd74dbd4619fd27"></a>
**q3** · supplied deployments · established

The observation is Pass a caller-owned, close-counting stream over the same bytes to createParser(ctx, stream). The same decorator saves it and throws E before reading..
The recorded intent is preserve, supplied by {"kind": "control", "record": "ef063c3914a06090e302e43af8592627c6fdd9213f388275bc6e4f21e42a2d07"}.
The domain is [{"args": ["q3"], "expected": {"return": "decorations=1,sameInput,catch(E[]),close=0,read=91"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass a caller-owned, close-counting stream over the same bytes to createParser(ctx, stream). The same decorator saves it and throws E before reading."].

[Original evidence](<receipts/e0501eaddfa47efa7b524c3e2853b6e3e28aa0d57dc0b2d69692b2f40d5dbf20.json>).

<a id="claim-0c577e1ab86f2d5bac0e4a01"></a>
**q4** · supplied deployments · established

The observation is Pass the UTF-8 byte array for ["x"] to createParser(ctx, bytes) with no decorator and a fresh bounded pool of capacity one. Drain nextToken(), read getString() on the string, close the parser, then inspect the pool..
The recorded intent is preserve, supplied by {"kind": "control", "record": "e4035cb7980d746a948c9a32571fca54305b9d3c9c208946b20e618b38c9591c"}.
The domain is [{"args": ["q4"], "expected": {"return": "pool=0,START_ARRAY,VALUE_STRING(x),END_ARRAY,null,close=ok,pool=1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass the UTF-8 byte array for [\"x\"] to createParser(ctx, bytes) with no decorator and a fresh bounded pool of capacity one. Drain nextToken(), read getString() on the string, close the parser, then inspect the pool."].

[Original evidence](<receipts/145a7f2f48c2bf807e0b238b58d442729720250dc6bbfd12224e8d0e600abad1.json>).

<a id="claim-d76f6e7dcc21589941edd381"></a>
**q5** · supplied deployments · established

The observation is Use the byte-array decorator to return a stream. Its first read throws E. Its close records the call and throws C. The recording pool throws R when the recycler is returned..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "13f5077bdec566c42293424fbcf35b9f08e6f07283b3c21a21fa25241a53a2ae"}.
The domain is [{"args": ["q5"], "expected": {"return": "decorate,read,close,release,catch(E[C,R])"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the byte-array decorator to return a stream. Its first read throws E. Its close records the call and throws C. The recording pool throws R when the recycler is returned."].

[Original evidence](<receipts/1a0ab0bd9c2b33e63377b1e5073b459c4f032bb4cfaced6a251207565e0b3e74.json>).

<a id="claim-07210050901e85a99cfa8265"></a>
**q6** · supplied deployments · established

The observation is Call the inherited byte-array overload on a minimal BinaryTSFactory backend. Its byte-array decorator supplies a close-counting stream. The backend records entry with that stream and immediately throws E. Stream close and pool release succeed..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "decorate,backend(sameStream),close,release,catch(E[])"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e28d598c7040bd589d0af550f247f092896510c733e4d619302fb2a4ad3b9fa7"}.
The domain is [{"args": ["q6"], "expected": {"return": "decorate,backend(sameStream),release,catch(E[])"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call the inherited byte-array overload on a minimal BinaryTSFactory backend. Its byte-array decorator supplies a close-counting stream. The backend records entry with that stream and immediately throws E. Stream close and pool release succeed."].

[Original evidence](<receipts/82a6063de09da45bfb32dabeb112722a313705af8dafd14a26fbb10f0de20640.json>).

<a id="claim-8646ee8edf6ce14bfa1375de"></a>
**q7** · supplied deployments · established

The observation is Return an in-memory stream for the byte array as in Q5. This time both its first read and its close throw the very same E. Use a pool whose release succeeds. Inspect the throwable leaving createParser and E.getSuppressed()..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "5974763608f9b6072eb04307db428856d0b1b3ed3146b317327095a03f3c789b"}.
The domain is [{"args": ["q7"], "expected": {"return": "read=1,close=1,catch=IllegalArgumentException!=E,E[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Return an in-memory stream for the byte array as in Q5. This time both its first read and its close throw the very same E. Use a pool whose release succeeds. Inspect the throwable leaving createParser and E.getSuppressed()."].

[Original evidence](<receipts/663f91bf0bc1117ae091122abc7f845c0511f78d42ec705b5877660538770794.json>).

<a id="claim-e84ec8d3a51f8e39a0f22b7e"></a>
**q8** · supplied deployments · established

The observation is Repeat Q7 independently with a fresh JsonRecyclerPools.newBoundedPool(1). Read pooledCount() before the call and after catching the exception. Use fresh stream and exception objects..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "pool=0,close=1,catch=IllegalArgumentException,pool=0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "187a861adc9f9dee2d6a547ba0adf1431c16dd63f914cd559d123e0e2d7b5067"}.
The domain is [{"args": ["q8"], "expected": {"return": "pool=0,close=1,catch=IllegalArgumentException,pool=1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat Q7 independently with a fresh JsonRecyclerPools.newBoundedPool(1). Read pooledCount() before the call and after catching the exception. Use fresh stream and exception objects."].

[Original evidence](<receipts/0529e56096e8d1c56bab09cecb71b8f0b2fdb93c967b0a319b0c73ca58c267cb.json>).

<a id="claim-939fd871f042b858ca14296f"></a>
**q9** · supplied deployments · established

The observation is On File, save the raw stream. Return a FilterInputStream over it whose first bulk read throws E without consuming a byte and whose close records one call then throws C before closing the delegate. Probe the raw stream at catch. Close the raw handle in a finally block after the probe..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9cd646a657e8ccc3fbccae4c168235466a132ca4b9eaebabe43bed9b28a4c454"}.
The domain is [{"args": ["q9"], "expected": {"return": "decorate,read,closeWrapper,catch(E[C]),raw=91"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On File, save the raw stream. Return a FilterInputStream over it whose first bulk read throws E without consuming a byte and whose close records one call then throws C before closing the delegate. Probe the raw stream at catch. Close the raw handle in a finally block after the probe."].

[Original evidence](<receipts/098c448544ef13dab815cc7b3c2116c8957443864a35dda6f8d36d3f339f4df9.json>).

<a id="claim-c8dce09de00be5e8a3a9a1c6"></a>
**q10** · supplied deployments · established

The observation is Return the counting in-memory stream for the byte array. Make only its first read throw a fresh AssertionError A. Its close would succeed. Use a fresh empty bounded pool of capacity one..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "35beeb1c64d23093cc94926d2796eafae5678a8f3769712e82d8dee642b21cab"}.
The domain is [{"args": ["q10"], "expected": {"return": "decorate,read,catch(A),close=0,pool=0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Return the counting in-memory stream for the byte array. Make only its first read throw a fresh AssertionError A. Its close would succeed. Use a fresh empty bounded pool of capacity one."].

[Original evidence](<receipts/0f2ae22fb5ea6d1fcc65185d65027294845928505db7630f81b8bc60b0f7ab77.json>).


<a id="entries"></a>
### Public entries

<a id="entry-d42b0fbe0b0676cfe4259efa"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

