# Compare worker and joint resource limits on one verified history

Offline reviews, batch comparisons and streamed resource observations

- [resources.rs](../../../../engine/src/resources.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [capacity.md](../../../../llm-dlc/tools/loop_review/capacity.md)
- [reservations.py](../../../../llm-dlc/tools/loop_review/reservations.py)
- [test_loop_reservations.py](../../../../llm-dlc/tools/test_loop_reservations.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/src/resources.rs": "0f06dab10f3febe3591c271726084cf6e9be04422b6d98f6cdded6935200b081",
    "lib/tests/event_engine.rs": "d514ac4140755cfef68e28fc248f073f51cf0bd4b45458d5be4872c7eeba068a",
    "llm-dlc/tools/loop_review/capacity.md": "4f545772e974dd605f9f5dd7171bf893010a9df163cc8ef487a0af1abeb878db",
    "llm-dlc/tools/loop_review/reservations.py": "52078c245226ed6a5a32e35fda35574d158968d48da0777e4e573126fefd319c",
    "llm-dlc/tools/test_loop_reservations.py": "a3cfa904537a1404fd3c1e7d8352a786a5c7d0ab9a623910daba86a47728bae4"
  },
  "id": "reservation-sweep",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Offline reviews, batch comparisons and streamed resource observations",
  "title": "Compare worker and joint resource limits on one verified history"
}
```
