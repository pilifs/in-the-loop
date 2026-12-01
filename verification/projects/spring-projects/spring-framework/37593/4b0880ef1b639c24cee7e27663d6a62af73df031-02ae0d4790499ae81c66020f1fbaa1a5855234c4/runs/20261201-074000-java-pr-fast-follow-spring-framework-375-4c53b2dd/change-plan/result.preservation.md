## Preservation review

- Registered checks [4 established](#claim-a206005cad428069c53f2465).
- Control checks [1 established](#claim-ed7f4def3cff0d2273f315e8).
- Allowed differences [q1](#claim-a206005cad428069c53f2465), [q2](#claim-7befb868297aa7f1b255c604), [q4](#claim-6f6d7331d6c4f96795d2ee2d).
  [q1](#claim-a206005cad428069c53f2465) applies {"allowedChanges": [{"expectedNew": {"return": "rejected,0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "98bf108a131e2df244a0f06b6a110cfa33ba413c38d66f81ace3475d991cc807"}.
  [q2](#claim-7befb868297aa7f1b255c604) applies {"allowedChanges": [{"expectedNew": {"return": "rejected,0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "942622fe735b4671dc3885a3d8ae24f912d10ded44cdfafcc8a8d362cb550b17"}.
  [q4](#claim-6f6d7331d6c4f96795d2ee2d) applies {"allowedChanges": [{"expectedNew": {"return": "rejected,0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "98d23a32e5ddd7c669405fdaf544a564e0c242f1c6f9746c2e11fce53e710a30"}.
- Established [q1](#claim-a206005cad428069c53f2465). Use `"dev &"`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a206005cad428069c53f2465"></a>
**q1** · supplied deployments · established

The observation is Use `"dev &"`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "rejected,0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "98bf108a131e2df244a0f06b6a110cfa33ba413c38d66f81ace3475d991cc807"}.
The domain is [{"args": ["1"], "expected": {"return": "true,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `\"dev &\"`."].

[Original evidence](<receipts/1d3a8865391c10bc4af2c93b1e6e02ae8f5c40e7957a9a4df4e56ec3d012b16d.json>).

<a id="claim-7befb868297aa7f1b255c604"></a>
**q2** · supplied deployments · established

The observation is Reverse only the token order to `"& dev"`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "rejected,0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "942622fe735b4671dc3885a3d8ae24f912d10ded44cdfafcc8a8d362cb550b17"}.
The domain is [{"args": ["2"], "expected": {"return": "true,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the token order to `\"& dev\"`."].

[Original evidence](<receipts/1397a554ea1309c8762acb579247c53b5f62fb942ec151050a490641e2e379af.json>).

<a id="claim-ed7f4def3cff0d2273f315e8"></a>
**q3** · supplied deployments · established

The observation is Use `"dev & !prod"`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "3d370a107a0f3ea69817bc6ed9da29402824bf9d546afe0555edd08b81c313fe"}.
The domain is [{"args": ["3"], "expected": {"return": "true,false,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `\"dev & !prod\"`."].

[Original evidence](<receipts/78e64d607183aad8f587207ffc823ea7183b461e9b309825f81bd8b10464ebd8.json>).

<a id="claim-6f6d7331d6c4f96795d2ee2d"></a>
**q4** · supplied deployments · established

The observation is Use `"dev !prod"`, then, if constructed, pass a predicate that never reports an active profile..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "rejected,0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "98d23a32e5ddd7c669405fdaf544a564e0c242f1c6f9746c2e11fce53e710a30"}.
The domain is [{"args": ["4"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `\"dev !prod\"`, then, if constructed, pass a predicate that never reports an active profile."].

[Original evidence](<receipts/315e00fe6ab1bb5d8955938301ef3203f9d77587179bf748c97a513184284891.json>).

<a id="claim-7fde7e23491e3001dd450920"></a>
**q5** · supplied deployments · established

The observation is Use `"dev &&& prod"`, with both names active..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "3bbbcc938a8ed275d0d3cbe0a94c4677b33dde3c0c305fa928aa3c3732d23e25"}.
The domain is [{"args": ["5"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `\"dev &&& prod\"`, with both names active."].

[Original evidence](<receipts/e271011ab6c0a3d1a1458771a6d251e2f9614a168e54979069c03d9696717514.json>).


<a id="entries"></a>
### Public entries

<a id="entry-da3461b587aade176254f5cf"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

