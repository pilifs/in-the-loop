## Preservation review

- Registered checks [3 established](#claim-b3519ed73055c6deeb254812).
- Control checks [1 established](#claim-1460ad75984b59c037e93b75).
- Allowed differences [q1](#claim-b3519ed73055c6deeb254812), [q2](#claim-e772e59a71aea10a9883bec5).
  [q1](#claim-b3519ed73055c6deeb254812) applies {"allowedChanges": [{"expectedNew": {"return": "[A:true, B:true]|[Leaf, A, B]|[A, B]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ef5309134c4087064cebbf89361c08062ee6610628317bda87051a1fcb4b83ba"}.
  [q2](#claim-e772e59a71aea10a9883bec5) applies {"allowedChanges": [{"expectedNew": {"return": "[B:true, A:true]|[Leaf, B, A]|[B, A]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "acdd0d894ee50aec1b3118547f57b1c45e0c2452082870c4b163edf8021cf334"}.
- Established [q1](#claim-b3519ed73055c6deeb254812). Parameters [A,B] sharing Leaf.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-b3519ed73055c6deeb254812"></a>
**q1** · supplied deployments · established

The observation is Parameters [A,B] sharing Leaf..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[A:true, B:true]|[Leaf, A, B]|[A, B]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ef5309134c4087064cebbf89361c08062ee6610628317bda87051a1fcb4b83ba"}.
The domain is [{"args": ["1"], "expected": {"return": "[A:false, B:false]|[Leaf, A, B]|[A, B]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parameters [A,B] sharing Leaf."].

[Original evidence](<receipts/0046b4e644b28594d11afb4bfc0957eb1a4e886249e8b09f350f2e85566a217e.json>).

<a id="claim-e772e59a71aea10a9883bec5"></a>
**q2** · supplied deployments · established

The observation is Reverse only the parameter order in the same one-method protocol..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[B:true, A:true]|[Leaf, B, A]|[B, A]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "acdd0d894ee50aec1b3118547f57b1c45e0c2452082870c4b163edf8021cf334"}.
The domain is [{"args": ["2"], "expected": {"return": "[B:false, A:false]|[Leaf, B, A]|[B, A]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the parameter order in the same one-method protocol."].

[Original evidence](<receipts/b538ecec0437637a882cc9e9c3aec029c70e11746ef85bff673db404952272e9.json>).

<a id="claim-1460ad75984b59c037e93b75"></a>
**q3** · supplied deployments · established

The observation is Obtain getSchema(int.class) through the same extension instance with an empty recording list..
The recorded intent is preserve, supplied by {"kind": "control", "record": "6a3f110e06d2d1a8179ff8a8a4223002fff62198ca8543bc110ceb1083302747"}.
The domain is [{"args": ["3"], "expected": {"return": "INT|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Obtain getSchema(int.class) through the same extension instance with an empty recording list."].

[Original evidence](<receipts/d3355218bfd67ea3cac3154ad6f9a1157b26572810005461420655e78d541ace.json>).

<a id="claim-88923770a511a83d164e82b8"></a>
**q4** · supplied deployments · established

The observation is Through the ordinary uninstrumented ReflectData read the original protocol. Fetch the field schema for each containing type by public field lookup and inspect both child types..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4b6e23ff8ff1b9cf0ae0b4f815157864aa6af649d60d0fc34190386adc58e821"}.
The domain is [{"args": ["4"], "expected": {"return": "[Leaf, A, B]|[Leaf:INT, Leaf:INT]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Through the ordinary uninstrumented ReflectData read the original protocol. Fetch the field schema for each containing type by public field lookup and inspect both child types."].

[Original evidence](<receipts/7fe7c73110d397125e7e586448843a2a7723dd38345bad58a53909c9f9775f4a.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b0e1883112314291492cf7e3"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

