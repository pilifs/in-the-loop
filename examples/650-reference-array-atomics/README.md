# Identity and exceptions at a reference-array atomic access

One thread uses a handle created from `Object[].class` to read, compare or exchange one cell. The fourteen registered selectors distinguish successful and failed strong comparisons, an empty cell, aliased and distinct coordinates, null and out-of-range coordinates, and a return cast that fails after an exchange. A mutation exchanges on the wrong array. A separate weak-CAS prediction remains open.

[Numbered tasks](target.json) · [Independent JVM table](controls/oracle.py)

The original JVM recorded all fourteen expected values. Redirecting the exchange to the other array changed selector 4 from 201 to 12. The first attempt stopped before starting the JVM because the driver received an empty argument list. Its complete record is retained alongside the campaign. [First driver attempt](../../verification/experiments/concurrency-proof-library/runs/atomic-driver-first/replay/20261206T025922Z-600d102b/result.json)

The original strict checker stopped at the array-element factory. With the same caller classes, ordered classpath, bounds and JDK, the extended checker established the registered property and refuted the wrong-array version at selector 4. Its JVM replay returned 12. The weak comparison stayed open at bytecode 18. That exact refusal matched the registered negative control. [Opening receipt and closure](records/refusals/cells.json) · [Established property](receipts/cells/20261206T034058Z-a490d12e/result.json) · [Refuted mutation](receipts/wrong-array/20261206T034059Z-f2204e4b/result.json) · [Weak-CAS receipt](receipts/weak/20261206T034101Z-9a95b877/result.json)
