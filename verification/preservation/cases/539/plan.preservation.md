## Preservation review

- Registered checks [1 established](#claim-9d8c96547c2cf2010eb5d8f6).
- Additional checks [1 refuted](#claim-022a4939d8195b81196b8f57).
- Allowed differences none recorded explicitly.
- Established [rejection and key lookup](#claim-9d8c96547c2cf2010eb5d8f6). rejection, key lookup
- Refuted [underlying view and rebuild](#claim-022a4939d8195b81196b8f57). Input b gave [["a", "b"], "throws java.lang.IllegalArgumentException"] on the parent and [["a"], null] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 2 in scope](#entries), [1 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [1 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 2 ranked entries.
- First missing public check [org.apache.commons.collections4.collection.IndexedCollection#addAll(Ljava/util/Collection;)Z](#entry-8d5cf88b7f7cb89d78236e54). choose a public receiver, input and readback.
- Additional observations [3 selected](#candidates) and 1 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-9d8c96547c2cf2010eb5d8f6"></a>
**rejection and key lookup** · supplied deployments · established

The observation is rejection, key lookup.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "indexed collection", "size": 2}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/29d627bd94bf07692797d258845f687ed31dbc3e5c665e9af70c85687c7ba8c8.json>).

<a id="claim-022a4939d8195b81196b8f57"></a>
**underlying view and rebuild** · supplied deployments · refuted

The observation is caller-owned view, rebuild.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "indexed collection", "size": 2}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": "b", "classification": "observed difference pending review", "new": [["a"], null], "old": [["a", "b"], "throws java.lang.IllegalArgumentException"], "status": "refuted"}.

[Original evidence](<receipts/29d627bd94bf07692797d258845f687ed31dbc3e5c665e9af70c85687c7ba8c8.json>).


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

Instruction counts are unavailable from this inventory.

<a id="method-32400b5fb66c3bb38892e36a"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` (changed). old application in slot 0 `d9db129fdcae`, new application in slot 0 `4bc76711ce28`. 2 static links. Body hits on neither side. Checked observations: [\["rejection", "key lookup"\] (established)](#claim-9d8c96547c2cf2010eb5d8f6), [\["caller-owned view", "rebuild"\] (refuted)](#claim-022a4939d8195b81196b8f57). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="5be4e9796eb4269cab26c4114eb7127dc41303031d0f8902f296a00286f2b9e3"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · callback count and order. changed operation on a public path. record callback invocations on the supplied object, including arguments.

<a id="abc75b837473e0d8bb5b96b1b5bcc6539c6d921bb96859a5b2beca98649a1e1a"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · exceptional post-state. changed operation on a public path. catch the escaping exception and inspect the same destination or receiver.

<a id="bbab228aad85eb682c6515247b87dad21e05325fdc5e0c1267b0923c6f48778b"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="ac4415d8ebaad2a1ebd0de0faa7f97fc3ff2b5303ccccf2f6b5804d3ad336574"></a>
- `org.apache.commons.collections4.collection.IndexedCollection#add(Ljava/lang/Object;)Z` · public linkage. additional-obligation budget exhausted. invoke the original public operation on both provider graphs.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `org/apache/commons/collections4/collection/IndexedCollection`

<a id="uncertainClasses"></a>
**Class-level uncertainties**

- `org/apache/commons/collections4/collection/IndexedCollection`

<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
