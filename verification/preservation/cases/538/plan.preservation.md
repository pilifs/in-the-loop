## Preservation review

- Registered checks [1 established](#claim-9150e09b1dc26c3ee75be30a).
- Additional checks [1 established, 1 refuted](#claim-7bdb1e754217e17eb2a2d2ac).
- Allowed differences none recorded explicitly.
- Established [rejection and ordinary map views](#claim-9150e09b1dc26c3ee75be30a). failure, size, iteration
- Refuted [independent key and retry](#claim-7bdb1e754217e17eb2a2d2ac). Input reject gave [true, "throws java.lang.NullPointerException"] on the parent and [false, 8] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 2 in scope](#entries), [1 outside](#entries).
- [3 of 4 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 3 have none.
- 1 effective changed classes, 1 class-level uncertainties, 0 changed resources, 2 ranked entries.
- First missing public check [org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;](#entry-8a96a7b83b421e66394acdc1). choose a public receiver, input and readback.
- Additional observations [3 selected](#candidates) and 5 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-9150e09b1dc26c3ee75be30a"></a>
**rejection and ordinary map views** · supplied deployments · established

Observation: failure, size, iteration.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "throwing map update", "size": 3}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/5de0f72a7f9950b4ca5e3095ab7d2d2d3c7a7b23aada39b8db8a0875bc9857c4.json>).

<a id="claim-7bdb1e754217e17eb2a2d2ac"></a>
**independent key and retry** · supplied deployments · refuted

Observation: contains key, retry.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "throwing map update", "size": 3}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": "reject", "classification": "observed difference pending review", "new": [false, 8], "old": [true, "throws java.lang.NullPointerException"], "status": "refuted"}.

[Original evidence](<receipts/5de0f72a7f9950b4ca5e3095ab7d2d2d3c7a7b23aada39b8db8a0875bc9857c4.json>).

<a id="claim-20dd6c2b126ea54723a6873e"></a>
**colliding retained key** · supplied deployments · established

Observation: colliding key.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "throwing map update", "size": 3}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/5de0f72a7f9950b4ca5e3095ab7d2d2d3c7a7b23aada39b8db8a0875bc9857c4.json>).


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

<a id="method-2de36603f28d3266bfabb5f4"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#chainedUpdateValue(Ljava/lang/Object;ILorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` (changed). old application `be4f544b5fab`, new application `28a5adfd8971`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-09bbdb10ccdec0e1a0770d5f"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#chainedUpdateValueWith(Ljava/lang/Object;ILorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` (changed). old application `be4f544b5fab`, new application `28a5adfd8971`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.

<a id="method-331f64202ebba8fdd3db9474"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` (changed). old application `be4f544b5fab`, new application `28a5adfd8971`. 3 static links. Body hits on neither side. Checked observations: ["failure", "size", "iteration"] (established), ["contains key", "retry"] (refuted), ["colliding key"] (established). Remaining: other observations, inputs and histories outside these checks.

<a id="method-8a96a7b83b421e66394acdc1"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` (changed). old application `be4f544b5fab`, new application `28a5adfd8971`. 0 static links. Body hits on neither side. Checked observations: none. Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="54ff304df8689c22952e6c25b5065f41ac3509950ace433ba3330462b2625736"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="516b9e9c090e78899284f5e9dc9763070d8651e2594633f4d5f0295dab25d651"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="ec4d336d90d31d9c61f301fab2204f8061c9cba39fbd8bb105912201879c94c3"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.

<a id="29f337f5f933ee5b9139b529c388cd1cca376389d1a053ab1adb859273ac50c4"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValue(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function;)Ljava/lang/Object;` · public linkage. additional-obligation budget exhausted. invoke the original public operation on both provider graphs.

<a id="8aa51254c606bc3f7f8de5dac5dd84f0dec2f7dac1e9bdd462eb3cd355dcee26"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · argument post-state. additional-obligation budget exhausted. read the original array roots, retaining aliases.

<a id="e6f7997c5ac2af58e67446ebf1ee96cc0b301c5f5e7839032e4dfbddecb94ebd"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · reuse after a call. additional-obligation budget exhausted. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="6b67aeb6f2bb974655d6050eb99e8a8692865302d8bddcc9c179d182376ddba6"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · boundary invariant. additional-obligation budget exhausted. compare the result with a separately registered bound or reference.

<a id="7950674367218069a29b20ee9e88adf28de70d9f8e1530896dc4461b0f518078"></a>
- `org.eclipse.collections.impl.map.mutable.UnifiedMap#updateValueWith(Ljava/lang/Object;Lorg/eclipse/collections/api/block/function/Function0;Lorg/eclipse/collections/api/block/function/Function2;Ljava/lang/Object;)Ljava/lang/Object;` · public linkage. additional-obligation budget exhausted. invoke the original public operation on both provider graphs.

