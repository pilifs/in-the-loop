## Preservation review

- Registered checks [3 established](#claim-af8ccedeefd2dd2c938a78b0).
- Control checks [1 established](#claim-71cd0e59008b27e6a0933dab).
- Allowed differences [q101](#claim-af8ccedeefd2dd2c938a78b0), [q102](#claim-e16d445fa9e421364c9e1639).
  [q101](#claim-af8ccedeefd2dd2c938a78b0) applies {"allowedChanges": [{"expectedNew": {"return": "[0,0,12.5, 0,0,13.5, 0,0,14.5, 0,0,15.5]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5a7661ce635493d24f792a04a6dcc4a8321ea091952c3e76ed792169b3eaeb8a"}.
  [q102](#claim-e16d445fa9e421364c9e1639) applies {"allowedChanges": [{"expectedNew": {"return": "[0,0,14.5, 0,0,15.5, 0,0,12.5, 0,0,13.5]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "481268a1f4a3c34f29e4bfd772c820b1107303715f8cb9c8df73c9509eba958d"}.
- Established [q101](#claim-af8ccedeefd2dd2c938a78b0). Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Read the two pages in the given order.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-af8ccedeefd2dd2c938a78b0"></a>
**q101** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Read the two pages in the given order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[0,0,12.5, 0,0,13.5, 0,0,14.5, 0,0,15.5]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5a7661ce635493d24f792a04a6dcc4a8321ea091952c3e76ed792169b3eaeb8a"}.
The domain is [{"args": ["1"], "expected": {"return": "level-read|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Read the two pages in the given order."].

[Original evidence](<receipts/2ae96cf0b873435346f0c20eb18896d90b3c5be93e5ea38f5a47b76899ba0d9d.json>).

<a id="claim-e16d445fa9e421364c9e1639"></a>
**q102** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the order of the two complete pages..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[0,0,14.5, 0,0,15.5, 0,0,12.5, 0,0,13.5]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "481268a1f4a3c34f29e4bfd772c820b1107303715f8cb9c8df73c9509eba958d"}.
The domain is [{"args": ["2"], "expected": {"return": "level-read|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the order of the two complete pages."].

[Original evidence](<receipts/d2b930c1ba49e3c11ef75fc9b118f4a1ea181b3ed9d507163f1282fb17744b4e.json>).

<a id="claim-71cd0e59008b27e6a0933dab"></a>
**q103** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Change only the original pages’ unused repetition-level header from PLAIN to RLE..
The recorded intent is preserve, supplied by {"kind": "control", "record": "e72d69ce72a73e44eaee5bd25934559874b4a18563c54930c742b4e40d7e4055"}.
The domain is [{"args": ["3"], "expected": {"return": "[0,0,12.5, 0,0,13.5, 0,0,14.5, 0,0,15.5]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Change only the original pages’ unused repetition-level header from PLAIN to RLE."].

[Original evidence](<receipts/df528765c1e57e93c18a64abb76575349901445f544c8f9cb0605b2fa0f93117.json>).

<a id="claim-b4c8239958e56c57567a1141"></a>
**q104** · supplied deployments · established

The observation is Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Use a repeated double column and two V1 pages written in memory with RLE repetition and definition levels. Store the original four doubles with repetition levels 0,1,0,1 and definition level 1 throughout..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "96e93044afadf82012f319bc1b0e78c5c73ea9458616fe26a0b8a6b356d21a37"}.
The domain is [{"args": ["4"], "expected": {"return": "[0,1,12.5, 1,1,13.5, 0,1,14.5, 1,1,15.5]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Use a repeated double column and two V1 pages written in memory with RLE repetition and definition levels. Store the original four doubles with repetition levels 0,1,0,1 and definition level 1 throughout."].

[Original evidence](<receipts/7a37397c9e8a88a9a286d3d78fa2a2e5aa476767a596c5b78245a4a6164171c6.json>).


<a id="entries"></a>
### Public entries

<a id="entry-d7f221ef2ffe2bcb84eb61b7"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

