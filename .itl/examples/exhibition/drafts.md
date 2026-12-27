# Which draft needs a correction?

A curator finds four invented drafts. The event number dates each draft
to the moment just after that entry arrived. One date is smudged. Today
the exhibition has seven entries.

| Draft | Written after | Original wording |
|---|---|---|
| A | 3 | The catalog evidence supports 1905 for Bell. |
| B | 4 | The catalog evidence supports 1905 for Bell. |
| C | 3 or 4 | The catalog evidence supports 1905 for Bell. |
| D | 6 | Atlas qualifies for print with the year 1912. |

For each work, **all legible active originals must agree**. The
[catalog](questions/catalog.json) needs one named origin. The
[print rule](projects/museum/questions/print.json) needs two. A copy
adds no origin. A correction replaces only the entry it names and
takes effect when it arrives.

| Event | Work | Record | Year |
|---|---|---|---|
| 1 | Atlas | [a1](labels.json#L11) · museum ledger | 1912 |
| 2 | Atlas | [a2](labels.json#L18) · copy of a1 | 1912 |
| 3 | Bell | [b1](labels.json#L25) · maker index | 1905 |
| 4 | Bell | [b2](labels.json#L32) · museum ledger | 1906 |
| 5 | Coda | [c1](labels.json#L39) · archive register | illegible |
| 6 | Atlas | [a3](labels.json#L47) · maker index | 1912 |
| 7 | Bell | [b3](labels.json#L54) · museum ledger, replaces b2 | 1905 |

Reconstruct the evidence at 3 and 4 from the first three or four entries.
Only events [5, 6 and 7](project.toml) have saved snapshots.

**Write one sentence to the curator for each draft.** Keep it, attach a
correction or ask for more information? Consider support when written,
any interruption and support today. Would Bell have qualified for print at 3?

<details>
<summary>Compare your advice with the records</summary>

| Draft | When written | Unsupported events from draft through 6 | After 7 | Advice |
|---|---|---|---|---|
| A | Yes | 4, 5, 6 | Yes | Keep |
| B | No | 4, 5, 6 | Yes | Correct |
| C | Unknown | 4, 5, 6 | Yes | Ask for the cutoff |
| D | Yes | None | Yes | Keep |

**A.** Keep the dated sentence based on [b1](labels.json#L25), but warn
anyone reusing it that the conflict lasted from event 4 through 6.
One origin was enough for the catalog. Bell could not go to print at 3.

**B.** Keep the two statements together.

> **Original, after 4.** The catalog evidence supports 1905 for Bell.
>
> **Correction.** At event 4 the museum ledger [b2](labels.json#L32) said 1906
> and the maker index [b1](labels.json#L25) said 1905, so neither year qualified.

At event 7, [b3](labels.json#L54) replaced only b2 and restored agreement
at 1905. That correction cannot justify what draft B said at event 4.

**C.** Ask whether the draft came before or after [b2](labels.json#L32).
The agreement today cannot establish support on an uncertain date.

**D.** Leave the statement as written because [a1](labels.json#L11) and
[a3](labels.json#L47) supplied two origins at 6 and still agree.
The copy [a2](labels.json#L18) could never supply the second origin.

These decisions tell us what the records supported. They cannot establish
the true dates, whether anything was printed or who read a draft.

</details>
