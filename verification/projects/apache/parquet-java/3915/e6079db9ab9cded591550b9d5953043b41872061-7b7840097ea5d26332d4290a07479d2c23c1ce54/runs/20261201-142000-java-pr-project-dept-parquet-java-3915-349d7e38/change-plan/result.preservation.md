## Preservation review

- Registered checks [3 established](#claim-37bc8dc62538481c3bc7075a).
- Control checks [1 established](#claim-46ee266f42cef26d566f8058).
- Allowed differences [q101](#claim-37bc8dc62538481c3bc7075a), [q102](#claim-4154e9afef0add7b9b7e355c).
  [q101](#claim-37bc8dc62538481c3bc7075a) applies {"allowedChanges": [{"expectedNew": {"return": "false|true|true|10,30"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1e99346031b672293bd3e86a183540153364bb7300779945a059517bbc8ed9ce"}.
  [q102](#claim-4154e9afef0add7b9b7e355c) applies {"allowedChanges": [{"expectedNew": {"return": "false|true|true|10,30"}, "input": 0}]}. Source {"kind": "selected claim", "record": "7ea27ce55c52d13222ba1dde99327d3c2842271a03e5f589bae79810d54b9e70"}.
- Established [q101](#claim-37bc8dc62538481c3bc7075a). Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Update the already-established bounds in order L, H.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-37bc8dc62538481c3bc7075a"></a>
**q101** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Update the already-established bounds in order L, H..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false|true|true|10,30"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1e99346031b672293bd3e86a183540153364bb7300779945a059517bbc8ed9ce"}.
The domain is [{"args": ["1"], "expected": {"return": "true|true|true|10,30"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Update the already-established bounds in order L, H."].

[Original evidence](<receipts/70d0a59910e6340c4fcd5a809dd698202bdffbe15dd671b95abf940214b02993.json>).

<a id="claim-4154e9afef0add7b9b7e355c"></a>
**q102** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the two measured updates to H, L..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false|true|true|10,30"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "7ea27ce55c52d13222ba1dde99327d3c2842271a03e5f589bae79810d54b9e70"}.
The domain is [{"args": ["2"], "expected": {"return": "true|true|true|10,30"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the two measured updates to H, L."].

[Original evidence](<receipts/4050063d30f17b7c4fb9bee24f667cf262a1380df33035033de1ab972d77a312.json>).

<a id="claim-46ee266f42cef26d566f8058"></a>
**q103** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Pass one new constant Binary instance with content [10], distinct from L..
The recorded intent is preserve, supplied by {"kind": "control", "record": "edd0e03173846ffa51e6be2bcee8eb978da01e869359410bf4473c37c65cd45a"}.
The domain is [{"args": ["3"], "expected": {"return": "true|true|true|10,30"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Pass one new constant Binary instance with content [10], distinct from L."].

[Original evidence](<receipts/e480d355e90fbfb724c9a45a20e6e6fdfaafa39549c7d7ad91425f9a019de8f1.json>).

<a id="claim-d235e6089efcdbbbf5ab0852"></a>
**q104** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. On fresh statistics use a reused one-byte backing array holding 10, update once, mutate its storage to 30 and update the same reused Binary again. Read min/max, then mutate the array to 20 without another update and read again..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "2ed250132d35a01bb45b3d0d2650bbcf9ad586a0d89000fc0bbb5fc568d6c648"}.
The domain is [{"args": ["4"], "expected": {"return": "10,30|10,30"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. On fresh statistics use a reused one-byte backing array holding 10, update once, mutate its storage to 30 and update the same reused Binary again. Read min/max, then mutate the array to 20 without another update and read again."].

[Original evidence](<receipts/f308d201e2286c18213a4fd3d3366e27a43051e65f936a0eeb191ab7866b579b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-081333507b09fe5ed0e7d732"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

