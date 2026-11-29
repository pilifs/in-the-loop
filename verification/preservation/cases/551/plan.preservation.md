## Preservation review

- Registered checks [1 established](#claim-6cfd7a7b04d32e6c759a3720).
- Additional checks [1 refuted](#claim-c5efb1ac41044568a6768efb).
- Allowed differences none recorded explicitly.
- Established [immediate bytes](#claim-6cfd7a7b04d32e6c759a3720). bytes
- Refuted [cursor and next write](#claim-c5efb1ac41044568a6768efb). Input true gave [0, [6, 9, 7, 4, 5]] on the parent and [3, [8, 9, 7, 6, 5]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 2 in scope](#entries), [1 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [1 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 2 ranked entries.
- First missing public check [it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write(\[B)V](#entry-ec6d27400c0b2ec0777451df). choose a public receiver, input and readback.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-6cfd7a7b04d32e6c759a3720"></a>
**immediate bytes** · supplied deployments · established

The observation is bytes.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "seekable output", "size": 2}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/6af664c1edc1ebd5339763b751e229a46d2b01409f598c3eb1963310c3911365.json>).

<a id="claim-c5efb1ac41044568a6768efb"></a>
**cursor and next write** · supplied deployments · refuted

The observation is cursor, bytes after following write.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "seekable output", "size": 2}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": true, "classification": "observed difference pending review", "new": [3, [8, 9, 7, 6, 5]], "old": [0, [6, 9, 7, 4, 5]], "status": "refuted"}.

[Original evidence](<receipts/6af664c1edc1ebd5339763b751e229a46d2b01409f598c3eb1963310c3911365.json>).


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

Instruction counts are unavailable from this inventory.

<a id="method-7ed04dd4b394c1f85bd4a83a"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` (changed). old application in slot 0 `b0ff1b98a957`, new application in slot 0 `ec6e4cf7f6cc`. 2 static links. Body hits on neither side. Checked observations: [\["bytes"\] (established)](#claim-6cfd7a7b04d32e6c759a3720), [\["cursor", "bytes after following write"\] (refuted)](#claim-c5efb1ac41044568a6768efb). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="e04ea9c3e46ef19a7dae3de0d2e3d735e028822f1f4d0d984b98e092ddd71cc6"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="534cb9e07b62cdd4ba29c251c5fe858333c448fde119e448e17a2b32c20d5dc4"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` · reuse after a call. changed operation on a public path. read the same receiver and caller-owned views, then repeat a legal operation.

<a id="e7df8273478acf255fc3488d55f83f9db7a5548c15d5554fafa76b5f15342f76"></a>
- `it.unimi.dsi.fastutil.io.FastByteArrayOutputStream#write([BII)V` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `it/unimi/dsi/fastutil/io/FastByteArrayOutputStream`

<a id="uncertainClasses"></a>
**Class-level uncertainties**

- `it/unimi/dsi/fastutil/io/FastByteArrayOutputStream`

<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
