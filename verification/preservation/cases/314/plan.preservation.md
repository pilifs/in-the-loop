## Preservation review

- Registered checks [1 established](#claim-125e1ec872701e7638f00b18).
- Additional checks [1 refuted](#claim-0b398f37408d8c9ba6579316).
- Allowed differences none recorded explicitly.
- Established [exit class](#claim-125e1ec872701e7638f00b18). exit
- Refuted [original destination after either exit](#claim-0b398f37408d8c9ba6579316). Input [null, 1] gave [[null, "x"]] on the parent and [["x", "x"]] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [0 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 1 ranked entries.
- Additional observations [3 selected](#candidates) and 1 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-125e1ec872701e7638f00b18"></a>
**exit class** · supplied deployments · established

The observation is exit.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"cells": [null, "A", 1], "maxLength": 3, "shape": "reference array copy", "size": 40}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[Original evidence](<receipts/fb24ddc352a481060f2f5ec193b6414ae8fbabc2876f60ee2db67154d5b5ac64.json>).

<a id="claim-0b398f37408d8c9ba6579316"></a>
**original destination after either exit** · supplied deployments · refuted

The observation is destination.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"cells": [null, "A", 1], "maxLength": 3, "shape": "reference array copy", "size": 40}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": [null, 1], "classification": "observed difference pending review", "new": [["x", "x"]], "old": [[null, "x"]], "status": "refuted"}.

[Original evidence](<receipts/fb24ddc352a481060f2f5ec193b6414ae8fbabc2876f60ee2db67154d5b5ac64.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8096a80286a35f271a48299b"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-8096a80286a35f271a48299b"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` (changed). old application in slot 0 `64e90efeef7e`, new application in slot 0 `07697af7d959`. 2 static links. Body hits on neither side. Checked observations: [\["exit"\] (established)](#claim-125e1ec872701e7638f00b18), [\["destination"\] (refuted)](#claim-0b398f37408d8c9ba6579316). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="3228c478bd80cd74297dee0691a38b6b2e59b9d083ef5b1041224647c5b63573"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · callback count and order. changed operation on a public path. record callback invocations on the supplied object, including arguments.

<a id="66b0e23baac4f168a9279efe358fd2d914261f318777201bbfebb41948e5f436"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · exceptional post-state. changed operation on a public path. catch the escaping exception and inspect the same destination or receiver.

<a id="655d5c5d8c1e37e51acc0ea68435997fe25ba6566e3f6f225407d32aad6b1f31"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · argument post-state. changed operation on a public path. read the original array roots, retaining aliases.

<a id="80fc82b3f5ab2e1f0a350fa6eea5d3df67bd983451264a23ed32ceb99b261ad3"></a>
- `copy.Copy#transfer([Ljava/lang/Object;[Ljava/lang/String;)V` · public linkage. additional-obligation budget exhausted. invoke the original public operation on both provider graphs.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `copy/Copy`

<a id="uncertainClasses"></a>
<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero class-level uncertainties, changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
