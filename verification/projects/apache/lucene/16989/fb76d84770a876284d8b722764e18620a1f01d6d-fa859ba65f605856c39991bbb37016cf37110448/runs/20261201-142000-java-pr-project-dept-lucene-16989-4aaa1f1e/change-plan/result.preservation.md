## Preservation review

- Registered checks [2 established](#claim-083e5115b167aaf613b0c5af).
- Control checks [1 established](#claim-bd246515cdb4f85b4aebfcad).
- Allowed differences none recorded explicitly.
- Established [q2](#claim-083e5115b167aaf613b0c5af). Reverse only that relative order to [tag becomes eligible, publish metadata generation]. Keep the target segment, field names and values fixed.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-083e5115b167aaf613b0c5af"></a>
**q2** · supplied deployments · established

The observation is Reverse only that relative order to [tag becomes eligible, publish metadata generation]. Keep the target segment, field names and values fixed..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "1a4ea2d795de4b852dbaa2ba88c08c6a2e46ac7f1fc4e94606418228fe7f81a7"}.
The domain is [{"args": ["2"], "expected": {"return": "[NUMERIC,BINARY]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only that relative order to [tag becomes eligible, publish metadata generation]. Keep the target segment, field names and values fixed."].

[Original evidence](<receipts/a4e34c358dd2ed6cf5d1b39f8fb5949b7e21d498fa511e79db48a3de67ca291f.json>).

<a id="claim-bd246515cdb4f85b4aebfcad"></a>
**q3** · supplied deployments · established

The observation is Publish only the numeric change in a segment where tag has never been requested. Use a separate seed segment with tag="c"..
The recorded intent is preserve, supplied by {"kind": "control", "record": "f50fd6a021d0b3d4d8adf56cf22f3c4b634baa35456795c838e94a416951d6e0"}.
The domain is [{"args": ["3"], "expected": {"return": "[NUMERIC,absent]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Publish only the numeric change in a segment where tag has never been requested. Use a separate seed segment with tag=\"c\"."].

[Original evidence](<receipts/3e5d2a24e3d010c59749cc3268a149816e27012184a087e9fc3eaf6a2a37d06c.json>).

<a id="claim-8e3a3a5bec5969bd5583da39"></a>
**q4** · supplied deployments · established

The observation is On a completed update history, capture a DirectoryReader before changing target A.tag, then update it to a, commit and open an independent reader. Read A and seed C by unique term and map the hit to its leaf before each advanceExact..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9847afb4f0840f5c3f248d37f6a130307ca5272e2399d42c20c907743148160f"}.
The domain is [{"args": ["4"], "expected": {"return": "absent,1|c,absent|a,7|c,absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a completed update history, capture a DirectoryReader before changing target A.tag, then update it to a, commit and open an independent reader. Read A and seed C by unique term and map the hit to its leaf before each advanceExact."].

[Original evidence](<receipts/9fe08d87d96db8558d425f961baa03d444fb9a57e7b0b0f9a478825c3f9bdbc5.json>).


<a id="entries"></a>
### Public entries

<a id="entry-dc31a8664f5dc5b30b2150b4"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

