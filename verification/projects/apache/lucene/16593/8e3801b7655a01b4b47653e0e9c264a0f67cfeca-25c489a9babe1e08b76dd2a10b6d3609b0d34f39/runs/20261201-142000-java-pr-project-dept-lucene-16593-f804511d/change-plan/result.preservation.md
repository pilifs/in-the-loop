## Preservation review

- Registered checks [3 established](#claim-656a30cf17f70c67dc26ac41).
- Control checks [1 established](#claim-ec349bbee0e5173528f4ffc4).
- Allowed differences none recorded explicitly.
- Established [q1](#claim-656a30cf17f70c67dc26ac41). A then B, window based at 64
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-656a30cf17f70c67dc26ac41"></a>
**q1** · supplied deployments · established

The observation is A then B, window based at 64.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "e92b456972238e40331748a3ab32ff20f3974114ae4ed275c2dd900d968d3e73"}.
The domain is [{"args": ["1"], "expected": {"return": "[0, 2, 3]|[0, 3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "A then B, window based at 64"].

[Original evidence](<receipts/833bebdd6d76e042cc5f73007bfead3f81d3d6b371589fa73cfb6eb537960359.json>).

<a id="claim-95a79f90bed9eafe9c2dbd88"></a>
**q2** · supplied deployments · established

The observation is Reverse only the sequence of masks to B then A.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "792bed3a8da8bcf02a946a38c974bb50ad4593ac530716891a7eabebf32cc007"}.
The domain is [{"args": ["2"], "expected": {"return": "[0, 1, 3]|[0, 3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the sequence of masks to B then A"].

[Original evidence](<receipts/9978d00122d4c0e9f310156d5f601766147b1a09b8c5f0bc47888567862c6372.json>).

<a id="claim-ec349bbee0e5173528f4ffc4"></a>
**q3** · supplied deployments · established

The observation is Use a mask with no deletions on the original four candidates.
The recorded intent is preserve, supplied by {"kind": "control", "record": "e208859a437de1a5646a62768e677be17f9e3751b1e3b62ae563433704f28349"}.
The domain is [{"args": ["3"], "expected": {"return": "[0, 1, 2, 3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a mask with no deletions on the original four candidates"].

[Original evidence](<receipts/5dee05e0316f0333abde39aa2060b50db689e838da7ae8f255976b2201f17cf7.json>).

<a id="claim-036e2b3a40e825325474fcd8"></a>
**q4** · supplied deployments · established

The observation is Replace the backing representation for A and B with SparseLiveDocs.builder(deletedBits,68).build(), each with only its respective deleted bit; retain A then B.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "0c2939fcbb07e7a9b310e97860fd037c5676f71fc58eb3d118c4c943866d3760"}.
The domain is [{"args": ["4"], "expected": {"return": "[true, false, true, true]|[true, true, false, true]|[0, 2, 3]|[0, 3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Replace the backing representation for A and B with SparseLiveDocs.builder(deletedBits,68).build(), each with only its respective deleted bit; retain A then B"].

[Original evidence](<receipts/56ab8a26ff2bd4c9c465e1e0395db5614536edce304d34934effff375befdf1d.json>).


<a id="entries"></a>
### Public entries

<a id="entry-e4abb5d678c6cbddb7e35d2b"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

