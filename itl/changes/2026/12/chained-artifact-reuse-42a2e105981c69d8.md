# Let a matched file restore the inputs to another decision

The engine checks each proposed match against all earlier evidence and rejects circular reuse. The Python reader independently checks the restored inputs and replays older selection rules. Scoped disclosures follow the nested sources.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl_share.py](../../../../engine/python/itl_share.py)
- [forks.rs](../../../../engine/src/dependencies/forks.rs)
- [consequences.rs](../../../../engine/tests/consequences.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/python/check_queries.py": "77976c9388875d4c0964fe65a0b7bbea2b043e2a8cee6dcdb8543ba60b6615a4",
    "engine/python/itl_share.py": "c191cdf8bba898335d723f938fe4a0c539da63bfbe3ff98e13ef381ca24b9a3c",
    "engine/src/dependencies/forks.rs": "0c9e6514d551351bd0bd4703e895f91cab8095feac61b4a712a51591e76ac9b4",
    "engine/tests/consequences.rs": "bf6a17dc2dba65bb857ddc7551afc8c14a8e2cc6d207a239e44665a60ecb9bc0"
  },
  "id": "chained-artifact-reuse",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The engine checks each proposed match against all earlier evidence and rejects circular reuse. The Python reader independently checks the restored inputs and replays older selection rules. Scoped disclosures follow the nested sources.",
  "title": "Let a matched file restore the inputs to another decision"
}
```
