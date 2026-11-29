## Preservation review

- Registered checks [1 established](#claim-afebf713aac95104fefe6444).
- Additional checks [1 refuted](#claim-6f3cbfc5a274f6bf03dd51a0).
- Allowed differences none recorded explicitly.
- Established [clip result](#claim-afebf713aac95104fefe6444). return
- Refuted [bounds match actual output vertices](#claim-6f3cbfc5a274f6bf03dd51a0). Input true gave [false] on the parent and [false] on the landing runtime. Classification: pre-existing issue.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 0 class-level uncertainties, 0 changed resources, 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-afebf713aac95104fefe6444"></a>
**clip result** · supplied deployments · established

Observation: return.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "polygon bounds", "size": 2}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/2c60aed09a1904721f53e0511d169998e054d0dcc249f69a5d646a8d14ebfe65.json>).

<a id="claim-6f3cbfc5a274f6bf03dd51a0"></a>
**bounds match actual output vertices** · supplied deployments · refuted

Observation: bounds agree.
Intent and source: true-on-each, {"kind": "independent invariant", "record": "axis-aligned bounds are the coordinate extrema of a nonempty polygon in the identity transform"}.
Domain: {"shape": "polygon bounds", "size": 2}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": true, "classification": "pre-existing issue", "new": [false], "old": [false], "status": "refuted"}.

[Original evidence](<receipts/2c60aed09a1904721f53e0511d169998e054d0dcc249f69a5d646a8d14ebfe65.json>).


<a id="entries"></a>
### Public entries

<a id="entry-818513b923a5e1ccb8f31e88"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-818513b923a5e1ccb8f31e88"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` (changed). old application `4f6c48bedf36`, new application `b994f697d939`. 2 static links. Body hits on neither side. Checked observations: ["return"] (established), ["bounds agree"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="297e4c0728fb987d196b49c1c4315bf5469d2bec104e14d2a3a8ccc0ddb6fd5c"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="1cd60db74b23fc58d02f28bad3910903320e11a340ddd017e7cb3870fb6811a6"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="d27503b9bd0d949b62a1ec39d80cbd806bae6417199efed158a98e59d6a74f6e"></a>
- `com.badlogic.gdx.math.Intersector#intersectPolygons(Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;Lcom/badlogic/gdx/math/Polygon;)Z` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.

