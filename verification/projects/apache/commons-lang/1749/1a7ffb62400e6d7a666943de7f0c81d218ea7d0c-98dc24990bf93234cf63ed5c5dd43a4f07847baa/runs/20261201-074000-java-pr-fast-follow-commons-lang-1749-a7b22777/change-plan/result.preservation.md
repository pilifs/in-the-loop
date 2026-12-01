## Preservation review

- Registered checks [3 established](#claim-181d2c70ea8bd890e87ccaf0).
- Control checks [1 established](#claim-5b80b50e70f2bab51f50daf3).
- Allowed differences [q1](#claim-181d2c70ea8bd890e87ccaf0), [q4](#claim-642675fb69bfbb9716f76aab).
  [q1](#claim-181d2c70ea8bd890e87ccaf0) applies {"allowedChanges": [{"expectedNew": {"return": "255"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4370e70abf35da99b2d1c73099accc1b749eba62d54c7479d5ee92e92dc0a571"}.
  [q4](#claim-642675fb69bfbb9716f76aab) applies {"allowedChanges": [{"expectedNew": {"return": "f000000000001234,15"}, "input": 0}]}. Source {"kind": "selected claim", "record": "0374a18f710fddbd9e7495342966f9ea3680fa31680f5ee75021e819d41a02c8"}.
- Established [q1](#claim-181d2c70ea8bd890e87ccaf0). Use holder `0xFF123456`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-181d2c70ea8bd890e87ccaf0"></a>
**q1** · supplied deployments · established

The observation is Use holder `0xFF123456`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "255"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4370e70abf35da99b2d1c73099accc1b749eba62d54c7479d5ee92e92dc0a571"}.
The domain is [{"args": ["1"], "expected": {"return": "-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use holder `0xFF123456`."].

[Original evidence](<receipts/22e6ed68dd6cc857ff9eb78837f6788f063c3d9a7e852c3a17ff31d8ecfc3048.json>).

<a id="claim-5d841676898c1b6702f9d2d9"></a>
**q2** · supplied deployments · established

The observation is Change only the holder’s top bit from 1 to 0 (`0x7F123456`)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "b3efbabaf4581c01ecc06f170df308e2684d0bc89c60293092195874fdd2b63c"}.
The domain is [{"args": ["2"], "expected": {"return": "127"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the holder’s top bit from 1 to 0 (`0x7F123456`)."].

[Original evidence](<receipts/75dbc2392d2a9c1ba22208710ec94637f477a8c867a198ac85bb844c55a99cf0.json>).

<a id="claim-5b80b50e70f2bab51f50daf3"></a>
**q3** · supplied deployments · established

The observation is Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver..
The recorded intent is preserve, supplied by {"kind": "control", "record": "c9b8ea561d7b9279f7f1d750e208b667b762f5884475b46b07907ee2c7b9285f"}.
The domain is [{"args": ["3"], "expected": {"return": "255"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver."].

[Original evidence](<receipts/f57516059efd13903d38e688fde10e5088d8da3b1882735b790ad74e3d9c9435.json>).

<a id="claim-642675fb69bfbb9716f76aab"></a>
**q4** · supplied deployments · established

The observation is With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "f000000000001234,15"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "0374a18f710fddbd9e7495342966f9ea3680fa31680f5ee75021e819d41a02c8"}.
The domain is [{"args": ["4"], "expected": {"return": "f000000000001234,-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`."].

[Original evidence](<receipts/c0f26e3c975268380fe4ed63d72b18a8ea03585dffb878d9e284d16a3c7a6aba.json>).


<a id="entries"></a>
### Public entries

<a id="entry-47bf234128849df1d8a779f0"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

