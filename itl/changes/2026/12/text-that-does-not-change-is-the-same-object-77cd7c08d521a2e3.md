# The interpreter gives back the same String where the JVM does

String.replace, strip, toUpperCase, repeat and valueOf give back the String that they were called on where nothing changes, and the interpreter made a new one. A true counterexample that rests on such an identity was not confirmed. Three of 199,830 claims about random methods showed it in official jobs.

- [natives.rs](../../../../lib/src/interp/natives.rs)
- [Texts.java](../../../../lib/tests/conformance/Texts.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/interp/natives.rs": "3fe202621cd95ccdcb436f4f191df5fd6345dde3da6974a163e3f2298cf53f3c",
    "lib/tests/conformance/Texts.java": "9dd35115b646ea7f8af821cbac48fe7cb3f8e6460c69c69dbbbd1ff02f80e3f6"
  },
  "id": "text-that-does-not-change-is-the-same-object",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "String.replace, strip, toUpperCase, repeat and valueOf give back the String that they were called on where nothing changes, and the interpreter made a new one. A true counterexample that rests on such an identity was not confirmed. Three of 199,830 claims about random methods showed it in official jobs.",
  "title": "The interpreter gives back the same String where the JVM does"
}
```
