## Preservation review

- Registered checks [3 established](#claim-19db5576456f44fa8d5f25e4).
- Control checks [1 established](#claim-0ed6c3352b9caf18d43db044).
- Allowed differences [q1](#claim-19db5576456f44fa8d5f25e4), [q4](#claim-17af4574cdf9d7d6abef435c).
  [q1](#claim-19db5576456f44fa8d5f25e4) applies {"allowedChanges": [{"expectedNew": {"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|true|[6, 10, 11, 20, 23, 28, 31, 42, 56]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ca338862a7c11072f55583aa2507ba598c0e3ec51e1990378dd8a8dc231acbe9"}.
  [q4](#claim-17af4574cdf9d7d6abef435c) applies {"allowedChanges": [{"expectedNew": {"return": "[0, 6, 10, 11, 20, 23, 28, 31, 42, 56]|[6, 10, 11, 20, 23, 28, 31, 42, 56]|[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ad4bb786c223ee826e705e3dc7eb1aff7a5ecc7d02528440f31b05e332523de3"}.
- Established [q1](#claim-19db5576456f44fa8d5f25e4). Take A minus B, then remove each value encountered in the difference.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-19db5576456f44fa8d5f25e4"></a>
**q1** · supplied deployments · established

The observation is Take A minus B, then remove each value encountered in the difference..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|true|[6, 10, 11, 20, 23, 28, 31, 42, 56]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ca338862a7c11072f55583aa2507ba598c0e3ec51e1990378dd8a8dc231acbe9"}.
The domain is [{"args": ["1"], "expected": {"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|IllegalStateException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Take A minus B, then remove each value encountered in the difference."].

[Original evidence](<receipts/1eec9148c3af9ea89992fd002e4e6a111f5c95f017c1336f91b646b3fd23eb4b.json>).

<a id="claim-71a0f0835899e2e39dd2d14d"></a>
**q2** · supplied deployments · established

The observation is Reverse only the difference operands to B minus A, preserving insertion histories, comparator and removal procedure..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "ca0aebd9212b3ad0a110d70556e98534b4206c1452ac752bd86f015cb1aa5f31"}.
The domain is [{"args": ["2"], "expected": {"return": "[19, 32]|true|[19, 32]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the difference operands to B minus A, preserving insertion histories, comparator and removal procedure."].

[Original evidence](<receipts/7df2f609c9a77bf67adcf1d04559dd8a0101fe4860b947862213a8e1a45948c9.json>).

<a id="claim-0ed6c3352b9caf18d43db044"></a>
**q3** · supplied deployments · established

The observation is Run the same removal history on A directly..
The recorded intent is preserve, supplied by {"kind": "control", "record": "0cc65c57758a0e23460b38d2798132077bf6852ae858998d124e7ad6eb8e235f"}.
The domain is [{"args": ["3"], "expected": {"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|true|[6, 10, 11, 20, 23, 28, 31, 42, 56]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Run the same removal history on A directly."].

[Original evidence](<receipts/615d5ac2f273b38d1bad9828165465e0538f0aed8a637584733f0c97a312f3a0.json>).

<a id="claim-17af4574cdf9d7d6abef435c"></a>
**q4** · supplied deployments · established

The observation is From a fresh A.diff(B) call `union(TreeSet.of(c,0))`, then enumerate both the union and its receiver. Independently call intersect(TreeSet.of(c,0)) on another freshly constructed difference..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[0, 6, 10, 11, 20, 23, 28, 31, 42, 56]|[6, 10, 11, 20, 23, 28, 31, 42, 56]|[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ad4bb786c223ee826e705e3dc7eb1aff7a5ecc7d02528440f31b05e332523de3"}.
The domain is [{"args": ["4"], "expected": {"return": "ClassCastException|[6, 10, 11, 20, 23, 28, 31, 42, 56]|ClassCastException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "From a fresh A.diff(B) call `union(TreeSet.of(c,0))`, then enumerate both the union and its receiver. Independently call intersect(TreeSet.of(c,0)) on another freshly constructed difference."].

[Original evidence](<receipts/6a09aced9139527f0999691826eafbf9e77fd375358b802425b091ef26f8eaa1.json>).


<a id="entries"></a>
### Public entries

<a id="entry-ac9df5840ea4e52a63e3f966"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

