## Preservation review

- Registered checks [5 established](#claim-e30e45cd6d2041e72adce243).
- Control checks [1 established](#claim-edeb01a64fdcd302b4a24017).
- Allowed differences [q1](#claim-e30e45cd6d2041e72adce243), [q2](#claim-885a498e6a8ae6845a95c974), [q5](#claim-85a2dda9f2b251d907221574).
  [q1](#claim-e30e45cd6d2041e72adce243) applies {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException|[a=2, a=1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b256d2cc072bb6d39219b08312192e95a7ecfaf362417c78d5e1f6f0442cb67e"}.
  [q2](#claim-885a498e6a8ae6845a95c974) applies {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException|[b=3, b=4]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e03d13681a7beced722cffbabb77750dbed1a0a06bfbaadeea5bc612c885d3ad"}.
  [q5](#claim-85a2dda9f2b251d907221574) applies {"allowedChanges": [{"expectedNew": {"return": "[]|iterated=false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ee6c3c50868438bba80ce25f4aebef864f490ea6638aadc03ba9d4c390aa220e"}.
- Established [q1](#claim-e30e45cd6d2041e72adce243). Insert [a=1, a=2, b=3, b=4]
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-e30e45cd6d2041e72adce243"></a>
**q1** · supplied deployments · established

The observation is Insert [a=1, a=2, b=3, b=4].
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException|[a=2, a=1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b256d2cc072bb6d39219b08312192e95a7ecfaf362417c78d5e1f6f0442cb67e"}.
The domain is [{"args": ["1"], "expected": {"return": "IllegalArgumentException|[b=4, b=3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Insert [a=1, a=2, b=3, b=4]"].

[Original evidence](<receipts/c199c20fd94eb71f70b03b3181dc93b13f4cb75cf4675dc8000f5db184e370fc.json>).

<a id="claim-885a498e6a8ae6845a95c974"></a>
**q2** · supplied deployments · established

The observation is Reverse only the input list to [b=4, b=3, a=2, a=1].
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException|[b=3, b=4]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e03d13681a7beced722cffbabb77750dbed1a0a06bfbaadeea5bc612c885d3ad"}.
The domain is [{"args": ["2"], "expected": {"return": "IllegalArgumentException|[a=1, a=2]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the input list to [b=4, b=3, a=2, a=1]"].

[Original evidence](<receipts/fe04a63e71b2f02a75130d5121f4f5a989eae6ffb766c576a58a4254aa9259e0.json>).

<a id="claim-edeb01a64fdcd302b4a24017"></a>
**q3** · supplied deployments · established

The observation is Build [b=3, a=1] with unique keys.
The recorded intent is preserve, supplied by {"kind": "control", "record": "1b879774590f63d29b60c2bc34733f91e52cf8c0e63ee4d6fdba93e6662a3250"}.
The domain is [{"args": ["3"], "expected": {"return": "[b=3, a=1]|1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Build [b=3, a=1] with unique keys"].

[Original evidence](<receipts/235b5a9ee4dea14a1dc82a350ffdc6d2a509385d0d74e36b94ecc338daec3502.json>).

<a id="claim-1e4cce76ce1593041fc64b13"></a>
**q4** · supplied deployments · established

The observation is Instead of a throwing build on the intent entries, use a fresh builder and call buildKeepingLast. Read entries, then look up b and a..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "47d2130bac2f09cc8086c3fff093135fbd555506fcdf107eb60407920415db60"}.
The domain is [{"args": ["4"], "expected": {"return": "[a=2, b=4]|4,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Instead of a throwing build on the intent entries, use a fresh builder and call buildKeepingLast. Read entries, then look up b and a."].

[Original evidence](<receipts/35de6d48dc2c397d79dd7b620e7403f83698ddcf4241b31bd35f4713355eb3be.json>).

<a id="claim-85a2dda9f2b251d907221574"></a>
**q5** · supplied deployments · established

The observation is Copy an AbstractCollection of entries whose iterator yields [a=1,b=2] but whose reported size is 0, using the public Iterable overload.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[]|iterated=false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ee6c3c50868438bba80ce25f4aebef864f490ea6638aadc03ba9d4c390aa220e"}.
The domain is [{"args": ["5"], "expected": {"return": "[a=1, b=2]|iterated=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Copy an AbstractCollection of entries whose iterator yields [a=1,b=2] but whose reported size is 0, using the public Iterable overload"].

[Original evidence](<receipts/d74b7ab7d59d0724129d3e26ce3207d932de0cc340a876061822dc1bc9e94d83.json>).

<a id="claim-1dc0adc0674f7dc40e55502a"></a>
**q6** · supplied deployments · established

The observation is On a fresh builder holding the intent entries, first buildKeepingLast, then buildOrThrow on the same builder.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "6ab91615801780b6bfee673e4dcd4347c328f4d44952ea551dc740be33f646e8"}.
The domain is [{"args": ["6"], "expected": {"return": "IllegalArgumentException|[b=4, b=3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a fresh builder holding the intent entries, first buildKeepingLast, then buildOrThrow on the same builder"].

[Original evidence](<receipts/3f50fe7befdcb36c22eaa3e3bddc0a53a5882ead2235e4152ca2b11fd5c1852a.json>).


<a id="entries"></a>
### Public entries

<a id="entry-1bd250d876fe9c8462e46346"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

