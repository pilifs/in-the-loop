## Preservation review

- Registered checks [4 established](#claim-9972055fa69942f090f0f480).
- Control checks [1 established](#claim-443a9fb21cce88ea42d9daca).
- Allowed differences [q1](#claim-9972055fa69942f090f0f480), [q2](#claim-1257c7efbd59c1a8896bdb45), [q4](#claim-91bbdabb373739654f2bc511).
  [q1](#claim-9972055fa69942f090f0f480) applies {"allowedChanges": [{"expectedNew": {"return": "[\"s\",\"t\"]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f50937879c085abf1faa5692d6df7f7899b687b56d68f4b39f46929c7a299f66"}.
  [q2](#claim-1257c7efbd59c1a8896bdb45) applies {"allowedChanges": [{"expectedNew": {"return": "[\"t\",\"s\"]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4d11578e60d42bc0f9197f78ddea0666aba90dcadb62f7a7a921374f5261715c"}.
  [q4](#claim-91bbdabb373739654f2bc511) applies {"allowedChanges": [{"expectedNew": {"return": "1,2"}, "input": 0}]}. Source {"kind": "selected claim", "record": "8c8d96a1477d392b3f551235860e0af5a8f95cd11321b6692ea6c910dbbccb7e"}.
- Established [q1](#claim-9972055fa69942f090f0f480). Serialize the list in the order [String(s), StringBuilder(t)].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-9972055fa69942f090f0f480"></a>
**q1** · supplied deployments · established

The observation is Serialize the list in the order [String(s), StringBuilder(t)]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[\"s\",\"t\"]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f50937879c085abf1faa5692d6df7f7899b687b56d68f4b39f46929c7a299f66"}.
The domain is [{"args": ["1"], "expected": {"return": "[{},{}]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Serialize the list in the order [String(s), StringBuilder(t)]."].

[Original evidence](<receipts/bbe43314bd5b2e359fbfdb24a3bfed87aa100dac3012b82263d684b55ec748fb.json>).

<a id="claim-1257c7efbd59c1a8896bdb45"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two list elements..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[\"t\",\"s\"]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4d11578e60d42bc0f9197f78ddea0666aba90dcadb62f7a7a921374f5261715c"}.
The domain is [{"args": ["2"], "expected": {"return": "[{},{}]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two list elements."].

[Original evidence](<receipts/c883d8beee54b8507f2b6745266b3d55dfda5ec1100d76eb9c2272bfe03520a1.json>).

<a id="claim-443a9fb21cce88ea42d9daca"></a>
**q3** · supplied deployments · established

The observation is Keep the original values and give toJson the explicit type List<CharSequence>..
The recorded intent is preserve, supplied by {"kind": "control", "record": "49d359d04b846c19081fed3837325438674592af93022d87a9f6a23e942a9913"}.
The domain is [{"args": ["3"], "expected": {"return": "[\"s\",\"t\"]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the original values and give toJson the explicit type List<CharSequence>."].

[Original evidence](<receipts/12f66df58b014655e3d60ae6853592678aa6dfdfbad931967c3df627f11bfe18.json>).

<a id="claim-91bbdabb373739654f2bc511"></a>
**q4** · supplied deployments · established

The observation is Pass a map with a single key `k` and a subclass instance with numeric fields base=1, extra=2; declare its type as Map<String, ? extends Base>. Parse the value at k and read the named extra member..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,2"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8c8d96a1477d392b3f551235860e0af5a8f95cd11321b6692ea6c910dbbccb7e"}.
The domain is [{"args": ["4"], "expected": {"return": "1,null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass a map with a single key `k` and a subclass instance with numeric fields base=1, extra=2; declare its type as Map<String, ? extends Base>. Parse the value at k and read the named extra member."].

[Original evidence](<receipts/0a76e14c04b0b0ebc77d206adb6bdc689fe269be6af38e7eebb9ea494680e7c2.json>).

<a id="claim-11f4fdba8f97956f7b4bf498"></a>
**q5** · supplied deployments · established

The observation is Register an exact TypeAdapter<Base> writing the string `custom`; serialize the same Sub value through List<Base> and List<? extends Base>..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "f4f4071defad3af6776dc29fa8fc86d6cbb421098cc98681fd3d662ffd63f8a0"}.
The domain is [{"args": ["5"], "expected": {"return": "\"custom\",true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Register an exact TypeAdapter<Base> writing the string `custom`; serialize the same Sub value through List<Base> and List<? extends Base>."].

[Original evidence](<receipts/9df01a5a81dda9dccaf439eaef487bf9fdc0c7418608a7502843753186958e1b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-0267fc878e2fe0d83cc6b4ee"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

