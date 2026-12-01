## Preservation review

- Registered checks [3 established](#claim-5492b53cad4225b867e407e9).
- Control checks [1 established](#claim-ad5b06f9b49f60fdef2800d1).
- Allowed differences [q1](#claim-5492b53cad4225b867e407e9), [q4](#claim-9ee05676b62a66c48b272bdd).
  [q1](#claim-5492b53cad4225b867e407e9) applies {"allowedChanges": [{"expectedNew": {"return": "-1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4d9375ebcb54dc80263ef3fc13fcfa0e9ba6df15d8fff3dedbf10cfeb565a23d"}.
  [q4](#claim-9ee05676b62a66c48b272bdd) applies {"allowedChanges": [{"expectedNew": {"return": "-1|-1|999999999"}, "input": 0}]}. Source {"kind": "selected claim", "record": "eb1d6407fc26d773599fb706bead2152a6dfee6ab7c825600d8cf3de697d8583"}.
- Established [q1](#claim-5492b53cad4225b867e407e9). Instant.EPOCH.minusNanos(1)
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-5492b53cad4225b867e407e9"></a>
**q1** · supplied deployments · established

The observation is Instant.EPOCH.minusNanos(1).
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "-1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4d9375ebcb54dc80263ef3fc13fcfa0e9ba6df15d8fff3dedbf10cfeb565a23d"}.
The domain is [{"args": ["1"], "expected": {"return": "998999999"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Instant.EPOCH.minusNanos(1)"].

[Original evidence](<receipts/23a24141e3fa1fcfdb9edf20e6abf899c398a6d9a97e60a78bb5b83b21a6cc65.json>).

<a id="claim-3e0ca17367dcd1029a0d50ea"></a>
**q2** · supplied deployments · established

The observation is Change only the offset from −1 ns to +1 ns..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "a484e97f0beba5bae44c918c478fc1fc805531f2dfe7667980c9c5c8dfde5032"}.
The domain is [{"args": ["2"], "expected": {"return": "1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the offset from −1 ns to +1 ns."].

[Original evidence](<receipts/50a42dd59d8f5a04e89b8abec32de7b6b6f95f78db87523d065de6fdbfb3265e.json>).

<a id="claim-ad5b06f9b49f60fdef2800d1"></a>
**q3** · supplied deployments · established

The observation is Use Instant.ofEpochSecond(-1) with no fractional part..
The recorded intent is preserve, supplied by {"kind": "control", "record": "ea0c0b9ca2377021cfd5880598afdd55724e67d94d969ea6628c1e622e346831"}.
The domain is [{"args": ["3"], "expected": {"return": "-1000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use Instant.ofEpochSecond(-1) with no fractional part."].

[Original evidence](<receipts/4fa2f690f1a29969a7eca4af0eb7d24885e01ab2b63509a5e47489392c700050.json>).

<a id="claim-9ee05676b62a66c48b272bdd"></a>
**q4** · supplied deployments · established

The observation is Pass the intent result to fromLong..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "-1|-1|999999999"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "eb1d6407fc26d773599fb706bead2152a6dfee6ab7c825600d8cf3de697d8583"}.
The domain is [{"args": ["4"], "expected": {"return": "998999999|0|998999999"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass the intent result to fromLong."].

[Original evidence](<receipts/f78a7d60bbcab90eb44796ae3cbafb6bdfab99d134a214289177981311d70e0f.json>).


<a id="entries"></a>
### Public entries

<a id="entry-3cde37e840ba8a8a648c8b31"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

