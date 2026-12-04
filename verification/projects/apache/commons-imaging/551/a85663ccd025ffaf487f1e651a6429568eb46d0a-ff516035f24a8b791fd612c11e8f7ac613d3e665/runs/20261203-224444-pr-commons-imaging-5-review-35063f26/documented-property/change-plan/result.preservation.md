## Preservation review

- Registered checks [1 established](#claim-e09791b24585580675d9ea5a).
- Allowed differences none recorded explicitly.
- Established [q8](#claim-e09791b24585580675d9ea5a). In a fresh initialization set only the property named by the check Javadoc, org.apache.commons.imaging.common.mylzw.AllocationChecker, to 32. Leave the canonical allocator property unset. Call byteArray(33).
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-e09791b24585580675d9ea5a"></a>
**q8** · supplied deployments · established

The observation is In a fresh initialization set only the property named by the check Javadoc, org.apache.commons.imaging.common.mylzw.AllocationChecker, to 32. Leave the canonical allocator property unset. Call byteArray(33)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "5ec2d2fd90e571b7ccd41392f88528141486d78a418746b1cb5c8f318762c859"}.
The domain is [{"args": ["documented"], "expected": {"return": "byte[33]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "In a fresh initialization set only the property named by the check Javadoc, org.apache.commons.imaging.common.mylzw.AllocationChecker, to 32. Leave the canonical allocator property unset. Call byteArray(33)."].

[Original evidence](<receipts/7e62f58e79630af5c9b6981bd2ca8c67dceb0dd71f2bebf4f28cea4a2d516ce1.json>).


<a id="entries"></a>
### Public entries

<a id="entry-4f18c8fe2e6bafec0aa3a436"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

