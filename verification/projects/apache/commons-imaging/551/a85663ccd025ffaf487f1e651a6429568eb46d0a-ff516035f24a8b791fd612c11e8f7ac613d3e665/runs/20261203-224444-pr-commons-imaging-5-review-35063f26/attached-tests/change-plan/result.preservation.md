## Preservation review

- Registered checks [1 established](#claim-1133a946e31d3053d168898b).
- Control checks [1 established](#claim-50fbb7a5a58aa1ce451ba20e).
- Allowed differences [q9](#claim-1133a946e31d3053d168898b).
  [q9](#claim-1133a946e31d3053d168898b) applies {"allowedChanges": [{"expectedNew": {"return": "present"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a3044a6c78eacfe3a2d4e47c4109815b4b30e58849f39296c75f1d0c9ea18a75"}.
- Established [q9](#claim-1133a946e31d3053d168898b). Open each pin’s attached tests JAR and look up org/apache/commons/imaging/common/AllocatorTest.class by exact member name.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-1133a946e31d3053d168898b"></a>
**q9** · supplied deployments · established

The observation is Open each pin’s attached tests JAR and look up org/apache/commons/imaging/common/AllocatorTest.class by exact member name..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "present"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a3044a6c78eacfe3a2d4e47c4109815b4b30e58849f39296c75f1d0c9ea18a75"}.
The domain is [{"args": ["member", "org/apache/commons/imaging/common/AllocatorTest.class"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Open each pin’s attached tests JAR and look up org/apache/commons/imaging/common/AllocatorTest.class by exact member name."].

[Original evidence](<receipts/6ad734bfaf005e8d25a25d3dabc7e5659baac973ebe74bc7b0ab40fe58fa34f7.json>).

<a id="claim-50fbb7a5a58aa1ce451ba20e"></a>
**q10** · supplied deployments · established

The observation is In the same identified archives look up org/apache/commons/imaging/common/RationalNumberTest.class..
The recorded intent is preserve, supplied by {"kind": "control", "record": "40ea89397f0f438df3880d95ee26be51c27a9482e27bee33526d65ac3d207ccd"}.
The domain is [{"args": ["member", "org/apache/commons/imaging/common/RationalNumberTest.class"], "expected": {"return": "present"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "In the same identified archives look up org/apache/commons/imaging/common/RationalNumberTest.class."].

[Original evidence](<receipts/eed88cd8c12c4398d09cbccf3669c30635b2c8c1c672695632c54956bd28aa45.json>).


<a id="entries"></a>
### Public entries

<a id="entry-6158d4baa71afa5794f45e3e"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

