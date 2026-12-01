## Preservation review

- Registered checks [3 established](#claim-a31a862f51cff2c255f92cf3).
- Control checks [1 established](#claim-c0f79cceb837bf8553dd3216).
- Allowed differences none recorded explicitly.
- Established [q1](#claim-a31a862f51cff2c255f92cf3). Use the two draws in the order `17,29`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a31a862f51cff2c255f92cf3"></a>
**q1** · supplied deployments · established

The observation is Use the two draws in the order `17,29`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4fe1e07444cb8ad59dae912dc824f89c43a3e1dda983efb661954c9711aaee4a"}.
The domain is [{"args": ["1"], "expected": {"return": "left-17/right-29-$literal,true,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the two draws in the order `17,29`."].

[Original evidence](<receipts/dfd4509aab6eca0017fffb4b852454d6d24f4fc02cd58ad112dc896bece0b402.json>).

<a id="claim-6e716447a750ce6903c5c8f3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the supplied draw sequence to `29,17`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "f54b2d7f16be85afa0bfc6fa22bcbb144b1d90649595b07ada10ecabee2e2906"}.
The domain is [{"args": ["2"], "expected": {"return": "left-29/right-17-$literal,true,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the supplied draw sequence to `29,17`."].

[Original evidence](<receipts/8104d8e1973be614a4ba9e2abc660161c83eb10cb8558fef5bf307df9a8f0905.json>).

<a id="claim-c0f79cceb837bf8553dd3216"></a>
**q3** · supplied deployments · established

The observation is Use literal `left/right-$literal` with the same recording source..
The recorded intent is preserve, supplied by {"kind": "control", "record": "5d9de9979e25bc550cad6aabd70dcf342250a16e4c2e7bbccfd09bd53c28109b"}.
The domain is [{"args": ["3"], "expected": {"return": "left/right-$literal,true,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use literal `left/right-$literal` with the same recording source."].

[Original evidence](<receipts/fab27c8ed959789657e7995c4ee9e81e0b5555f555dd17578ea8e65703e77160.json>).

<a id="claim-94e679a707872891b26a1669"></a>
**q4** · supplied deployments · established

The observation is Within one built request ask the same creator for its root a second time. Read a marker file created under the first returned path through the second..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "282ad5bab885b29449c14bb97ae9a46c65303433a1265d7a3c04108e9bb36e3b"}.
The domain is [{"args": ["4"], "expected": {"return": "left-17/right-29-$literal,true,2,true,owned fixture,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Within one built request ask the same creator for its root a second time. Read a marker file created under the first returned path through the second."].

[Original evidence](<receipts/80f0e54ce139d81871f7b5242584f0ae74633c300d865d8dbee097966f505122.json>).


<a id="entries"></a>
### Public entries

<a id="entry-5d1bcb5a9b8ed2d36f41469e"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

