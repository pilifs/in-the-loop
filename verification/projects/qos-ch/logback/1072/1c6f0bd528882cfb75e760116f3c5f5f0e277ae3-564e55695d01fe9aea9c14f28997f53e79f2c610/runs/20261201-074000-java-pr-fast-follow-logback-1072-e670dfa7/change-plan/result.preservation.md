## Preservation review

- Registered checks [6 established](#claim-fe639359d62cfe8c9afaac0f).
- Control checks [1 established](#claim-f0dfd5af13baf6f0e2df975f).
- Allowed differences [q1](#claim-fe639359d62cfe8c9afaac0f), [q4](#claim-021f0f2d99fd81dec6ef0d4e), [q7](#claim-35a31ff82b16bf0a1732403d).
  [q1](#claim-fe639359d62cfe8c9afaac0f) applies {"allowedChanges": [{"expectedNew": {"return": "HXF,false,false,[footer, close, stop:true]|HXF,false,false,[footer, close, stop:true, stop:false]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "be39d5bd7f2c714207e9b8f6483761997dbd1ff713fd2b13317df686a22e6453"}.
  [q4](#claim-021f0f2d99fd81dec6ef0d4e) applies {"allowedChanges": [{"expectedNew": {"return": "HXF,false,false,[footer, close, stop:true]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6a97dfaf7fd9ff3cd200331732b0ef5990229dc0dbd8da790561e29f5f1e2c20"}.
  [q7](#claim-35a31ff82b16bf0a1732403d) applies {"allowedChanges": [{"expectedNew": {"return": "HXF,false,false,[footer, close, stop:true]|true,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "98b093c96c5615b71ab9c3776827c929b09d893f5a7fa39a1beab8ed283f4357"}.
- Established [q1](#claim-fe639359d62cfe8c9afaac0f). Stop the appender first, then explicitly stop the encoder.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-fe639359d62cfe8c9afaac0f"></a>
**q1** · supplied deployments · established

The observation is Stop the appender first, then explicitly stop the encoder..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "HXF,false,false,[footer, close, stop:true]|HXF,false,false,[footer, close, stop:true, stop:false]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "be39d5bd7f2c714207e9b8f6483761997dbd1ff713fd2b13317df686a22e6453"}.
The domain is [{"args": ["1"], "expected": {"return": "HXF,false,true,[footer, close]|HXF,false,false,[footer, close, stop:true]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Stop the appender first, then explicitly stop the encoder."].

[Original evidence](<receipts/c858615bcaea518c8bb93c1e1c1eec08941a4bec7c7600e9379bb68ab9bb4615.json>).

<a id="claim-c62ac3812d8c36324d0bfc13"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two stop calls: explicitly stop encoder first, then appender..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "a8e28148569dff5192ec77026d5e10b8a96bf4a1a1b9285f5aa63105d8fef311"}.
The domain is [{"args": ["2"], "expected": {"return": "HXF,false,false,[stop:true, footer, close]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two stop calls: explicitly stop encoder first, then appender."].

[Original evidence](<receipts/c70132acce3480f0f8c735efe1114bfae9afa8c2324d0442172d268db1abab98.json>).

<a id="claim-f0dfd5af13baf6f0e2df975f"></a>
**q3** · supplied deployments · established

The observation is After start and one append, inspect state before either stop..
The recorded intent is preserve, supplied by {"kind": "control", "record": "09c6bdfacca2004bfa9ecc19369bbf74310f8a69675be077857ae3d9540406fa"}.
The domain is [{"args": ["3"], "expected": {"return": "HX,true,true,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After start and one append, inspect state before either stop."].

[Original evidence](<receipts/6f61f934953a29d4843103967087a4f239de65a415e26987761c193514f34c08.json>).

<a id="claim-021f0f2d99fd81dec6ef0d4e"></a>
**q4** · supplied deployments · established

The observation is After appender stop call appender stop again, without explicitly stopping the encoder..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "HXF,false,false,[footer, close, stop:true]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6a97dfaf7fd9ff3cd200331732b0ef5990229dc0dbd8da790561e29f5f1e2c20"}.
The domain is [{"args": ["4"], "expected": {"return": "HXF,false,true,[footer, close]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After appender stop call appender stop again, without explicitly stopping the encoder."].

[Original evidence](<receipts/e63c0f83763b8178688dbba563dc4ac2cfa95b9bce13a8bd669b1648f45d4643.json>).

<a id="claim-f962fa38a7271938313414bc"></a>
**q5** · supplied deployments · established

The observation is Make the stream throw `IOException` only when writing event byte `X`. Leave header/footer/close operational. Append once, then call `appender.stop()`..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "c9a456f17236580cf0f1ed2d2ade4d4f5bdda52570c986cf75437702fee79917"}.
The domain is [{"args": ["5"], "expected": {"return": "H,false,true,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Make the stream throw `IOException` only when writing event byte `X`. Leave header/footer/close operational. Append once, then call `appender.stop()`."].

[Original evidence](<receipts/09e62f0d95e4cd007c7214d060edad15919b3ff965d1c8bee4dd40cf78dd9824.json>).

<a id="claim-2c85d29fbb53cdfb560baae5"></a>
**q6** · supplied deployments · established

The observation is Instead have `footerBytes()` throw an unchecked `IllegalStateException` while the encoder and appender are running. Invoke appender stop once..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "397ddae261c67b106849fbdd6748fc7327f0b6ed7b21a33919d01490b1673bf4"}.
The domain is [{"args": ["6"], "expected": {"return": "IllegalStateException|HX,true,true,[footer]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Instead have `footerBytes()` throw an unchecked `IllegalStateException` while the encoder and appender are running. Invoke appender stop once."].

[Original evidence](<receipts/68d64457539dc9da20dd013e8f990b0dd2235e19d64f1e34fcdcf0aa78f6efb8.json>).

<a id="claim-35a31ff82b16bf0a1732403d"></a>
**q7** · supplied deployments · established

The observation is Have the first close() throw IOException without closing the recording stream. A second close would succeed. Call appender.stop() twice, then inspect getOutputStream(), status events and close count..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "HXF,false,false,[footer, close, stop:true]|true,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "98b093c96c5615b71ab9c3776827c929b09d893f5a7fa39a1beab8ed283f4357"}.
The domain is [{"args": ["7"], "expected": {"return": "HXF,false,true,[footer, close]|true,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Have the first close() throw IOException without closing the recording stream. A second close would succeed. Call appender.stop() twice, then inspect getOutputStream(), status events and close count."].

[Original evidence](<receipts/f085561fe6d06521e916ee797bd6af54c5f162569867e5361ed1dd39a129352e.json>).


<a id="entries"></a>
### Public entries

<a id="entry-bde594a531cc7b179755f3bb"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

