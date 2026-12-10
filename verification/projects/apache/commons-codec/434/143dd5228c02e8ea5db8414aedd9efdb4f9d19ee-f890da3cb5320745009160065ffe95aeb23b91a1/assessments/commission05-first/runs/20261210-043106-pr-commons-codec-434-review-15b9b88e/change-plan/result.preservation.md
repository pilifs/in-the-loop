## Preservation review

- Registered checks [8 established](#claim-c4db834aa0066359656906db).
- Control checks [2 established](#claim-c8c7bdd16756a8baaf7393bf).
- Allowed differences [B16.1](#claim-c4db834aa0066359656906db), [B16.2](#claim-234a61d6eb569a6cded935db), [B16.4](#claim-43f1a16fad985b02f284b43c), [B16.5](#claim-2b8f841d9f13f5fc0d6e55e5), [B16.6](#claim-2633783f47527477d3d9eb7f), [B16.8](#claim-119ad98fb5859b34068476c7), [B16.9](#claim-af270bd97d761764046cc1f3).
  [B16.1](#claim-c4db834aa0066359656906db) applies {"allowedChanges": [{"expectedNew": {"return": "1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a3a941fd3f8fcf4715dc612e22182fcfc8cf7b4e866b7e5521658c09015edda0"}.
  [B16.2](#claim-234a61d6eb569a6cded935db) applies {"allowedChanges": [{"expectedNew": {"return": "16"}, "input": 0}]}. Source {"kind": "selected claim", "record": "cec8df8b8b235cc0fb071c773bb0d3b4b1ddb56ffb06bf52a3fdf6eb9a7a6cd0"}.
  [B16.4](#claim-43f1a16fad985b02f284b43c) applies {"allowedChanges": [{"expectedNew": {"return": "256/0/0/3f8ee17a28eaf6adc917f223df0517cafb7207055a979d1f04c0f96f0f00d70a"}, "input": 0}]}. Source {"kind": "selected claim", "record": "924245c3a1c29f79f569dbc7313c8b846d958436404c7078e186af5e594eb0a0"}.
  [B16.5](#claim-2b8f841d9f13f5fc0d6e55e5) applies {"allowedChanges": [{"expectedNew": {"return": "true,true,false,false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3ba175ec40e687a0c29fdf8a062e756e1e25fe70f89448bf0aefb02df3bac104"}.
  [B16.6](#claim-2633783f47527477d3d9eb7f) applies {"allowedChanges": [{"expectedNew": {"return": "af/175"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a331b62842e806b819cd6ecf22303e89a47d3bd4afa25c65f253143bae16ac6a"}.
  [B16.8](#claim-119ad98fb5859b34068476c7) applies {"allowedChanges": [{"expectedNew": {"return": "IAE/1,IAE/1,IAE/1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e9de409bc8c15cd626e2a13e60f8aba5eef92e2bafce3963a7248c0ff720d9f3"}.
  [B16.9](#claim-af270bd97d761764046cc1f3) applies {"allowedChanges": [{"expectedNew": {"return": "FF/255"}, "input": 0}]}. Source {"kind": "selected claim", "record": "33b6e9d70003912c2e8565aafc81d181b6b5f19eb914b8c013685a5ec8281c84"}.
- Established [B16.1](#claim-c4db834aa0066359656906db). Base16.builder().setEncodeTable(T).get().decode(ASCII("10")), one returned byte.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-c4db834aa0066359656906db"></a>
**B16.1** · supplied deployments · established

The observation is Base16.builder().setEncodeTable(T).get().decode(ASCII("10")), one returned byte..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a3a941fd3f8fcf4715dc612e22182fcfc8cf7b4e866b7e5521658c09015edda0"}.
The domain is [{"args": ["configured-wire", "10"], "expected": {"return": "16"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Base16.builder().setEncodeTable(T).get().decode(ASCII(\"10\")), one returned byte."].

[Original evidence](<receipts/fd5bce62b4d8b24d3f7308f7342c6109b5da634a266ebe6efc84248782eb99ee.json>).

<a id="claim-234a61d6eb569a6cded935db"></a>
**B16.2** · supplied deployments · established

The observation is Repeat B16.1 with exactly the wire pair order changed to ASCII("01")..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "16"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "cec8df8b8b235cc0fb071c773bb0d3b4b1ddb56ffb06bf52a3fdf6eb9a7a6cd0"}.
The domain is [{"args": ["configured-wire", "01"], "expected": {"return": "1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat B16.1 with exactly the wire pair order changed to ASCII(\"01\")."].

[Original evidence](<receipts/01f403023bea0ab243cdc18af15dd9c53cda5c1d6e341f00a7efa3787b7abeea.json>).

<a id="claim-c8c7bdd16756a8baaf7393bf"></a>
**B16.3** · supplied deployments · established

The observation is new Base16().encodeToString(single byte 47), then decode the independent String literal 2F on that codec..
The recorded intent is preserve, supplied by {"kind": "control", "record": "5c29bd5df89db9d043ee221df27a5a4bada0aacb4d0e476cb70a32dda7f8ab2b"}.
The domain is [{"args": ["default-uppercase"], "expected": {"return": "2F/47"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "new Base16().encodeToString(single byte 47), then decode the independent String literal 2F on that codec."].

[Original evidence](<receipts/0515dc2b6b7a757f9f676daef438e476426d870bad5eb1bc690fcaaf86946723.json>).

<a id="claim-43f1a16fad985b02f284b43c"></a>
**B16.4** · supplied deployments · established

The observation is All integers u from 0 through 255 inclusive, ascending. Encode one source byte u. Independently construct the pair T[u/16], T[u%16] (integer division) and decode it..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "256/0/0/3f8ee17a28eaf6adc917f223df0517cafb7207055a979d1f04c0f96f0f00d70a"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "924245c3a1c29f79f569dbc7313c8b846d958436404c7078e186af5e594eb0a0"}.
The domain is [{"args": ["ordered-pairs"], "expected": {"return": "144/52/60/59b8a82437ddec57cd7c3c2632e7f3ce443af60b04c96be50c5ae68a3a9754be"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "All integers u from 0 through 255 inclusive, ascending. Encode one source byte u. Independently construct the pair T[u/16], T[u%16] (integer division) and decode it."].

[Original evidence](<receipts/72221d791ff1ed547f5f18af70f80210d1d61ebf220d27b4adeee26d396899a3.json>).

<a id="claim-2b8f841d9f13f5fc0d6e55e5"></a>
**B16.5** · supplied deployments · established

The observation is Call isInAlphabet(byte) for unsigned values 255, 254, ASCII F, 239 in that order on a fresh codec configured with T..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,true,false,false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3ba175ec40e687a0c29fdf8a062e756e1e25fe70f89448bf0aefb02df3bac104"}.
The domain is [{"args": ["alphabet-membership"], "expected": {"return": "false,false,true,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call isInAlphabet(byte) for unsigned values 255, 254, ASCII F, 239 in that order on a fresh codec configured with T."].

[Original evidence](<receipts/67d3cc9ac46aa260d0b5b741020532c6ee2aba8663827bb179f4855eb27d9614.json>).

<a id="claim-2633783f47527477d3d9eb7f"></a>
**B16.6** · supplied deployments · established

The observation is Fresh Base16.builder().setLowerCase(true).get().encodeToString(one byte 175), then decode the independent String literal af..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "af/175"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a331b62842e806b819cd6ecf22303e89a47d3bd4afa25c65f253143bae16ac6a"}.
The domain is [{"args": ["lowercase-shortcut"], "expected": {"return": "af/IAE"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Fresh Base16.builder().setLowerCase(true).get().encodeToString(one byte 175), then decode the independent String literal af."].

[Original evidence](<receipts/2cc0078c859e8ec763ce59031fcae819ea7ff383dd728ad24a57abb988f64f06.json>).

<a id="claim-72672456650fbd6ccfe8f671"></a>
**B16.7** · supplied deployments · established

The observation is Install ASCII 0123456789abcdef with setEncodeTable, build, encodeToString(one byte 175) and separately decode literal af..
The recorded intent is preserve, supplied by {"kind": "control", "record": "2dc4694a1312e4cdb4066629326f526539211db1962b88d0ca58c00c5ac306a0"}.
The domain is [{"args": ["explicit-lowercase"], "expected": {"return": "af/175"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Install ASCII 0123456789abcdef with setEncodeTable, build, encodeToString(one byte 175) and separately decode literal af."].

[Original evidence](<receipts/2fa25156b108ed67558a12af586de543f81b6569f5c4ccd4682f8da689dc6f55.json>).

<a id="claim-119ad98fb5859b34068476c7"></a>
**B16.8** · supplied deployments · established

The observation is From a fresh builder configured with T on each trial, install in order of trials: the 15-entry prefix of T, T with ASCII F appended, or T with its last entry replaced by T[14]. After return or IllegalArgumentException, call get().decode(ASCII("10"))..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IAE/1,IAE/1,IAE/1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e9de409bc8c15cd626e2a13e60f8aba5eef92e2bafce3963a7248c0ff720d9f3"}.
The domain is [{"args": ["invalid-replacements"], "expected": {"return": "accepted/16,accepted/16,accepted/16"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "From a fresh builder configured with T on each trial, install in order of trials: the 15-entry prefix of T, T with ASCII F appended, or T with its last entry replaced by T[14]. After return or IllegalArgumentException, call get().decode(ASCII(\"10\"))."].

[Original evidence](<receipts/6bfee16096bcabb6bee79b8ab5d921e823c0dca1080d7ebd3dbfd470680e49d0.json>).

<a id="claim-af270bd97d761764046cc1f3"></a>
**B16.9** · supplied deployments · established

The observation is On a builder with T installed, call setEncodeTable((byte[]) null), then get(), encodeToString(one byte 255) and decode literal FF if get succeeds..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "FF/255"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "33b6e9d70003912c2e8565aafc81d181b6b5f19eb914b8c013685a5ec8281c84"}.
The domain is [{"args": ["null-reset"], "expected": {"return": "get/NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a builder with T installed, call setEncodeTable((byte[]) null), then get(), encodeToString(one byte 255) and decode literal FF if get succeeds."].

[Original evidence](<receipts/db0beff4a573a6795d4f52ea4662128b9821e68bbbe9462b18566e53f8a773ac.json>).

<a id="claim-cd484557a21bc91d2427cd02"></a>
**B16.10** · supplied deployments · established

The observation is Call encodeToString first on one byte 238 and then on one byte 255. Record both strings as Unicode code points, then decode the second String..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "f7a426cb59ee854d8b95a03804ca1da4426036bd3da096a4c435f22276baad73"}.
The domain is [{"args": ["binary-text"], "expected": {"return": "65533,65533/65533,65533/IAE"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call encodeToString first on one byte 238 and then on one byte 255. Record both strings as Unicode code points, then decode the second String."].

[Original evidence](<receipts/0bd3b26bbf8a064a0423a6aea8caaf4ae8e08340de880b1d6be1557b4310802b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-67db826d36e50b410d595369"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

