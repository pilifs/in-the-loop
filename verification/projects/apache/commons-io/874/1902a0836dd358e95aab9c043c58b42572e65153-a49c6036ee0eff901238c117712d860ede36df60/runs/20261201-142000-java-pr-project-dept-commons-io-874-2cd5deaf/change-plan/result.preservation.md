## Preservation review

- Registered checks [4 established](#claim-e2f3d89f1e2cecef593437c3).
- Control checks [1 established](#claim-b56b9054a2db9a239c8d9589).
- Allowed differences [q1](#claim-e2f3d89f1e2cecef593437c3), [q4](#claim-daceca1796077a9449e7d697), [q5](#claim-594c8b7c1c7de9b587607a27).
  [q1](#claim-e2f3d89f1e2cecef593437c3) applies {"allowedChanges": [{"expectedNew": {"return": "65|MalformedInputException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d2d457675b680b5e84f4cbb10597368284ca43592300a2c08f9ae93cdf97442c"}.
  [q4](#claim-daceca1796077a9449e7d697) applies {"allowedChanges": [{"expectedNew": {"return": "1|[7, 65, 7]|MalformedInputException|[7, 65, 7]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3b913eb3a50cefc0c09ba9d3943e78a13f638bd049b311697542088f2f91825b"}.
  [q5](#claim-594c8b7c1c7de9b587607a27) applies {"allowedChanges": [{"expectedNew": {"return": "65|MalformedInputException|65"}, "input": 0}]}. Source {"kind": "selected claim", "record": "7a76a526662c3b3dc8d8fe39d36d0281090575b5b0c36667e56bda9c198ec964"}.
- Established [q1](#claim-e2f3d89f1e2cecef593437c3). A then U+D800, single-byte reads
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-e2f3d89f1e2cecef593437c3"></a>
**q1** · supplied deployments · established

The observation is A then U+D800, single-byte reads.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "65|MalformedInputException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d2d457675b680b5e84f4cbb10597368284ca43592300a2c08f9ae93cdf97442c"}.
The domain is [{"args": ["1"], "expected": {"return": "65|-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "A then U+D800, single-byte reads"].

[Original evidence](<receipts/15d2a521757ac56403e447d2d13cf5e83fe92c534f97f2e45a7e9006b3f787bf.json>).

<a id="claim-ef2687378933bffeb188436e"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the two code units.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "7f90911e7d99c74979d1b726e6fbe1cd39e95b7b8cfd14226f1340aa6287f878"}.
The domain is [{"args": ["2"], "expected": {"return": "MalformedInputException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the two code units"].

[Original evidence](<receipts/4e9749ed56ee4f3ae3eaad39a7886ade1f6fc20658235532ac3813a1ae438115.json>).

<a id="claim-b56b9054a2db9a239c8d9589"></a>
**q3** · supplied deployments · established

The observation is Use the valid pair U+D800 U+DC00.
The recorded intent is preserve, supplied by {"kind": "control", "record": "736009876df423a71b04987b8129e10368f837e5c99ce7443cc5c394e78f0ef8"}.
The domain is [{"args": ["3"], "expected": {"return": "240|144|128|128|-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the valid pair U+D800 U+DC00"].

[Original evidence](<receipts/c081b4b358f0ebd38dc20d2e9647108ff5042e56f768672e01309edcf4e950a1.json>).

<a id="claim-daceca1796077a9449e7d697"></a>
**q4** · supplied deployments · established

The observation is Keep the intent input. Use read(byte[],1,1) into a three-byte array initially [7,7,7], twice.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1|[7, 65, 7]|MalformedInputException|[7, 65, 7]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3b913eb3a50cefc0c09ba9d3943e78a13f638bd049b311697542088f2f91825b"}.
The domain is [{"args": ["4"], "expected": {"return": "1|[7, 65, 7]|-1|[7, 65, 7]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the intent input. Use read(byte[],1,1) into a three-byte array initially [7,7,7], twice"].

[Original evidence](<receipts/209fc118f209123f9f2c667f5ea79bace73265820b436b714f360f8f00bd5086.json>).

<a id="claim-594c8b7c1c7de9b587607a27"></a>
**q5** · supplied deployments · established

The observation is After the intent's terminal outcome call read() once more on the same receiver.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "65|MalformedInputException|65"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "7a76a526662c3b3dc8d8fe39d36d0281090575b5b0c36667e56bda9c198ec964"}.
The domain is [{"args": ["5"], "expected": {"return": "65|-1|-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After the intent's terminal outcome call read() once more on the same receiver"].

[Original evidence](<receipts/99dda67262db2a1a7348c66d491fbfbf2de65a080e47ef7dc12a6a19026f45f7.json>).


<a id="entries"></a>
### Public entries

<a id="entry-20ac4e74c50d96045a87cd0f"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

