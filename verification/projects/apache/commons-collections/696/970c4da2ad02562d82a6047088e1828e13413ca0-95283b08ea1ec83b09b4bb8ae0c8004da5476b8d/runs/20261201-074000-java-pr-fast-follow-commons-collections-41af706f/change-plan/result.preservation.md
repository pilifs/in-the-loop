## Preservation review

- Registered checks [4 established](#claim-f3db1bb626462481438bbe85).
- Control checks [1 established](#claim-548318b283dcbe114dc9c0bc).
- Allowed differences [q1](#claim-f3db1bb626462481438bbe85), [q2](#claim-dead169145853ae5af5a56a3), [q4](#claim-ad336bd4cf5cf45d371f3e61), [q5](#claim-f201b0c2702bdcf2500aa285).
  [q1](#claim-f3db1bb626462481438bbe85) applies {"allowedChanges": [{"expectedNew": {"return": "A,D,ABD,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "0d59ef91691316e11f6c710a3e0487cb4961103ae894c98992c56128e17f3640"}.
  [q2](#claim-dead169145853ae5af5a56a3) applies {"allowedChanges": [{"expectedNew": {"return": "B,D,BAD,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f9df5a8042363c6a8b144b4a998eb3151f2b1d7ccedb6a55db525841fb5d9c09"}.
  [q4](#claim-ad336bd4cf5cf45d371f3e61) applies {"allowedChanges": [{"expectedNew": {"return": "A,D,ABD,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "94230b0dc4d1fea23076d3ac91ef73c4658b77b52e252e94a3fe72798dc8e38b"}.
  [q5](#claim-f201b0c2702bdcf2500aa285) applies {"allowedChanges": [{"expectedNew": {"return": "second"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5d0c9158446c1822dec5ab1896e0b9c64c9ad48c56db110dc00e7e85f1ff7aa4"}.
- Established [q1](#claim-f3db1bb626462481438bbe85). Insert entries in order A, B, null.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-f3db1bb626462481438bbe85"></a>
**q1** · supplied deployments · established

The observation is Insert entries in order A, B, null..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "A,D,ABD,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "0d59ef91691316e11f6c710a3e0487cb4961103ae894c98992c56128e17f3640"}.
The domain is [{"args": ["1"], "expected": {"return": "A,D,AB,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Insert entries in order A, B, null."].

[Original evidence](<receipts/97c5ce8c3d49fea64b424c789197f9498741da5b24f75e31844084445c3d5a5e.json>).

<a id="claim-dead169145853ae5af5a56a3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the two ordinary entries..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "B,D,BAD,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f9df5a8042363c6a8b144b4a998eb3151f2b1d7ccedb6a55db525841fb5d9c09"}.
The domain is [{"args": ["2"], "expected": {"return": "B,D,BA,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the two ordinary entries."].

[Original evidence](<receipts/a20ce939cc53c0eaba71c00149f5732a03137d1c8f08238d6772e3a02b7fe57c.json>).

<a id="claim-548318b283dcbe114dc9c0bc"></a>
**q3** · supplied deployments · established

The observation is Use an empty mutable LinkedHashMap..
The recorded intent is preserve, supplied by {"kind": "control", "record": "ed490140e2a16ff7f2bbf5c03ca415ff2120fcbdaabd3d66758280c14d19850f"}.
The domain is [{"args": ["3"], "expected": {"return": "null,null,,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use an empty mutable LinkedHashMap."].

[Original evidence](<receipts/b4766f7183c60df9669ad4f8188d53f79516b34afe927af565e57751b25a0b37.json>).

<a id="claim-ad336bd4cf5cf45d371f3e61"></a>
**q4** · supplied deployments · established

The observation is Pass Collections.unmodifiableMap over the original ordered map..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "A,D,ABD,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "94230b0dc4d1fea23076d3ac91ef73c4658b77b52e252e94a3fe72798dc8e38b"}.
The domain is [{"args": ["4"], "expected": {"return": "UnsupportedOperationException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass Collections.unmodifiableMap over the original ordered map."].

[Original evidence](<receipts/a3702a2ca4ecf0444c4c6ddccdc2edbacd441fc18acace5b98301157781b485b.json>).

<a id="claim-f201b0c2702bdcf2500aa285"></a>
**q5** · supplied deployments · established

The observation is Use a TreeMap with a null-safe comparator sorting two distinct predicates by ID 1 then 2. Both match "x" and compare equal by Object.equals/hashCode. Entries map to "first" and "second"..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "second"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5d0c9158446c1822dec5ab1896e0b9c64c9ad48c56db110dc00e7e85f1ff7aa4"}.
The domain is [{"args": ["5"], "expected": {"return": "first"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a TreeMap with a null-safe comparator sorting two distinct predicates by ID 1 then 2. Both match \"x\" and compare equal by Object.equals/hashCode. Entries map to \"first\" and \"second\"."].

[Original evidence](<receipts/1eb8a6cb20b79bb4c49263b7fd353d0c69c6ab989f18d85568aa0f0aed6c7c9a.json>).


<a id="entries"></a>
### Public entries

<a id="entry-fce61d77eeec917beea6d813"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

