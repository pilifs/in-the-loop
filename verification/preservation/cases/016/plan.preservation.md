## Preservation review

- Registered checks [1 refuted](#claim-032c7da29d87e61ea5e9695d).
- Additional checks [1 refuted](#claim-cb283de76cfeac6819410caf).
- Allowed differences none recorded explicitly.
- Refuted [returned delay](#claim-032c7da29d87e61ea5e9695d). Input 62 gave [9223372036854775807] on the parent and [4611686018427387904] on the landing runtime. Classification: observed difference pending review.
- Refuted [stated delay interval](#claim-cb283de76cfeac6819410caf). Input 63 gave [true] on the parent and [false] on the landing runtime. Classification: regression.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- [0 of 1 localized changed methods](#bytecode) have no qualified check tied to an observable (partial). 0 have static or execution evidence only, 0 have none.
- Localized methods by provider [1 application](#bytecode).
- [1 effective changed classes](#changedClasses), [0 class-level uncertainties](#uncertainClasses), [0 changed resources](#changedResources), [0 provider moves](#providerMoves), [0 other physical changes](#otherPhysicalChanges), 1 ranked entries.
- Additional observations [3 selected](#candidates) and 0 deferred. The default allowance is 3.

<a id="claims"></a>
### Claims and observations

<a id="claim-032c7da29d87e61ea5e9695d"></a>
**returned delay** · supplied deployments · refuted

The observation is return.
The recorded intent is equal, supplied by {"kind": "selected claim", "record": "67690725f2064e62099d147cc49ab70985d1d8dd31ed92d0a34b7aca1a031836"}.
The domain is {"shape": "bounded delay", "size": 8}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 62, "classification": "observed difference pending review", "new": [4611686018427387904], "old": [9223372036854775807], "status": "refuted"}.

[Original evidence](<receipts/eef118b9d292b9116930dc5e1825bc6e7b3dc16cb942259a9e7d7c9cfb7e168b.json>).

<a id="claim-cb283de76cfeac6819410caf"></a>
**stated delay interval** · supplied deployments · refuted

The observation is within declared bounds.
The recorded intent is true-on-each, supplied by {"kind": "independent invariant", "record": {"appliesTo": "net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J", "precondition": "attempt >= 0 and capMillis >= baseMillis > 0", "relation": "baseMillis <= result <= capMillis", "source": "examples/apps/quorum/src/contract/properties.contract"}}.
The domain is {"shape": "bounded delay", "size": 8}. Recorded assumptions are ["same serialized input history and isolated single-threaded JVM environment"].
Witness: {"arguments": 63, "classification": "regression", "new": [false], "old": [true], "status": "refuted"}.

[Original evidence](<receipts/eef118b9d292b9116930dc5e1825bc6e7b3dc16cb942259a9e7d7c9cfb7e168b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-a84965772d2f680d8cbe0ef4"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode

Instruction counts are unavailable from this inventory.

<a id="method-a84965772d2f680d8cbe0ef4"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` (changed). old application in slot 0 `a38aac8a37df`, new application in slot 0 `b512e2ca31a0`. 2 static links. Body hits on neither side. Checked observations: [\["return"\] (refuted)](#claim-032c7da29d87e61ea5e9695d), [\["within declared bounds"\] (refuted)](#claim-cb283de76cfeac6819410caf). Remaining: other observations, inputs and histories outside these checks.


<a id="candidates"></a>
### Additional candidates

<a id="4a9c5a821c5bd070713bd311c12a29118b038c97081a79bcd4261b26d2829699"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` · exceptional post-state. changed operation on a public path. catch the escaping exception and inspect the same destination or receiver.

<a id="1828f3d397c882b51d6d0ac7e16336aee96dc205c76021f6232866f3d8b5ce50"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` · boundary invariant. changed operation on a public path. compare the result with a separately registered bound or reference.

<a id="2625eb7d69d768e2698b11e4f5b776ba4dfd2e5d4804f62f738d7ac581e79a09"></a>
- `net.terminalvalue.quorum.backoff.Backoff#delayMillis(IJJ)J` · public linkage. changed operation on a public path. invoke the original public operation on both provider graphs.


### Deployment inventory


<a id="changedClasses"></a>
**Effective changed classes**

- `net/terminalvalue/quorum/backoff/Backoff`

<a id="uncertainClasses"></a>
<a id="changedResources"></a>
<a id="providerMoves"></a>
<a id="otherPhysicalChanges"></a>

The inventory recorded zero class-level uncertainties, changed resources, provider moves, other physical changes.

### Inventory limits

- only the registered public owner was localized
- Static chains describe symbolic calls. Virtual dispatch, initialization, reflection, factory state and resource lookups require an original caller.
