## Preservation review

- Registered checks [3 established](#claim-543ab374c2bc5c6ca1097260).
- Control checks [1 established](#claim-1177441bd83784d48cd9373a).
- Allowed differences [q1](#claim-543ab374c2bc5c6ca1097260), [q2](#claim-4c7e23a8b8e1b7ebc7112aa0), [q4](#claim-b4b0c5623b718a92ad6befbc).
  [q1](#claim-543ab374c2bc5c6ca1097260) applies {"allowedChanges": [{"expectedNew": {"return": "1000,[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "709a35044e85e40eceb9b0745fcb9ce945b1de1f6f82772a12122d0b42a92afd"}.
  [q2](#claim-4c7e23a8b8e1b7ebc7112aa0) applies {"allowedChanges": [{"expectedNew": {"return": "-1000,[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "838a4a98e3ca889e9c5ab783eefc421ff5c85de561a42cc4f7e3a584b03df826"}.
  [q4](#claim-b4b0c5623b718a92ad6befbc) applies {"allowedChanges": [{"expectedNew": {"return": "2147483647,[k]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c8eea4ed7f959e1ab1eb9ba47835c9db79f7b0c10206d66a1c9eb81d9bfd28e2"}.
- Established [q1](#claim-543ab374c2bc5c6ca1097260). Use one mapping k → 1000.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-543ab374c2bc5c6ca1097260"></a>
**q1** · supplied deployments · established

The observation is Use one mapping k → 1000..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1000,[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "709a35044e85e40eceb9b0745fcb9ce945b1de1f6f82772a12122d0b42a92afd"}.
The domain is [{"args": ["1"], "expected": {"return": "-24,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use one mapping k → 1000."].

[Original evidence](<receipts/c7de90ceee567af429e9ccf1e64eb6d01de26621e7d5438ecd5ba80b9bbf9210.json>).

<a id="claim-4c7e23a8b8e1b7ebc7112aa0"></a>
**q2** · supplied deployments · established

The observation is Change only the map value to −1000..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "-1000,[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "838a4a98e3ca889e9c5ab783eefc421ff5c85de561a42cc4f7e3a584b03df826"}.
The domain is [{"args": ["2"], "expected": {"return": "24,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the map value to −1000."].

[Original evidence](<receipts/0c9eb237023f268e9fc5fc116e3da7b42dcde8d65280d71fbae99927f0ee2205.json>).

<a id="claim-1177441bd83784d48cd9373a"></a>
**q3** · supplied deployments · established

The observation is Use 127 as the map value..
The recorded intent is preserve, supplied by {"kind": "control", "record": "2cf5fad04ff0f525a9c4700ac1798446afc87762d0343baad4a93788347a9f96"}.
The domain is [{"args": ["3"], "expected": {"return": "127,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use 127 as the map value."].

[Original evidence](<receipts/6c04d0d212421e8f31f5b2507b41c2f74f86abb53bb28723447042956cd6e33a.json>).

<a id="claim-b4b0c5623b718a92ad6befbc"></a>
**q4** · supplied deployments · established

The observation is Remove the entry. Retain the recording function returning Integer.MAX_VALUE..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2147483647,[k]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c8eea4ed7f959e1ab1eb9ba47835c9db79f7b0c10206d66a1c9eb81d9bfd28e2"}.
The domain is [{"args": ["4"], "expected": {"return": "-1,[k]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Remove the entry. Retain the recording function returning Integer.MAX_VALUE."].

[Original evidence](<receipts/c44fd7a541c3a0eb0cfdcda4e5da32ecdf749105991cee5fdefd0e5d60db76c5.json>).


<a id="entries"></a>
### Public entries

<a id="entry-efcd64e74e16e225caaeacd4"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

