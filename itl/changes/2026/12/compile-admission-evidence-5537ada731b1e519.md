# Compile reservation evidence and worker limits together

Prepare a reusable resource gate from ordered claims, memory probes and bounded overlaps. Reproduce worker and capacity receipts and check both simulations against scalar replay.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [occupancy.rs](../../../../engine/examples/occupancy.rs)
- [admissions.rs](../../../../engine/src/resources/admissions.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [occupancy.py](../../../../llm-dlc/tools/loop_review/occupancy.py)
- [reservations.py](../../../../llm-dlc/tools/loop_review/reservations.py)
- [test_loop_reservations.py](../../../../llm-dlc/tools/test_loop_reservations.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "20a3b339ffcec9ce3b74902a1aa4b981c511c76dc66ace7cfb7d0897b325ecef",
    "engine/examples/occupancy.rs": "3d84fd8dfc4147573a79cfc6fa2251b4b94e4adcac9b4495b53e540bec5713ca",
    "engine/src/resources/admissions.rs": "e59707e8dc0f896bc29fa0cb2b6457aab26a3c603db9434110d3702506c40fd1",
    "lib/tests/event_engine.rs": "0d8029dc0388068b6885e39db34d3b2d12662cda95ba6b0469adfc7847680c54",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "c1726d367ef88946c7702d49336f5b8a59ae88f1f3ea2fb9c31878a24cadd207",
    "llm-dlc/tools/loop_review/occupancy.py": "59bb7ad5db89a4d232a7f86eeb595a967811101e433c91dc6321580f136780fb",
    "llm-dlc/tools/loop_review/reservations.py": "c11f272026042fde0d28f405a1c9a3e80327b814e5eebbdf228b0eeac567f66e",
    "llm-dlc/tools/test_loop_reservations.py": "f613686b87d44d1ee812b97d5e986593b784377d5a9a6283699268ef1dc85912"
  },
  "id": "compile-admission-evidence",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Prepare a reusable resource gate from ordered claims, memory probes and bounded overlaps. Reproduce worker and capacity receipts and check both simulations against scalar replay.",
  "title": "Compile reservation evidence and worker limits together"
}
```
