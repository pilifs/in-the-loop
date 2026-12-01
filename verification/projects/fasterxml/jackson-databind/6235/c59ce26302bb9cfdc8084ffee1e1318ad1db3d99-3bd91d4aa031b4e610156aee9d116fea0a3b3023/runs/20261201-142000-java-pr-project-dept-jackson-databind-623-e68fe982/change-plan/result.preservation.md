## Preservation review

- Registered checks [3 established](#claim-80aa8911e728fc0d333e5e71).
- Control checks [1 established](#claim-5418375ed707c4cae24dadd7).
- Allowed differences [q1](#claim-80aa8911e728fc0d333e5e71), [q2](#claim-7c40ad7ee01986c7f56b6bc3), [q4](#claim-87e555c443b59e7d196587d8).
  [q1](#claim-80aa8911e728fc0d333e5e71) applies {"allowedChanges": [{"expectedNew": {"return": "[\"JANUARY\",\"DECEMBER\"]|[JANUARY, DECEMBER]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b88657b6184d4afa8deeea08e96ab30f89c897061c0ebc6b6400f16672dc212e"}.
  [q2](#claim-7c40ad7ee01986c7f56b6bc3) applies {"allowedChanges": [{"expectedNew": {"return": "[\"DECEMBER\",\"JANUARY\"]|[DECEMBER, JANUARY]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "968857c385ec65e031436191792c847c738aa1bc1bc5d8470a62a0dacaf8f4a7"}.
  [q4](#claim-87e555c443b59e7d196587d8) applies {"allowedChanges": [{"expectedNew": {"return": "[JANUARY, FEBRUARY, MARCH, APRIL, MAY, JUNE, JULY, AUGUST, SEPTEMBER, OCTOBER, NOVEMBER, DECEMBER]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c305ab2bd586ee2a012ddf6beae13daa2c1c9005d7bccb45e965b3343f063fde"}.
- Established [q1](#claim-80aa8911e728fc0d333e5e71). Write [JANUARY,DECEMBER].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-80aa8911e728fc0d333e5e71"></a>
**q1** · supplied deployments · established

The observation is Write [JANUARY,DECEMBER]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[\"JANUARY\",\"DECEMBER\"]|[JANUARY, DECEMBER]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b88657b6184d4afa8deeea08e96ab30f89c897061c0ebc6b6400f16672dc212e"}.
The domain is [{"args": ["1"], "expected": {"return": "[0,11]|[JANUARY, DECEMBER]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Write [JANUARY,DECEMBER]."].

[Original evidence](<receipts/d582ad178e84b576a6354632b54f2e572eb61cd2ea12e0ed076420811134d296.json>).

<a id="claim-7c40ad7ee01986c7f56b6bc3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the input array..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[\"DECEMBER\",\"JANUARY\"]|[DECEMBER, JANUARY]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "968857c385ec65e031436191792c847c738aa1bc1bc5d8470a62a0dacaf8f4a7"}.
The domain is [{"args": ["2"], "expected": {"return": "[11,0]|[DECEMBER, JANUARY]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the input array."].

[Original evidence](<receipts/70c4681bf818fecb83cfa6e1f665f258b25222b10c106d73f3a9e77b337914e7.json>).

<a id="claim-5418375ed707c4cae24dadd7"></a>
**q3** · supplied deployments · established

The observation is Remove the string override, keep ONE_BASED_MONTHS disabled..
The recorded intent is preserve, supplied by {"kind": "control", "record": "25819a32506af33660ff26a5cc6771e9c1613f51822114067b79a22e3eb7d65e"}.
The domain is [{"args": ["3"], "expected": {"return": "[0,11]|[JANUARY, DECEMBER]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Remove the string override, keep ONE_BASED_MONTHS disabled."].

[Original evidence](<receipts/1293d6e112ccf3016e7d8d91d7aff87e2695c340f0d3ab27c2bd2035ecb049d3.json>).

<a id="claim-87e555c443b59e7d196587d8"></a>
**q4** · supplied deployments · established

The observation is Keep the STRING override and use acceptJsonFormatVisitor on Month.class with a recording JsonStringFormatVisitor..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[JANUARY, FEBRUARY, MARCH, APRIL, MAY, JUNE, JULY, AUGUST, SEPTEMBER, OCTOBER, NOVEMBER, DECEMBER]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c305ab2bd586ee2a012ddf6beae13daa2c1c9005d7bccb45e965b3343f063fde"}.
The domain is [{"args": ["4"], "expected": {"return": "[date-time]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the STRING override and use acceptJsonFormatVisitor on Month.class with a recording JsonStringFormatVisitor."].

[Original evidence](<receipts/ff7e2d37b84249f2e87c8cdecc67511dfe0272c0c27249c1a17c4b76c7bd1cf1.json>).


<a id="entries"></a>
### Public entries

<a id="entry-3cfd6e87d3db402f8807cb3e"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

