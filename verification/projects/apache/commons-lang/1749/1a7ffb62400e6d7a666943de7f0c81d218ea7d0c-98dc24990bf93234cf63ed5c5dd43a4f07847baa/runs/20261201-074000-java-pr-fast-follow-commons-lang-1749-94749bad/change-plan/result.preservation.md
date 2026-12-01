## Preservation review

- Registered checks [1 blocked, 2 established](#claim-357bdab71f25ddf8bb089c4a).
- Control checks [1 established](#claim-78418278cc6bf8e52712073a).
- Allowed differences [q1](#claim-357bdab71f25ddf8bb089c4a), [q4](#claim-783eb6d9dc724555ae1f8268).
  [q1](#claim-357bdab71f25ddf8bb089c4a) applies {"allowedChanges": [{"expectedNew": {"return": "255"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4370e70abf35da99b2d1c73099accc1b749eba62d54c7479d5ee92e92dc0a571"}.
  [q4](#claim-783eb6d9dc724555ae1f8268) applies {"allowedChanges": [{"expectedNew": {"return": "f000000000001234,15"}, "input": 0}]}. Source {"kind": "selected claim", "record": "0374a18f710fddbd9e7495342966f9ea3680fa31680f5ee75021e819d41a02c8"}.
- Established [q2](#claim-5449983c11040ac6ccb2d0e8). Change only the holder’s top bit from 1 to 0 (`0x7F123456`).
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-357bdab71f25ddf8bb089c4a"></a>
**q1** · supplied deployments · blocked

The observation is Use holder `0xFF123456`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "255"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4370e70abf35da99b2d1c73099accc1b749eba62d54c7479d5ee92e92dc0a571"}.
The domain is [{"args": ["1"], "expected": {"return": "-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use holder `0xFF123456`."].
First missing evidence: 0.

[Original evidence](<receipts/4f8edbeeb8afd4ab3a53a7ea31e2e92f8515582e17b03c10d884c95fb424dee2.json>).

<a id="claim-5449983c11040ac6ccb2d0e8"></a>
**q2** · supplied deployments · established

The observation is Change only the holder’s top bit from 1 to 0 (`0x7F123456`)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "b3efbabaf4581c01ecc06f170df308e2684d0bc89c60293092195874fdd2b63c"}.
The domain is [{"args": ["2"], "expected": {"return": "127"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the holder’s top bit from 1 to 0 (`0x7F123456`)."].

[Original evidence](<receipts/3d6ae1955371de542f28254927ab2a88b729d4aea80797a06e4ee92cee3551ad.json>).

<a id="claim-78418278cc6bf8e52712073a"></a>
**q3** · supplied deployments · established

The observation is Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver..
The recorded intent is preserve, supplied by {"kind": "control", "record": "c9b8ea561d7b9279f7f1d750e208b667b762f5884475b46b07907ee2c7b9285f"}.
The domain is [{"args": ["3"], "expected": {"return": "255"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver."].

[Original evidence](<receipts/f895dc5356da139ef6120fd5e62a51a694c65e6bba435d25cadbb296bfc561fd.json>).

<a id="claim-783eb6d9dc724555ae1f8268"></a>
**q4** · supplied deployments · established

The observation is With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "f000000000001234,15"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "0374a18f710fddbd9e7495342966f9ea3680fa31680f5ee75021e819d41a02c8"}.
The domain is [{"args": ["4"], "expected": {"return": "f000000000001234,-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`."].

[Original evidence](<receipts/6ae010d966ff91e0bba72ae3e14a6f464d146e40564da6d9be83ace71889c2a5.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c3db4eebb80a6bd4da70ef2f"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

