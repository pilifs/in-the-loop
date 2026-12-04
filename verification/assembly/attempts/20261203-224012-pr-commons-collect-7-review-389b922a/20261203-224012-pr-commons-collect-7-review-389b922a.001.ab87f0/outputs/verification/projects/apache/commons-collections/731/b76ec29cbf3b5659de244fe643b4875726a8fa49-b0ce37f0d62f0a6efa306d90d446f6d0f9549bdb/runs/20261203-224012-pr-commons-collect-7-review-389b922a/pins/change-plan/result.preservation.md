## Preservation review

- Registered checks [4 established](#claim-9030d238d53ef4e8271ab4e4).
- Control checks [1 established](#claim-91ebc01ded608dc97ebff674).
- Allowed differences [q1](#claim-9030d238d53ef4e8271ab4e4), [q2](#claim-033593fadc028ffa84ffc87d), [q4](#claim-298a8706f86b093f4a3b641b), [q5](#claim-c108f7b4d311f283b5413a0d).
  [q1](#claim-9030d238d53ef4e8271ab4e4) applies {"allowedChanges": [{"expectedNew": {"return": "true / [seed,a,a,b] / [seed,a,a,b] / 4"}, "input": 0}]}. Source {"kind": "selected claim", "record": "18fc662cceb48c0297b30c48af700e9ddc9e70c94ab07998803fa8e2e45db8bf"}.
  [q2](#claim-033593fadc028ffa84ffc87d) applies {"allowedChanges": [{"expectedNew": {"return": "true / [seed,b,a,a] / [seed,b,a,a] / 4"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ddf70593782b387536a5a0eaf6656b6f4ff3d3789cc8a61010d89315449c7920"}.
  [q4](#claim-298a8706f86b093f4a3b641b) applies {"allowedChanges": [{"expectedNew": {"return": "true / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || true / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b6099a125001408e9601747f4dce47404bde945f1b8973239a69460367bf7205"}.
  [q5](#claim-c108f7b4d311f283b5413a0d) applies {"allowedChanges": [{"expectedNew": {"return": "true / [seed,a,b] / [seed,a,b] / 3 || [true,true] / [seed,inner/a,inner/b] / [seed,inner/a,inner/b] / 3"}, "input": 0}]}. Source {"kind": "selected claim", "record": "af28d25841218f9408f6fbf0f4ef25155a5957f7a8019dd8b03b7c386a4581b7"}.
- Established [q1](#claim-9030d238d53ef4e8271ab4e4). Bulk insert [a,a,b] with both transformers null.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-9030d238d53ef4e8271ab4e4"></a>
**q1** · supplied deployments · established

The observation is Bulk insert [a,a,b] with both transformers null..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true / [seed,a,a,b] / [seed,a,a,b] / 4"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "18fc662cceb48c0297b30c48af700e9ddc9e70c94ab07998803fa8e2e45db8bf"}.
The domain is [{"args": ["bulk", "a", "a", "b"], "expected": {"return": "java.lang.NullPointerException / [seed] / [seed] / 1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Bulk insert [a,a,b] with both transformers null."].

[Original evidence](<receipts/87e3a371730f6941c3468a080e811ece555b90bd0104a6e60fd24733b9118baf.json>).

<a id="claim-033593fadc028ffa84ffc87d"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the three input values to [b,a,a]. Keep the seed, key, null transformers, list implementation, call and readbacks fixed..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true / [seed,b,a,a] / [seed,b,a,a] / 4"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ddf70593782b387536a5a0eaf6656b6f4ff3d3789cc8a61010d89315449c7920"}.
The domain is [{"args": ["bulk", "b", "a", "a"], "expected": {"return": "java.lang.NullPointerException / [seed] / [seed] / 1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the three input values to [b,a,a]. Keep the seed, key, null transformers, list implementation, call and readbacks fixed."].

[Original evidence](<receipts/0b96f924bfdd94cda12ece95b8994d3bc068283b6362f515bb2f76fa00c8685e.json>).

<a id="claim-91ebc01ded608dc97ebff674"></a>
**q3** · supplied deployments · established

The observation is On the ordinary null-transformer wrapper use the three scalar puts for [a,a,b]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "197337f9f11c886bf951593303e90308b1872dfec865d0ea6bf64ce90cf725f1"}.
The domain is [{"args": ["scalar", "a", "a", "b"], "expected": {"return": "[true,true,true] / [seed,a,a,b] / [seed,a,a,b] / 4"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the ordinary null-transformer wrapper use the three scalar puts for [a,a,b]."].

[Original evidence](<receipts/1c1b7bd344d4f7a0a06f8578fb4868754e4ce50d9bc147ee9a27fc998cfaaab1.json>).

<a id="claim-298a8706f86b093f4a3b641b"></a>
**q4** · supplied deployments · established

The observation is Subclass TransformedMultiValuedMap<String,String> using its protected constructor. Override transformValue(v) to return "hook/"+v. Bulk insert [a,b] on two fresh instances. Keep the key transformer null. First pass a null value transformer to super, then a transformer returning "field/"+v. Run the scalar comparison for each..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || true / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b6099a125001408e9601747f4dce47404bde945f1b8973239a69460367bf7205"}.
The domain is [{"args": ["hook", "a", "b"], "expected": {"return": "java.lang.NullPointerException / [seed] / [seed] / 1 || true / [seed,field/a,field/b] / [seed,field/a,field/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3 || [true,true] / [seed,hook/a,hook/b] / [seed,hook/a,hook/b] / 3"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Subclass TransformedMultiValuedMap<String,String> using its protected constructor. Override transformValue(v) to return \"hook/\"+v. Bulk insert [a,b] on two fresh instances. Keep the key transformer null. First pass a null value transformer to super, then a transformer returning \"field/\"+v. Run the scalar comparison for each."].

[Original evidence](<receipts/7aa0a42da45e9b30d1a05b99ae2cd315438be42b0cfcba9c45604a636da4e572.json>).

<a id="claim-c108f7b4d311f283b5413a0d"></a>
**q5** · supplied deployments · established

The observation is Use transformingMap(base, null, v -> "inner/"+v) for the inner decorator and transformingMap(inner, null, null) for the outer decorator. Insert [a,b] through the outer decorator. Compare bulk and scalar on fresh copies of the same stack..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true / [seed,a,b] / [seed,a,b] / 3 || [true,true] / [seed,inner/a,inner/b] / [seed,inner/a,inner/b] / 3"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "af28d25841218f9408f6fbf0f4ef25155a5957f7a8019dd8b03b7c386a4581b7"}.
The domain is [{"args": ["nested", "a", "b"], "expected": {"return": "java.lang.NullPointerException / [seed] / [seed] / 1 || [true,true] / [seed,inner/a,inner/b] / [seed,inner/a,inner/b] / 3"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use transformingMap(base, null, v -> \"inner/\"+v) for the inner decorator and transformingMap(inner, null, null) for the outer decorator. Insert [a,b] through the outer decorator. Compare bulk and scalar on fresh copies of the same stack."].

[Original evidence](<receipts/d99339757f3eb5eedcf37f015a04f54d74a3ac1febd92508262437f26471c11f.json>).


<a id="entries"></a>
### Public entries

<a id="entry-587d278e7cc8514d5a96e11e"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

