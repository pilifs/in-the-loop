## Preservation review

- Registered checks [1 established](#claim-c72e72b6558113bdbe9baa7a).
- Additional checks [1 refuted](#claim-74b1f1fbd9bbce9c8b5b3e8a).
- Allowed differences none recorded explicitly.
- Established [clip result](#claim-c72e72b6558113bdbe9baa7a). return
- Refuted [bounds match actual output vertices](#claim-74b1f1fbd9bbce9c8b5b3e8a). Input true gave [false] on the parent and [false] on the landing runtime. Classification: pre-existing issue.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [0 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-c72e72b6558113bdbe9baa7a"></a>
**clip result** · supplied deployments · established

The observation is return.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "polygon bounds", "size": 2}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/ccccece14cb255e7725b7aacc67a9934e19eee5b126eada27a5a29c840a82c2c.json>).

<a id="claim-74b1f1fbd9bbce9c8b5b3e8a"></a>
**bounds match actual output vertices** · supplied deployments · refuted

The observation is bounds agree.
The recorded intent is true-on-each, supplied by {"kind": "independent invariant", "record": "axis-aligned bounds are the coordinate extrema of a nonempty polygon in the identity transform"}.
The domain is {"shape": "polygon bounds", "size": 2}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": true, "classification": "pre-existing issue", "new": [false], "old": [false], "status": "refuted"}.

[Original evidence](<receipts/ccccece14cb255e7725b7aacc67a9934e19eee5b126eada27a5a29c840a82c2c.json>).


<a id="entries"></a>
### Public entries

<a id="entry-818513b923a5e1ccb8f31e88"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-818513b923a5e1ccb8f31e88"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` (changed). old application in slot 0 `4f6c48bedf36`, new application in slot 0 `b994f697d939`. 2 static links. Body hits on neither side. Checked observations: [\["return"\] (established)](#claim-c72e72b6558113bdbe9baa7a), [\["bounds agree"\] (refuted)](#claim-74b1f1fbd9bbce9c8b5b3e8a). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="55b401d5872c5541bc28651900dc7b0b766168b4245353ecdc5ac0cf73f6d1d2"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="4fddda112679190a928407325c4230ca6d0edfbb1115afbbc1b44c34d317aab7"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="1707be84fcf77ae4dbbeb519794e755f645a5bbd080f0484b6edc20ec4ccc3e8"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `com/badlogic/gdx/math/Intersector`

<a id="uncertainClasses"></a>
<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero class-level uncertainties, changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
