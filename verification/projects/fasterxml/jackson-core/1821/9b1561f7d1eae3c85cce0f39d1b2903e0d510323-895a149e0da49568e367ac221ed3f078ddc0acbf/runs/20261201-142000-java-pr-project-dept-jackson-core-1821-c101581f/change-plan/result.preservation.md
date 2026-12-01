## Preservation review

- Registered checks [3 established](#claim-171c4e0e095fffcc4a70d1b1).
- Control checks [1 established](#claim-69a070c44d276ff8884b45f1).
- Allowed differences [q1](#claim-171c4e0e095fffcc4a70d1b1), [q2](#claim-ebbb8f1d8a51f1cfbd59d9b3), [q4](#claim-a95e3613c66779c09119291b).
  [q1](#claim-171c4e0e095fffcc4a70d1b1) applies {"allowedChanges": [{"expectedNew": {"return": "[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "8d06035cb0fcf1f78731c26f16fdef1b25d70b5e481500ba2f8c5badb4ee9919"}.
  [q2](#claim-ebbb8f1d8a51f1cfbd59d9b3) applies {"allowedChanges": [{"expectedNew": {"return": "[VALUE_NUMBER_FLOAT:true:Infinity, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:NaN]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5bea6d899a437b424bc18a6633b2343c6456246176508a59ebaa08431582baa8"}.
  [q4](#claim-a95e3613c66779c09119291b) applies {"allowedChanges": [{"expectedNew": {"return": "[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]|[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5e04d131ab2ee881b1aac9c9b561a453cb8c502aa3cb897f07b111a3bd2aa7e4"}.
- Established [q1](#claim-171c4e0e095fffcc4a70d1b1). Feed [NaN,1.5,Infinity].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-171c4e0e095fffcc4a70d1b1"></a>
**q1** · supplied deployments · established

The observation is Feed [NaN,1.5,Infinity]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8d06035cb0fcf1f78731c26f16fdef1b25d70b5e481500ba2f8c5badb4ee9919"}.
The domain is [{"args": ["1"], "expected": {"return": "[VALUE_NUMBER_FLOAT:false:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:false:Infinity]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Feed [NaN,1.5,Infinity]."].

[Original evidence](<receipts/94e6546ac5c58dd70792de88837a2520ceb2a5e72efb28cc08199fefed1bba3c.json>).

<a id="claim-ebbb8f1d8a51f1cfbd59d9b3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the numeric token sequence to [Infinity,1.5,NaN]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[VALUE_NUMBER_FLOAT:true:Infinity, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:NaN]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5bea6d899a437b424bc18a6633b2343c6456246176508a59ebaa08431582baa8"}.
The domain is [{"args": ["2"], "expected": {"return": "[VALUE_NUMBER_FLOAT:false:Infinity, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:false:NaN]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the numeric token sequence to [Infinity,1.5,NaN]."].

[Original evidence](<receipts/3a1745d1a5881830293ab5a0576ef4dac10f53dbf57783b4b2c0c99a209813bf.json>).

<a id="claim-69a070c44d276ff8884b45f1"></a>
**q3** · supplied deployments · established

The observation is With the original parser, feed [0,1.5]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "42d2a23e69553a3fe2f39e2db22d164012fbbff6c1c527a41442135a6611ad80"}.
The domain is [{"args": ["3"], "expected": {"return": "[VALUE_NUMBER_INT:false:0.0, VALUE_NUMBER_FLOAT:false:1.5]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "With the original parser, feed [0,1.5]."].

[Original evidence](<receipts/2c6d101053fca12592bf757ee546d9edb3d1747b687ce4b5bc1ed462e4b8e7e1.json>).

<a id="claim-a95e3613c66779c09119291b"></a>
**q4** · supplied deployments · established

The observation is Repeat the intent via the nonblocking ByteBuffer parser, supplying one byte when more input is requested, then compare with a blocking byte-array parser on the same document..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]|[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5e04d131ab2ee881b1aac9c9b561a453cb8c502aa3cb897f07b111a3bd2aa7e4"}.
The domain is [{"args": ["4"], "expected": {"return": "[VALUE_NUMBER_FLOAT:false:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:false:Infinity]|[VALUE_NUMBER_FLOAT:true:NaN, VALUE_NUMBER_FLOAT:false:1.5, VALUE_NUMBER_FLOAT:true:Infinity]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat the intent via the nonblocking ByteBuffer parser, supplying one byte when more input is requested, then compare with a blocking byte-array parser on the same document."].

[Original evidence](<receipts/3ccd1e0b1fa93ba074e118ce4660353229c05d718b05c3ea1ab3b5cada32a563.json>).


<a id="entries"></a>
### Public entries

<a id="entry-4872f88b61ade801f5ea4c02"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

