## Preservation review

- Registered checks [4 established](#claim-bebbc63705259d935df9e609).
- Control checks [1 established](#claim-2f0827b0fca7f939e976bb19).
- Allowed differences [q1](#claim-bebbc63705259d935df9e609), [q2](#claim-30f68ec3e2b97e9f7ff1f107), [q4](#claim-f3be42aa04791ca5186f5f54), [q5](#claim-841676f1da1dcf975881d5c0).
  [q1](#claim-bebbc63705259d935df9e609) applies {"allowedChanges": [{"expectedNew": {"return": "[\"A\",\"A\",\"B\"]|[A, B]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "00057b3ef59a90fed10759e75e816e1b6a2035fbc02c88f71c5fd4d87cecc4f8"}.
  [q2](#claim-30f68ec3e2b97e9f7ff1f107) applies {"allowedChanges": [{"expectedNew": {"return": "[\"B\",\"A\",\"A\"]|[B, A]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ee51897f1e137eb6573c4ed4fe5bc8c1e67b98a660f0a86104ae67219baabe49"}.
  [q4](#claim-f3be42aa04791ca5186f5f54) applies {"allowedChanges": [{"expectedNew": {"return": "[{\"first\":\"A\",\"second\":\"A\"},{\"first\":\"A\",\"second\":\"A\"}]|[A:first, A:second]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b25d2fce50a8bf828ef4a5c1fca754e4533fe27664432748dc6887ad8692083d"}.
  [q5](#claim-841676f1da1dcf975881d5c0) applies {"allowedChanges": [{"expectedNew": {"return": "{\"stamp\":\"00:00\"}|{\"stamp\":\"00:00\"}"}, "input": 0}]}. Source {"kind": "selected claim", "record": "49493f7d1716bdb1ab9bbcfa139866ec6c2c6c2230301600cff8f0a55d440654"}.
- Established [q1](#claim-bebbc63705259d935df9e609). Serialize a list wrapping [A,A,B] with writeValueAsString.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-bebbc63705259d935df9e609"></a>
**q1** · supplied deployments · established

The observation is Serialize a list wrapping [A,A,B] with writeValueAsString..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[\"A\",\"A\",\"B\"]|[A, B]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "00057b3ef59a90fed10759e75e816e1b6a2035fbc02c88f71c5fd4d87cecc4f8"}.
The domain is [{"args": ["1"], "expected": {"return": "[\"A\",\"A\",\"B\"]|[A, A, B]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Serialize a list wrapping [A,A,B] with writeValueAsString."].

[Original evidence](<receipts/d21a351507f64d34d5059f5c4821a20ce82c5dbf3f7963298d660c7cb5b69cfb.json>).

<a id="claim-30f68ec3e2b97e9f7ff1f107"></a>
**q2** · supplied deployments · established

The observation is Reverse only the list to [B,A,A]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[\"B\",\"A\",\"A\"]|[B, A]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ee51897f1e137eb6573c4ed4fe5bc8c1e67b98a660f0a86104ae67219baabe49"}.
The domain is [{"args": ["2"], "expected": {"return": "[\"B\",\"A\",\"A\"]|[B, A, A]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the list to [B,A,A]."].

[Original evidence](<receipts/743a3a64c6ca0be4fe465c9daa53ad3a9be0f5f5db2dd0468cffb2e6f0941916.json>).

<a id="claim-2f0827b0fca7f939e976bb19"></a>
**q3** · supplied deployments · established

The observation is Wrap [null,A,null] as three non-null Input instances..
The recorded intent is preserve, supplied by {"kind": "control", "record": "934507745ec70f5c7d0b3cb2ad18fc999c38d09d8db99504e7bcf293f29ed1c3"}.
The domain is [{"args": ["3"], "expected": {"return": "[null,\"A\",null]|[A]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Wrap [null,A,null] as three non-null Input instances."].

[Original evidence](<receipts/d95efc5ace53c4521ab9df61eee1109dd3ec331725d3c0e7539dc4aad01033fb.json>).

<a id="claim-f3be42aa04791ca5186f5f54"></a>
**q4** · supplied deployments · established

The observation is Use the same counting A serializer for two named Input properties first and second on two successive beans, explicitly ordering the properties first,second..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[{\"first\":\"A\",\"second\":\"A\"},{\"first\":\"A\",\"second\":\"A\"}]|[A:first, A:second]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b25d2fce50a8bf828ef4a5c1fca754e4533fe27664432748dc6887ad8692083d"}.
The domain is [{"args": ["4"], "expected": {"return": "[{\"first\":\"A\",\"second\":\"A\"},{\"first\":\"A\",\"second\":\"A\"}]|[A:first, A:second, A:first, A:second]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the same counting A serializer for two named Input properties first and second on two successive beans, explicitly ordering the properties first,second."].

[Original evidence](<receipts/93d943b4b0b73034dd76049b2e7b44320704ea9fe52ec0cb71be8f6cdae15883.json>).

<a id="claim-841676f1da1dcf975881d5c0"></a>
**q5** · supplied deployments · established

The observation is On one mapper, write the Unix epoch via a Date-to-Object converter on a Date property patterned HH:mm. Use a UTC ObjectWriter then a GMT+02:00 ObjectWriter, inspecting the same property in order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "{\"stamp\":\"00:00\"}|{\"stamp\":\"00:00\"}"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "49493f7d1716bdb1ab9bbcfa139866ec6c2c6c2230301600cff8f0a55d440654"}.
The domain is [{"args": ["5"], "expected": {"return": "{\"stamp\":\"00:00\"}|{\"stamp\":\"02:00\"}"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On one mapper, write the Unix epoch via a Date-to-Object converter on a Date property patterned HH:mm. Use a UTC ObjectWriter then a GMT+02:00 ObjectWriter, inspecting the same property in order."].

[Original evidence](<receipts/34f872ddd4719da043b773164c8111f9b71c7d077cca90ac1fa9498bd6c2c8c8.json>).


<a id="entries"></a>
### Public entries

<a id="entry-9f8c28ed09cdf6354c43bc0e"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

