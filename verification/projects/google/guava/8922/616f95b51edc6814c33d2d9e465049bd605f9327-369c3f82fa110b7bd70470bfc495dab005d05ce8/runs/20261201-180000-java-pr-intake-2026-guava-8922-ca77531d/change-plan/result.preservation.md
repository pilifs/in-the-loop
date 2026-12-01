## Preservation review

- Registered checks [3 established](#claim-2a5d99892d4487368ebe8e9f).
- Control checks [1 established](#claim-efa91891fd547c41d12a5dca).
- Allowed differences none recorded explicitly.
- Established [q1](#claim-2a5d99892d4487368ebe8e9f). Payload 01 02 03 04 05 06 07 08 after the sentinel
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-2a5d99892d4487368ebe8e9f"></a>
**q1** · supplied deployments · established

The observation is Payload 01 02 03 04 05 06 07 08 after the sentinel.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "01f0d6bda48ee5ed166899c1fd5e0b994068f0f819bde39ee7fe5851f0380a8a"}.
The domain is [{"args": ["1"], "expected": {"return": "f3d2cee53d149ec9|f3d2cee53d149ec9"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Payload 01 02 03 04 05 06 07 08 after the sentinel"].

[Original evidence](<receipts/1402faa0be5e5ff643edb8cc9681e121184d162e2c2f65f65b453b7f8d6dc5e1.json>).

<a id="claim-f45b8933f52965b42e8bad71"></a>
**q2** · supplied deployments · established

The observation is Reverse only the eight payload bytes to 08 07 06 05 04 03 02 01.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "6724392425fdf685d9b9d6ecb58261e4d0604d15b033cb34d6c992199d1f0739"}.
The domain is [{"args": ["2"], "expected": {"return": "2493b47cc124f01c|2493b47cc124f01c"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the eight payload bytes to 08 07 06 05 04 03 02 01"].

[Original evidence](<receipts/c43c54c07b3bacbbe6c03fd51ac5f10efdd63522e32f4e8df9180b7846bda960.json>).

<a id="claim-efa91891fd547c41d12a5dca"></a>
**q3** · supplied deployments · established

The observation is Hash the four UTF-8 bytes of `test`.
The recorded intent is preserve, supplied by {"kind": "control", "record": "268e8b6f00e82245eb3023da174f7b3d776358cdd5f6eb677c339b6c884efc96"}.
The domain is [{"args": ["3"], "expected": {"return": "8581389452482819506"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Hash the four UTF-8 bytes of `test`"].

[Original evidence](<receipts/ce33fc2c5d167b65b90341b75f7f593ef2c1a530ddc194f8ff0d160f5c9b7daf.json>).

<a id="claim-188bc087de480e4d3690161f"></a>
**q4** · supplied deployments · established

The observation is Wrap the original nine-byte array in a heap ByteBuffer, set position 1 and limit 9, and pass it to `hashBytes(buffer)`.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "0727d8ea2fabc5678aa17488354ec0d888a7b5a50daed23a53edc09a149782f0"}.
The domain is [{"args": ["4"], "expected": {"return": "f3d2cee53d149ec9|9|9|99"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Wrap the original nine-byte array in a heap ByteBuffer, set position 1 and limit 9, and pass it to `hashBytes(buffer)`"].

[Original evidence](<receipts/763f28fa0756381a53b2bb3301ead10cef5ad3e410126e368b82117e6a15f826.json>).


<a id="entries"></a>
### Public entries

<a id="entry-3f6d5feda73569db91860149"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

