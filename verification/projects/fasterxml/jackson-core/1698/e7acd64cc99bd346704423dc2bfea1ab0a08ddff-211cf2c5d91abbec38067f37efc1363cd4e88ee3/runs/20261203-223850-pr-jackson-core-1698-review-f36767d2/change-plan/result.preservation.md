## Preservation review

- Registered checks [7 established](#claim-ecb27e66fb4a1d71eedf5a54).
- Control checks [1 established](#claim-39edc7fc6ef07be803845898).
- Allowed differences [q1](#claim-ecb27e66fb4a1d71eedf5a54), [q2](#claim-288ff71a385b69c9dcd78cde), [q5](#claim-843511531502e88f3c900105), [q5-readings](#claim-af1dd64a6de75834595a394b).
  [q1](#claim-ecb27e66fb4a1d71eedf5a54) applies {"allowedChanges": [{"expectedNew": {"return": "START_ARRAY,JsonParseException(oak)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "22e4edf8952e8b076d15cc761f7f9bd6e08b452afda5bdc5fd7659a3812365a8"}.
  [q2](#claim-288ff71a385b69c9dcd78cde) applies {"allowedChanges": [{"expectedNew": {"return": "START_ARRAY,JsonParseException(kao)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "753adfcd95ddf493dbe5385e647ed877df57e0207c95b8d4db760cb6e65127a0"}.
  [q5](#claim-843511531502e88f3c900105) applies {"allowedChanges": [{"expectedNew": {"return": "START_ARRAY,JsonParseException(oak),getterDelta=1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3c7948bfe95c1af8b5d42fba20c9a8a7ff1c484a38c08947e59d33a1b7804b77"}.
  [q5-readings](#claim-af1dd64a6de75834595a394b) applies {"allowedChanges": [{"expectedNew": {"return": "START_ARRAY,JsonParseException(oak),before=0,after=1,getterDelta=1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "48932200075e9db9ff1792861e7e37e96e97103e842933f5804e34151af9091f"}.
- Established [q1](#claim-ecb27e66fb4a1d71eedf5a54). Read [oak] via DataInput as above.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-ecb27e66fb4a1d71eedf5a54"></a>
**q1** · supplied deployments · established

The observation is Read [oak] via DataInput as above..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "START_ARRAY,JsonParseException(oak)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "22e4edf8952e8b076d15cc761f7f9bd6e08b452afda5bdc5fd7659a3812365a8"}.
The domain is [{"args": ["q1"], "expected": {"return": "START_ARRAY,JsonParseException(ooak)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Read [oak] via DataInput as above."].

[Original evidence](<receipts/126a8a6c4e46cf3217b15324fc6db4823520923b95cb546fba57c84037e96247.json>).

<a id="claim-288ff71a385b69c9dcd78cde"></a>
**q2** · supplied deployments · established

The observation is Reverse only the token spelling to [kao]. Keep its length, brackets, limit, overload and calls fixed..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "START_ARRAY,JsonParseException(kao)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "753adfcd95ddf493dbe5385e647ed877df57e0207c95b8d4db760cb6e65127a0"}.
The domain is [{"args": ["q2"], "expected": {"return": "START_ARRAY,JsonParseException(kkao)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the token spelling to [kao]. Keep its length, brackets, limit, overload and calls fixed."].

[Original evidence](<receipts/d0b2164ad40ae80964277c782697d9427ecae7fe3c64302a7ad4998236333cd5.json>).

<a id="claim-39edc7fc6ef07be803845898"></a>
**q3** · supplied deployments · established

The observation is Read [true] through DataInput, then read it afresh using the two feeds in EW-1 below..
The recorded intent is preserve, supplied by {"kind": "control", "record": "654b5736cc9483723eb7466b4438818931bffb51c4eb782a70d818d0db8b51b2"}.
The domain is [{"args": ["q3"], "expected": {"return": "DataInput=START_ARRAY,VALUE_TRUE,END_ARRAY,null / async=START_ARRAY,NOT_AVAILABLE,VALUE_TRUE,END_ARRAY,null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Read [true] through DataInput, then read it afresh using the two feeds in EW-1 below."].

[Original evidence](<receipts/4f6119225eb1cadc7321683ac21467ef7a6b4e452a22dc6cef82777e81b8e7e9.json>).

<a id="claim-7eb3ff34219bf00255d073d3"></a>
**q4** · supplied deployments · established

The observation is Keep Q1’s document and configuration. Read it first via createParser(new StringReader(doc)), then via createParser(new ByteArrayInputStream(utf8))..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "0dbeb21c9f9fff394ee6a50967224fdd1f81a5d699b2566f0e1a797461785958"}.
The domain is [{"args": ["q4"], "expected": {"return": "Reader=START_ARRAY,JsonParseException(oak) / InputStream=START_ARRAY,JsonParseException(oak)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep Q1’s document and configuration. Read it first via createParser(new StringReader(doc)), then via createParser(new ByteArrayInputStream(utf8))."].

[Original evidence](<receipts/6ab20a5fa1d311e92291d115de1db1a932461d17dea964639d726f0d492d1f2f.json>).

<a id="claim-843511531502e88f3c900105"></a>
**q5** · supplied deployments · established

The observation is Repeat Q1 with a caller-owned ErrorReportConfiguration subclass constructed with super(256, 500). Its getter increments a counter then returns super.getMaxErrorTokenLength(). Take the counter delta around the second nextToken() only..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "START_ARRAY,JsonParseException(oak),getterDelta=1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3c7948bfe95c1af8b5d42fba20c9a8a7ff1c484a38c08947e59d33a1b7804b77"}.
The domain is [{"args": ["q5"], "expected": {"return": "START_ARRAY,JsonParseException(ooak),getterDelta=0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat Q1 with a caller-owned ErrorReportConfiguration subclass constructed with super(256, 500). Its getter increments a counter then returns super.getMaxErrorTokenLength(). Take the counter delta around the second nextToken() only."].

[Original evidence](<receipts/0bcd82eafdd501bc203fbd6c7c4b8c020979fda9a1271f786d42b671de83c640.json>).

<a id="claim-0cb0d911dd75fbf25681f13a"></a>
**q6** · supplied deployments · established

The observation is Read the valid root literal true through DataInput, ending immediately after e. Compare a fresh DataInput over the same bytes plus one ASCII space..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "e88c17921d510ea8bcb6ef8ce2b4863e50aa880ded757fc731d61bd7587b9f9a"}.
The domain is [{"args": ["q6"], "expected": {"return": "true=EOFException@nextToken1 / true+space=VALUE_TRUE,null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Read the valid root literal true through DataInput, ending immediately after e. Compare a fresh DataInput over the same bytes plus one ASCII space."].

[Original evidence](<receipts/46eeb24ab0afc105d3514aed3844be8adf0bbdc5f55bc8df0cce195f669bd220.json>).

<a id="claim-547d7821f03a90707465da11"></a>
**q7** · supplied deployments · established

The observation is Use EW-1’s nonblocking byte-array parser with UTF-8 [trué] (U+00E9). Feed the whole array once and call endOfInput(). Compare a fresh StringReader over the same text..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "395360a4856796b0ed61def60ca894ce68be14304cdebacd967af9efb5d7a4e6"}.
The domain is [{"args": ["q7"], "expected": {"return": "async=START_ARRAY,JsonParseException(U+0074 U+0072 U+0075 U+FFC3 U+FFA9) / Reader=START_ARRAY,JsonParseException(U+0074 U+0072 U+0075 U+00E9)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use EW-1’s nonblocking byte-array parser with UTF-8 [trué] (U+00E9). Feed the whole array once and call endOfInput(). Compare a fresh StringReader over the same text."].

[Original evidence](<receipts/8d627585af813effc580d4b8a872aff0be5af93e9229bb547b32c31495259dcd.json>).

<a id="claim-af1dd64a6de75834595a394b"></a>
**q5-readings** · supplied deployments · established

The observation is Repeat Q5 in a fresh JVM and record the two caller-owned counter values around the second nextToken() on [oak]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "START_ARRAY,JsonParseException(oak),before=0,after=1,getterDelta=1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "48932200075e9db9ff1792861e7e37e96e97103e842933f5804e34151af9091f"}.
The domain is [{"args": ["q5-readings"], "expected": {"return": "START_ARRAY,JsonParseException(ooak),before=0,after=0,getterDelta=0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat Q5 in a fresh JVM and record the two caller-owned counter values around the second nextToken() on [oak]."].

[Original evidence](<receipts/ec34ad36119ec937b06f2c86b777465bdb318cad2cbf93de886ad750a262c76e.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b8fa3411b6ffd7aeaa255676"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

