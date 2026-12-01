## Preservation review

- Registered checks [3 blocked](#claim-9601435cbb06d4416c0d8abe).
- Control checks [1 blocked](#claim-ca9aa6250fab1079614313a3).
- Allowed differences [q1](#claim-9601435cbb06d4416c0d8abe), [q4](#claim-6ddfc8e7b775126445a941be).
  [q1](#claim-9601435cbb06d4416c0d8abe) applies {"allowedChanges": [{"expectedNew": {"return": "255"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4370e70abf35da99b2d1c73099accc1b749eba62d54c7479d5ee92e92dc0a571"}.
  [q4](#claim-6ddfc8e7b775126445a941be) applies {"allowedChanges": [{"expectedNew": {"return": "f000000000001234,15"}, "input": 0}]}. Source {"kind": "selected claim", "record": "0374a18f710fddbd9e7495342966f9ea3680fa31680f5ee75021e819d41a02c8"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-9601435cbb06d4416c0d8abe"></a>
**q1** · supplied deployments · blocked

The observation is Use holder `0xFF123456`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "255"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4370e70abf35da99b2d1c73099accc1b749eba62d54c7479d5ee92e92dc0a571"}.
The domain is [{"args": ["1"], "expected": {"return": "-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use holder `0xFF123456`."].
First missing evidence: 0.

[Original evidence](<receipts/47fb928e7197aac8adf5fa41b6db5231f0f17fb6eebb3298d1c78d7465c35bd5.json>).

<a id="claim-de505ff139d8432f40b2d34c"></a>
**q2** · supplied deployments · blocked

The observation is Change only the holder’s top bit from 1 to 0 (`0x7F123456`)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "b3efbabaf4581c01ecc06f170df308e2684d0bc89c60293092195874fdd2b63c"}.
The domain is [{"args": ["2"], "expected": {"return": "127"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the holder’s top bit from 1 to 0 (`0x7F123456`)."].
First missing evidence: 0.

[Original evidence](<receipts/1c666327d57de11fd7acb266328201e75f4d2ee2b6bc366cb3a76e7958420826.json>).

<a id="claim-ca9aa6250fab1079614313a3"></a>
**q3** · supplied deployments · blocked

The observation is Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver..
The recorded intent is preserve, supplied by {"kind": "control", "record": "c9b8ea561d7b9279f7f1d750e208b667b762f5884475b46b07907ee2c7b9285f"}.
The domain is [{"args": ["3"], "expected": {"return": "255"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver."].
First missing evidence: 0.

[Original evidence](<receipts/1e0a4e19d1a2024507099441b3d85f3a729d7ba96d670153af74a3e728026aa0.json>).

<a id="claim-6ddfc8e7b775126445a941be"></a>
**q4** · supplied deployments · blocked

The observation is With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "f000000000001234,15"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "0374a18f710fddbd9e7495342966f9ea3680fa31680f5ee75021e819d41a02c8"}.
The domain is [{"args": ["4"], "expected": {"return": "f000000000001234,-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`."].
First missing evidence: 0.

[Original evidence](<receipts/bb8a25d1ea19fd7da566f7b84adbd1d3d6789726b6e61ac00787c6d3d4904d71.json>).


<a id="entries"></a>
### Public entries

<a id="entry-2b52d66e871769e2a69d66a1"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

