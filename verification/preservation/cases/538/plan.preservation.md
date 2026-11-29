## Preservation review

- Registered checks [1 established](#claim-148b00c28e123db17467bd85).
- Additional checks [1 established, 1 refuted](#claim-fe0debccfa78ddf8fdf2a6db).
- Allowed differences none recorded explicitly.
- Established [rejection and ordinary map views](#claim-148b00c28e123db17467bd85). failure, size, iteration
- Refuted [independent key and retry](#claim-fe0debccfa78ddf8fdf2a6db). Input reject gave [true, "throws java.lang.NullPointerException"] on the parent and [false, 8] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 2 in scope](#entries), [1 outside](#entries).
- [3 of 4 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 3 have none.
- Localized methods by provider [4 application](#bytecode).
- [1 effective changed classes](#changedClasses), [1 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 2 ranked entries.
- First missing public check [org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;](#entry-8a96a7b83b421e66394acdc1). choose a public receiver, input and readback.
- Additional observations [3 selected](#candidates) and 7 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-148b00c28e123db17467bd85"></a>
**rejection and ordinary map views** · supplied deployments · established

The observation is failure, size, iteration.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "throwing map update", "size": 3}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/4b693f958813175e50bf70a88f63de6cb526c3bca9a33fd6fd66441e65483896.json>).

<a id="claim-fe0debccfa78ddf8fdf2a6db"></a>
**independent key and retry** · supplied deployments · refuted

The observation is contains key, retry.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "throwing map update", "size": 3}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": "reject", "classification": "observed difference pending review", "new": [false, 8], "old": [true, "throws java.lang.NullPointerException"], "status": "refuted"}.

[Original evidence](<receipts/4b693f958813175e50bf70a88f63de6cb526c3bca9a33fd6fd66441e65483896.json>).

<a id="claim-460c67c483a3ac23f3093c90"></a>
**colliding retained key** · supplied deployments · established

The observation is colliding key.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "throwing map update", "size": 3}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/4b693f958813175e50bf70a88f63de6cb526c3bca9a33fd6fd66441e65483896.json>).


<a id="entries"></a>
### Public entries

<a id="entry-331f64202ebba8fdd3db9474"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · in scope. public workflow.

<a id="entry-8a96a7b83b421e66394acdc1"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · outside scope. choose a public receiver, input and readback.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-2de36603f28d3266bfabb5f4"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#chainedUpdateValue(Ljava/lang/Object;ILorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` (changed). old application in slot 0 `be4f544b5fab`, new application in slot 0 `28a5adfd8971`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-09bbdb10ccdec0e1a0770d5f"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#chainedUpdateValueWith(Ljava/lang/Object;ILorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` (changed). old application in slot 0 `be4f544b5fab`, new application in slot 0 `28a5adfd8971`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-331f64202ebba8fdd3db9474"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` (changed). old application in slot 0 `be4f544b5fab`, new application in slot 0 `28a5adfd8971`. 3 static links. Body hits on neither side. Checked observations: [\["failure", "size", "iteration"\] (established)](#claim-148b00c28e123db17467bd85), [\["contains key", "retry"\] (refuted)](#claim-fe0debccfa78ddf8fdf2a6db), [\["colliding key"\] (established)](#claim-460c67c483a3ac23f3093c90). Remaining: other observations, inputs and histories outside these checks.

<a id="method-8a96a7b83b421e66394acdc1"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` (changed). old application in slot 0 `be4f544b5fab`, new application in slot 0 `28a5adfd8971`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="8417d7fe2ad64952bc7e8c646e6b1565a8d94deef7b2402014b83680bb5e36e8"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · callback count and order. changed operation on a public path. record callback invocations on the supplied object, including arguments.

<a id="aecc15d286288338a535cff69a28e846529c23bedf604d6e84572e9112496659"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="190742a2124f6ca7b17b57a9c1129a8cd43d5c8ec6fbccfd8c0881edf6628148"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="6301b3b87c6f81a42fbf9c332caa68605ab789fc1d294a11e5e387d8ea679916"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · boundary invariant. additional-obligation budget exhausted. compare the result with a separately registered bound or reference.

<a id="d766640e54d3e01af42079041c9ef821a73820bc5b46ec44d750d9392d9f38ae"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · public linkage. additional-obligation budget exhausted. invoke the original public operation on both provider graphs.

<a id="95ca6f9a2a4f4d1a03e92abd3d7599c3edad786be072c7524a862452bf58796c"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · callback count and order. additional-obligation budget exhausted. record callback invocations on the supplied object, including arguments.

<a id="51a265a4ae42e6807ca43eeb6621540ffbea245b6b6dc55e1f490ef29a0d1d94"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · argument post-state. additional-obligation budget exhausted. read the original array roots, retaining aliases.

<a id="b77459b4cc8b98eac5e6251904a8c186eb7f7303cc934d0537a6d4f85f535e1e"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · reuse after a call. additional-obligation budget exhausted. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="e7d023f4a7d8d6d988a3db3f2aa173767204dc59235990fdb6ce73c2d397054a"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · boundary invariant. additional-obligation budget exhausted. compare the result with a separately registered bound or reference.

<a id="554779a27ce3577bad1a5ea8f70264d2cff5ec69aebc231d79634e9d631c7db7"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · public linkage. additional-obligation budget exhausted. invoke the original public operation on both provider graphs.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `org/eclipse/collections/impl/map/mutable/UnifiedMap`

<a id="uncertainClasses"></a>
**Class-level uncertainties**

- `org/eclipse/collections/impl/map/mutable/UnifiedMap`

<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
