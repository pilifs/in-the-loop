## Preservation review

- Registered checks [3 established](#claim-71ca4e947f5d2a2184b6942a).
- Control checks [1 established](#claim-97550c396fa1f37001a455aa).
- Allowed differences [q1](#claim-71ca4e947f5d2a2184b6942a), [q2](#claim-ef5f63fa37c6ad8dcc83c2f3), [q4](#claim-beab50e749c5cab6c2943bcd).
  [q1](#claim-71ca4e947f5d2a2184b6942a) applies {"allowedChanges": [{"expectedNew": {"return": "2,String=a,Integer=1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "31d5f08e28d0f5c047e29cf6e58a400e019cbc4298654dd7a5aacd825bac687e"}.
  [q2](#claim-ef5f63fa37c6ad8dcc83c2f3) applies {"allowedChanges": [{"expectedNew": {"return": "2,Integer=1,String=a"}, "input": 0}]}. Source {"kind": "selected claim", "record": "666008883bf4cf378b1d25bccd38ba4e273fbc335616575fbc8745b799a48514"}.
  [q4](#claim-beab50e749c5cab6c2943bcd) applies {"allowedChanges": [{"expectedNew": {"return": "length=0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5703dbe882b0ce5d9e21575be9d4c1f395c0886c87fa261c1381780ae69f09a1"}.
- Established [q1](#claim-71ca4e947f5d2a2184b6942a). Read `["a",1]` as the class above.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-71ca4e947f5d2a2184b6942a"></a>
**q1** · supplied deployments · established

The observation is Read `["a",1]` as the class above..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2,String=a,Integer=1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "31d5f08e28d0f5c047e29cf6e58a400e019cbc4298654dd7a5aacd825bac687e"}.
The domain is [{"args": ["1"], "expected": {"return": "1,String=a,Integer=1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Read `[\"a\",1]` as the class above."].

[Original evidence](<receipts/7dc9d043caaa5f350e388e82a74f2ba8a37dc14bb20d703fd27a958c2c34ed64.json>).

<a id="claim-ef5f63fa37c6ad8dcc83c2f3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the JSON element order to `[1,"a"]`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2,Integer=1,String=a"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "666008883bf4cf378b1d25bccd38ba4e273fbc335616575fbc8745b799a48514"}.
The domain is [{"args": ["2"], "expected": {"return": "1,Integer=1,String=a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the JSON element order to `[1,\"a\"]`."].

[Original evidence](<receipts/f3cd6d85cf0bf1311b07d9891ce963ef346ff2a925c7f93f9c26e5d408310a0f.json>).

<a id="claim-97550c396fa1f37001a455aa"></a>
**q3** · supplied deployments · established

The observation is Use a properties-based creator with two named parameters, integer id and trailing string varargs; read `{"id":7,"args":["a","b"]}`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "02338fe31425f4782cb129cf2c5772ffaebd6ce3da479f4deb0d8fdc54b39e1d"}.
The domain is [{"args": ["3"], "expected": {"return": "7,[a, b]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a properties-based creator with two named parameters, integer id and trailing string varargs; read `{\"id\":7,\"args\":[\"a\",\"b\"]}`."].

[Original evidence](<receipts/a273ca48ee0d167b509a833d613dadf4d3aef363686ad509c2612b8ff2cb702a.json>).

<a id="claim-beab50e749c5cab6c2943bcd"></a>
**q4** · supplied deployments · established

The observation is Keep the delegating mode, use an annotated public static factory accepting `String...`, and read `[]`. Inspect the array supplied to the factory..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "length=0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5703dbe882b0ce5d9e21575be9d4c1f395c0886c87fa261c1381780ae69f09a1"}.
The domain is [{"args": ["4"], "expected": {"return": "mapping failure"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the delegating mode, use an annotated public static factory accepting `String...`, and read `[]`. Inspect the array supplied to the factory."].

[Original evidence](<receipts/3d3b85fb6870f834fc653d8249b93ad4bf3a967a7112b548b186f81f4d27919a.json>).


<a id="entries"></a>
### Public entries

<a id="entry-d81a0df128a007c59a0a1a3a"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

