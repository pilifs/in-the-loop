## Preservation review

- Registered checks [1 established](#claim-61b246eee21ddfabf0fcbeb7).
- Additional checks [1 refuted](#claim-e20a8039b6f462eff30d2f45).
- Allowed differences none recorded explicitly.
- Established [immediate bytes](#claim-61b246eee21ddfabf0fcbeb7). bytes
- Refuted [cursor and next write](#claim-e20a8039b6f462eff30d2f45). Input true gave [0, [6, 9, 7, 4, 5]] on the parent and [3, [8, 9, 7, 6, 5]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 2 in scope](#entries), [1 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- 1 effective changed classes, 1 class-level uncertainties, 0 changed resources, 2 ranked entries.
- First missing public check [it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([B)V](#entry-ec6d27400c0b2ec0777451df). choose a public receiver, input and readback.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-61b246eee21ddfabf0fcbeb7"></a>
**immediate bytes** · supplied deployments · established

Observation: bytes.
Intent and source: equal, {"kind": "selected claim", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "seekable output", "size": 2}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/5bd2845bc8961ce2caaa5d8fe9ee2aef8906083549e86ac5854df7411c7cd319.json>).

<a id="claim-e20a8039b6f462eff30d2f45"></a>
**cursor and next write** · supplied deployments · refuted

Observation: cursor, bytes after following write.
Intent and source: equal, {"kind": "inferred default", "record": "be09454d1669f9c70bff7118672b33c084b7821fa34d532237acab2e5683b73b"}.
Domain: {"shape": "seekable output", "size": 2}. Assumptions: ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": true, "classification": "observed difference pending review", "new": [3, [8, 9, 7, 6, 5]], "old": [0, [6, 9, 7, 4, 5]], "status": "refuted"}.

[Original evidence](<receipts/5bd2845bc8961ce2caaa5d8fe9ee2aef8906083549e86ac5854df7411c7cd319.json>).


<a id="entries"></a>
### Public entries

<a id="entry-7ed04dd4b394c1f85bd4a83a"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` · in scope. public workflow.

<a id="entry-ec6d27400c0b2ec0777451df"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([B)V` · outside scope. choose a public receiver, input and readback.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

<a id="method-7ed04dd4b394c1f85bd4a83a"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` (changed). old application `b0ff1b98a957`, new application `ec6e4cf7f6cc`. 2 static links. Body hits on neither side. Checked observations: ["bytes"] (established), ["cursor", "bytes after following write"] (refuted). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="49c73e2d4f506947b1d4c9b3b856f99be10f805138b50ae7d01b00c517d5ade8"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="fd45d89204aaa0d129428b966fc10712226c19a2707a49c26b89e72d238d84d4"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="26e6950b9ced258817e2ba8ab98bc3700f3020246f689bd9c0209016e4e61bf9"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.

