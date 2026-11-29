## Preservation review

- Registered checks [1 established](#claim-8d9f65c2f59c2c67d79f28a0).
- Additional checks [1 refuted](#claim-069af81689fa050090be96c4).
- Allowed differences none recorded explicitly.
- Established [returned value](#claim-8d9f65c2f59c2c67d79f28a0). return
- Strict bounded proofs [3 established](#claim-8d9f65c2f59c2c67d79f28a0) on their recorded deployments.
- Refuted [supplier invocations](#claim-069af81689fa050090be96c4). Input 0 gave [0] on the parent and [1] on the landing runtime. Classification: observed difference pending review.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [0 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 1 ranked entries.
- The first missing observation for [`optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I`](#method-bf11b7b746d544ee314a15ec) is callback order. Record that field on the original receiver or arguments on both deployments.
- Additional observations [2 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-8d9f65c2f59c2c67d79f28a0"></a>
**returned value** · supplied deployments · established

The observation is return.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "optional supplier", "size": 4, "values": [null, 0, 1, 2]}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].

[value-lazy](<receipts/d2236cb50ff68fe3e95ccd41c3361992429001efa47264d6e35f8e546a9bc461.json>), bounded proof on its recorded original deployment.
[value-eager](<receipts/54d4a064a58ea91f54ec58489536e185f671208db144f3634303e8425785985e.json>), bounded proof on its recorded original deployment.
[value-branch](<receipts/22fdb00da29a3a2a248696d107be75a9a26f9ea8300b28ff025339e9203325b4.json>), bounded proof on its recorded original deployment.
[Original evidence](<receipts/0c612714cfcb59180d04cf3398f882bafed21349b0e5b574468804d917b59a19.json>).

<a id="claim-069af81689fa050090be96c4"></a>
**supplier invocations** · supplied deployments · refuted

The observation is callback count.
The recorded intent is equal, supplied by {"kind": "inferred default", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "optional supplier", "size": 4, "values": [null, 0, 1, 2]}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 0, "classification": "observed difference pending review", "new": [1], "old": [0], "status": "refuted"}.

[Original evidence](<receipts/0c612714cfcb59180d04cf3398f882bafed21349b0e5b574468804d917b59a19.json>).


<a id="entries"></a>
### Public entries

<a id="entry-bf11b7b746d544ee314a15ec"></a>
- `optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-bf11b7b746d544ee314a15ec"></a>
- `optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I` (changed). old application in slot 0 `fcb5da6392f3`, new application in slot 0 `6a9945a9841b`. 2 static links. Body hits on neither side. Checked observations: [\["return"\] (established)](#claim-8d9f65c2f59c2c67d79f28a0), [\["callback count"\] (refuted)](#claim-069af81689fa050090be96c4). Remaining: callback order, callback arguments, plus inputs and histories outside the recorded scopes.


<a id="candidates"></a>
### Additional candidates

<a id="16577ac632a0b18096e405fa26f5060df649a8d2787abe7fe928a1622a9003f4"></a>
- `optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I` · callback count and order. changed operation on a public path. record callback invocations on the supplied object, including arguments.

<a id="0364481dfdad70c10da1fad9c44d1c04eddf7ef05ee638a2463ba1a7e2d675c9"></a>
- `optionalgrid.Choice#choose(Ljava/util/Optional;Loptionalgrid/Fallback;)I` · public linkage. changed operation on a public path. invoke the original public operation on both provider graphs.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `optionalgrid/Choice`

<a id="uncertainClasses"></a>
<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero class-level uncertainties, changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
