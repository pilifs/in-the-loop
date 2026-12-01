## Preservation review

- Registered checks [4 established](#claim-b48dbf09f753942a238a2ad6).
- Control checks [1 established](#claim-381a22fdf95e28fa9098ad3f).
- Allowed differences none recorded explicitly.
- Established [q1](#claim-b48dbf09f753942a238a2ad6). Use the two draws in the order `17,29`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-b48dbf09f753942a238a2ad6"></a>
**q1** · supplied deployments · established

The observation is Use the two draws in the order `17,29`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4fe1e07444cb8ad59dae912dc824f89c43a3e1dda983efb661954c9711aaee4a"}.
The domain is [{"args": ["1"], "expected": {"return": "left-17/right-29-$literal,true,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the two draws in the order `17,29`."].

[Original evidence](<receipts/7e21903313a0ed4159f0f3a8ce106b4257171c532e0e36b8fb0e0f9af48ed7b3.json>).

<a id="claim-8da91dccab540a7d81e2a8b6"></a>
**q2** · supplied deployments · established

The observation is Reverse only the supplied draw sequence to `29,17`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "f54b2d7f16be85afa0bfc6fa22bcbb144b1d90649595b07ada10ecabee2e2906"}.
The domain is [{"args": ["2"], "expected": {"return": "left-29/right-17-$literal,true,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the supplied draw sequence to `29,17`."].

[Original evidence](<receipts/0b6087591401e804e3110b6b48c64df6fc67857e6cb84c63bcac44c1c2ef6677.json>).

<a id="claim-381a22fdf95e28fa9098ad3f"></a>
**q3** · supplied deployments · established

The observation is Use literal `left/right-$literal` with the same recording source..
The recorded intent is preserve, supplied by {"kind": "control", "record": "5d9de9979e25bc550cad6aabd70dcf342250a16e4c2e7bbccfd09bd53c28109b"}.
The domain is [{"args": ["3"], "expected": {"return": "left/right-$literal,true,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use literal `left/right-$literal` with the same recording source."].

[Original evidence](<receipts/2c968a92045081d04a5fa51673e1459aaf309260396600246d6edde623265e02.json>).

<a id="claim-4653b490817a26abe5a146c0"></a>
**q4** · supplied deployments · established

The observation is Within one built request ask the same creator for its root a second time. Read a marker file created under the first returned path through the second..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "282ad5bab885b29449c14bb97ae9a46c65303433a1265d7a3c04108e9bb36e3b"}.
The domain is [{"args": ["4"], "expected": {"return": "left-17/right-29-$literal,true,2,true,owned fixture,2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Within one built request ask the same creator for its root a second time. Read a marker file created under the first returned path through the second."].

[Original evidence](<receipts/7c2e29428bb7af0254bdbe39f2ef5e8a9e4df8c7aa78b1b920937f4c651dd016.json>).

<a id="claim-9a8906a110a78dedc8b1d259"></a>
**q6** · supplied deployments · established

The observation is Two fresh launcher requests with successive distinct draws 17 and 29, each expanding one placeholder..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "d94668d495733a0fefd02d442424a48f974af4feae482b0a00f5ec23a889b947"}.
The domain is [{"args": ["6"], "expected": {"return": "owned-17,owned-29,true,true,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Two fresh launcher requests with successive distinct draws 17 and 29, each expanding one placeholder."].

[Original evidence](<receipts/c2a5b94d4ce3341ffbd81d39f0c019c98e37599e4ae329adf9c9b3b82b4575ba.json>).


<a id="entries"></a>
### Public entries

<a id="entry-553e2cfaa18e4d3d9e833dd7"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

