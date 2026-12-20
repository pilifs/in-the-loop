# Read each evidence row of a support question once

A support question's selection (itl_support.py) decoded every evidence row twice, once in the requirements watch and once by ID, asked the watch for a whole answer to read four lists, and deep-copied every citation. The watch now hands each met row to a visitor (Requirements.observing) and gives its lists alone (statuses); a citation of scalars is copied shallowly. Same bytes on 234 catalog commands; 6 to 11% less of the question. Two tests extended, none added.

- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [itl_support.py](../../../../engine/python/itl_support.py)
- [test_inference.py](../../../../engine/python/test_inference.py)
- [test_support.py](../../../../engine/python/test_support.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/python/itl_inference.py": "b656a68d13767ea1235ade5b905830e1a3f3c721dea9067f1254f8b1ddd0bba2",
    "engine/python/itl_support.py": "cbe31be64fd14e3a921f0d53aef8098fa9fa29305f1049d0effb177036d4904c",
    "engine/python/test_inference.py": "adb4e2df371cf280240f55bae0b08d08e288d1cf18cf7d71803b4d085baa30fd",
    "engine/python/test_support.py": "3f54a3445d5bbd7f75e90c1516406a3cf46c815765550e16c3075d0f71b8b80f",
    "llm-dlc/loops/events-review-refactor-results.md": "63c14a469e54e4b1467e5be550134c6af54c9a24057918d79d6202b2e9ce1998"
  },
  "id": "support-question-one-decode",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A support question's selection (itl_support.py) decoded every evidence row twice, once in the requirements watch and once by ID, asked the watch for a whole answer to read four lists, and deep-copied every citation. The watch now hands each met row to a visitor (Requirements.observing) and gives its lists alone (statuses); a citation of scalars is copied shallowly. Same bytes on 234 catalog commands; 6 to 11% less of the question. Two tests extended, none added.",
  "title": "Read each evidence row of a support question once"
}
```
