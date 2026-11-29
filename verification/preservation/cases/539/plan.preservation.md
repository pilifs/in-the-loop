## Preservation review

- Registered checks [1 established](#claim-f039b8247addb70ea0c6c934).
- Additional checks [1 refuted](#claim-e65f2f20c7785976a749f849).
- Allowed differences none recorded explicitly.
- Established [rejection and key lookup](#claim-f039b8247addb70ea0c6c934). rejection, key lookup
- Refuted [underlying view and rebuild](#claim-e65f2f20c7785976a749f849). Input b gave [["a", "b"], "throws java.lang.IllegalArgumentException"] on the parent and [["a"], null] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 2 in scope](#entries), [1 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 1 class-level uncertainties, 0 changed resources, 2 ranked entries.
- First missing public check [org.apache.commons.collections4.collection.IndexedCollection#addAll(Ljava/util/Collection;)Z](#entry-8d5cf88b7f7cb89d78236e54). choose a public receiver, input and readback.
- Additional observations [3 selected](#candidates) and 1 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-f039b8247addb70ea0c6c934"></a>
**rejection and key lookup** · supplied deployments · established

Observation: rejection, key lookup.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "indexed collection", "size": 2}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/26c45a91cc75b99174ab42077aa9d7f4d3cf1e8cf7051630f57b8af76a60923c.json>).

<a id="claim-e65f2f20c7785976a749f849"></a>
**underlying view and rebuild** · supplied deployments · refuted

Observation: caller-owned view, rebuild.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "indexed collection", "size": 2}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": "b", "classification": "observed difference pending review", "new": [["a"], null], "old": [["a", "b"], "throws java.lang.IllegalArgumentException"], "status": "refuted"}.

[Original evidence](<receipts/26c45a91cc75b99174ab42077aa9d7f4d3cf1e8cf7051630f57b8af76a60923c.json>).


<a id="entries"></a>
### Public entries

<a id="entry-32400b5fb66c3bb38892e36a"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · in scope. public workflow.

<a id="entry-8d5cf88b7f7cb89d78236e54"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#addAll(Ljava/util/Collection;)Z` · outside scope. choose a public receiver, input and readback.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-32400b5fb66c3bb38892e36a"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` (changed). old application `d9db129fdcae`, new application `4bc76711ce28`. 2 static links. Body hits on neither side. Checked observations: ["rejection", "key lookup"] (established), ["caller-owned view", "rebuild"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="e22367c7768b4546874ded15111485a0e6d8e8a0bbdf99d6a144b0bfa02bf919"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · callback count and order. changed operation on a public path. record callback invocations on the supplied object, including arguments.

<a id="ce26a0b3c2f58275bd5a756c6ae3aad7774874273cf5c1839bb5ea5e855f681a"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · exceptional post-state. changed operation on a public path. catch the escaping exception and inspect the same destination or receiver.

<a id="a9728ab4960f52093cec280188b8df84e803b047df469f42c5758af9bc61e671"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="4df045e1a93b0fc30ba505ed08bf1849f50b717642ad44e88655b7036df00883"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · public linkage. additional-obligation budget exhausted. invoke the original public operation on both provider graphs.

