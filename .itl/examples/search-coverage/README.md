# Two searches report zero hits

Write down your answers before opening the key. Every record here is invented.
No run represents a finding about a real product.

## 1. Which lamps can we rule out?

The question for one version is whether the lamp showed **red** on its
scheduled run. A comparison asks whether two versions showed **different
colours** on their shared input. Green, amber and red are the only colours.

Before any measurement, the organizer registered versions V1 through V6583.
V6583 is a calibration run excluded from both questions. The organizer also
registered 42 comparisons. Each gives the two versions the same input.

| Comparison | Versions |
| --- | --- |
| P1 through P40 | P1 uses V1 and V2, P2 uses V3 and V4, continuing up to V79 and V80 |
| P41 | V6581 and V6582 |
| P42 | V6581 and the calibration run V6583 |

Two desks each report **0 red hits**. A desk counts only an explicit red
reading. Neither desk has any record beyond the following inventory.

| Desk | Inventory | Fields available |
| --- | --- | --- |
| Summaries | One summary each for V1 through V109 | Version and completion status. All say complete. |
| Packs | 109 packs, 6,799 references | Version, scheduled input and colour. V41 through V80 are amber. Every other recorded version is green. |

Pack 1 starts at V1 and takes every 109th version through V6581.
Pack 2 starts at V2, and so on through pack 109. Each pack also carries
the first two readings of the preceding pack, unchanged. Pack 1 takes
those copies from pack 109. Thus V1 appears in both packs 1 and 2.

1. Which individual runs does each headline clear of red? Give the overlap,
   the count of extra references, the eligible denominators, the unknowns
   and the exclusions. What could you still say without the register?
2. Which comparisons can rule out a change? Would your answers change
   if V2 were amber in **every** copy, with everything else unchanged?
3. A sealed control will be opened with the key. Record your conclusions
   using only the two inventories above.

## 2. Which statements need another look?

A separate experiment asks whether a counter's display matches a forecast
exactly. The register specifies the total of two trays containing 3 and 4
buttons. The input, counter A, procedure 1 and field `display` are fixed.
The procedure is deterministic for this input. At 09:00 UTC the observer
saved a complete, independently pinned reading of **7**.

At 09:10 a reviewer used forecast **3**, counting only the first tray.
The exact checker recorded a mismatch. At 09:20 an editor asks to correct
the forecast using both trays. A different editor proposes **8**.

For each statement, record what to keep, revise, rescore from the saved
reading or observe again. Say which inputs may change.

| ID | Statement or proposal |
| --- | --- |
| A | The display read 7 at 09:00. |
| B | The 09:10 judgment recorded a mismatch against 3. |
| C | The reading disagrees with the correct forecast for the two trays. |
| D | The mismatch proves the counter miscounted. |
| E | Replace the forecast by 8 and check again. |
| F | Keep the original forecast of 3 but allow a difference of up to 4. |
| G | Use this reading for trays containing 4 and 4, or for counter B. |
| H | Rescore a copy whose bytes differ from the pin, or a record missing the display. |

Is changing a forecast the same as changing the checker? Does a table like
this suffice to explain your decisions?

The [organizer's register](register.json) records the population separately
from both desks. The [saved counter reading](reading.json) is a different
observation. You can do both parts on paper.

After recording your decisions, [open the key](../../../llm-dlc/loops/search-coverage-results.md).
To reproduce the counts and check the saved judgments from the checkout
root, run the [offline check](../../tests/verify_search_coverage.py) with Python 3.11 or later.

```sh
python3 -I -S -B .itl/tests/verify_search_coverage.py
```
