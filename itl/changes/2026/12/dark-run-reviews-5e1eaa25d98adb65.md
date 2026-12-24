# Request reviews in the dark run, and settle them when they land

The dark run makes the requests for reviews with the older side's own rule, from the files of the main line, and gives them the same names. It says which request a landed review answers, and whether the case was still the one that was asked about. A request that the inputs don't allow is an answer with a reason. A failed read or a mistake in a rule stops the pass before anything is recorded for that landing.

- [dark.py](../../../../factory/commands/dark.py)
- [review_inputs.py](../../../../factory/rules/review_inputs.py)
- [dark_box.py](../../../../factory/services/dark_box.py)
- [dark_run.py](../../../../factory/services/dark_run.py)
- [test_dark_run.py](../../../../factory/test_dark_run.py)
- [test_review_inputs.py](../../../../factory/test_review_inputs.py)
- [writer_reviews.py](../../../../llm-dlc/tools/writer_reviews.py)
- [component.py](../../../../replays/requests/component.py)

```json
{
  "evidence": {
    "factory/commands/dark.py": "18fffc5edae27bfe24fac181b78ed46f969da56bea3f5a1e4b6aa13ff7407b56",
    "factory/rules/review_inputs.py": "c021c066955ad84427879cee139430d74440adc4476090074d1a993a672f8b4f",
    "factory/services/dark_box.py": "d59a39368441159bf82d0cfdb14f5fe29004ffaa05c6f37415317d04e7ea92b6",
    "factory/services/dark_run.py": "979b615978f2aff4fc8b462fe1803498cda7d2f8c8a955556742f9df1c2b9ca4",
    "factory/test_dark_run.py": "fbab847f377b6cc4b85a21e3846d7634afa58f9e0253726b813fea6566775e75",
    "factory/test_review_inputs.py": "08a8d9fd40e6fe27689efeaff5f4e4e988ef08b6f394b775da88d524192107ec",
    "llm-dlc/tools/writer_reviews.py": "19c724e833b2fc97c19147a0ee5f16033f13bbe7591aae4b21f5ff5144ca4323",
    "replays/requests/component.py": "077cda30234cbd9dc7108e08a1f8588adf9e9b53d71aeb3f029c01821f06ac05"
  },
  "id": "dark-run-reviews",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The dark run makes the requests for reviews with the older side's own rule, from the files of the main line, and gives them the same names. It says which request a landed review answers, and whether the case was still the one that was asked about. A request that the inputs don't allow is an answer with a reason. A failed read or a mistake in a rule stops the pass before anything is recorded for that landing.",
  "title": "Request reviews in the dark run, and settle them when they land"
}
```
