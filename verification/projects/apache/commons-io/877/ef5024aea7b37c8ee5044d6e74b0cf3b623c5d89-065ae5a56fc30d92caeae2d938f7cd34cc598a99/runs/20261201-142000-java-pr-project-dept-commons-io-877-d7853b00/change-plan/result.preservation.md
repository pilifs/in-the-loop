## Preservation review

- Registered checks [3 established](#claim-00aecffad13b61b5649a0a72).
- Control checks [1 established](#claim-60fa637bc38c995e7ceb89eb).
- Allowed differences [q1](#claim-00aecffad13b61b5649a0a72), [q4](#claim-954f3c8f455f3726fc171ed6).
  [q1](#claim-00aecffad13b61b5649a0a72) applies {"allowedChanges": [{"expectedNew": {"return": "UTF-16LE"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f0603f6392a733a3bdc792952db5d916701e9f649e5a1a9763470e2c7ee0d3b8"}.
  [q4](#claim-954f3c8f455f3726fc171ed6) applies {"allowedChanges": [{"expectedNew": {"return": "[-23, 0]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "65bd1648b81eb848010a180810635ae1e37896860ea0362fcf25fd1645e8e4ef"}.
- Established [q1](#claim-00aecffad13b61b5649a0a72). Apply C then E.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-00aecffad13b61b5649a0a72"></a>
**q1** · supplied deployments · established

The observation is Apply C then E..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "UTF-16LE"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f0603f6392a733a3bdc792952db5d916701e9f649e5a1a9763470e2c7ee0d3b8"}.
The domain is [{"args": ["1"], "expected": {"return": "ISO-8859-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Apply C then E."].

[Original evidence](<receipts/6c2c28f409e9d8ff44a6fe1d9458dbbd71013e84c1280eb5af123619f19c51b4.json>).

<a id="claim-f8a5d6919f3a56cc6195f866"></a>
**q2** · supplied deployments · established

The observation is Reverse only the setter order to E then C..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8b02101a183d0ec0f103f9fdb3bdf9409be46c3d882c36be6cef7fc34fd5c90f"}.
The domain is [{"args": ["2"], "expected": {"return": "ISO-8859-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the setter order to E then C."].

[Original evidence](<receipts/5576d99d3838b9bcf1aadc2e8c05127ae3c7958d5b7574994fd4550cab53561d.json>).

<a id="claim-60fa637bc38c995e7ceb89eb"></a>
**q3** · supplied deployments · established

The observation is Set only the current platform default via setCharset, then call getCharset..
The recorded intent is preserve, supplied by {"kind": "control", "record": "7f19baf517212373b52678befb3a15d6ae674838d9135b0f23846167feab467b"}.
The domain is [{"args": ["3"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set only the current platform default via setCharset, then call getCharset."].

[Original evidence](<receipts/bf1c00b9d27036ebfe420794e6db813015a7573aa0c03ba9c4888944790ac51f.json>).

<a id="claim-954f3c8f455f3726fc171ed6"></a>
**q4** · supplied deployments · established

The observation is On C then E, give the builder a temporary File and call get(), write é, close and read the raw bytes..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[-23, 0]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "65bd1648b81eb848010a180810635ae1e37896860ea0362fcf25fd1645e8e4ef"}.
The domain is [{"args": ["4"], "expected": {"return": "IllegalStateException|0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On C then E, give the builder a temporary File and call get(), write é, close and read the raw bytes."].

[Original evidence](<receipts/a15790134f5b901eace8089e947bae04c6f951b481cc57f4dabd693be3af1586.json>).


<a id="entries"></a>
### Public entries

<a id="entry-7a8901d133073cbb17a2a07b"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

