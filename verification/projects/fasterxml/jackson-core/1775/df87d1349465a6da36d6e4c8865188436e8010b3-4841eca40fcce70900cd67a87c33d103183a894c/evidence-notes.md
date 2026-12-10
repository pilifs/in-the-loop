# Exact UTF-8 output at the long-string copy threshold

Both revisions produced every document below, including its delimiters and its final byte. There was no trailing root separator. In the table, A denotes exactly 32 lowercase `a` characters, and each A in a document expands in place.

| Claim | Input or setting | Document on parent and landing | Bytes |
|---|---|---|---:|
| Q1 | A, double quote, Ł, z | `"A\"Łz"` | 39 |
| Q2 | Q1 reversed | `"zŁ\"A"` | 39 |
| Q3 | Boolean true | `true` | 4 |
| Q4 | Short ASCII string | `"green"` | 7 |
| Q5 | Empty string | `""` | 2 |
| Q6 | Exactly 32 clean ASCII characters | `"A"` | 34 |
| Q7 | Q1 with non-ASCII escaping enabled | `"A\"\u0141z"` | 43 |

## What the caller measures

The observer closes a fresh byte generator after one root scalar and compares every byte in the sink with a JSON document specified before execution. Q1 and Q2 put the escaped quote and Ł on opposite sides of the long ASCII run. Q6 ends exactly at 32 characters. Q7 changes only the non-ASCII escape setting. The two controls cover a separate scalar-writing method and a short ASCII string. [Frozen predictions](plan-revisions/frozen.json) · [Caller](public/caller/PublicCaller.java)

All seven histories reuse the byte sink, empty write context and generator close from the #1838 caller at upstream revision `2d37cb842e1dd2d02c76b8ed2f2266874891d1fb`. The #1775 caller supplies ordinary scalar values and reads the closed sink directly. [Earlier caller](../../1838/d5111cba1d2869cd1add583da3ddee1c83617d0c-2d37cb842e1dd2d02c76b8ed2f2266874891d1fb/public/caller/PublicCaller.java)

## Which generator ran

On Eclipse Adoptium 21.0.13+9-LTS each history loaded `JsonFactory` and `UTF8JsonGenerator` from its own revision's Jackson Core JAR, first on the two-entry classpath. The second entry was FastDoubleParser 2.0.1 on both sides. The first attempt ran all seven histories afresh on each revision. [Measured observations](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/observations.json) · [Execution and artifact order](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/execution.json) · [Runtime hashes](runs/20261210-104856-pr-jackson-core-1775-review-55a2f924/runtime.json)

| Revision | JsonFactory class SHA-256 | UTF8JsonGenerator class SHA-256 |
|---|---|---|
| parent `df87d1349465` | `6e0e8f1866f4e9d31035d44c1916a2da503f83007ed2bd8b3eaefb5cf55fcb6f` | `fa917c4ba17c5d7d66cb6789958f5adb06c7d97d54a24c3bdbe746e86ca63f1c` |
| fix `4841eca40fcc` | `6e0e8f1866f4e9d31035d44c1916a2da503f83007ed2bd8b3eaefb5cf55fcb6f` | `46ade9012e0cfb9ce4b5a3d3128e36e495802c9e450a84d1e162eccf19f6bf28` |

The class digests come from the setup inventories. The executed JAR digests match the inventories on both sides. [Inventory and readiness bindings](handoff.json)

## Upstream regression and build provenance

The landed `StringBulkCopy1680Test` ran four tests with zero failures, errors or skips. The parent has no copy of that test class and its setup step recorded zero tests. Both source builds used the same reconstructed Jackson BOM and base POM at `9136ddb498610f197f4aaf0eaf61c891ad05dc8e`. [Landed-tests receipt](../../../../../readiness/receipts/cfc72031f580f25e12517952b9764f3bde4a5bf7dd397041f2d793ac1bdafeff.json) · [Caller-runtime receipt](../../../../../readiness/receipts/6b6f230d2e7fc0aa0b5f7b3397a4737a4e607ba28315bbe13e1241cc3d47aaa2.json) · [Setup conditions](../../../../../setups/pr-jackson-core-1775-0c856beed399/setup-record.md)

## Open obligations

The first setup attempt selected `jmh` in the root Maven reactor. The fix-side offline build stopped at project selection because the landing defines a standalone benchmark POM. The failed caller-runtime operation was `16ba6fd0552a2b755ff4e9eeac15cfe367aa09ab34cb77999aab968fea077dd8` (receipt SHA-256 `29328d11e4136c50f9ee765929c32caca41f88f4d3de76978a60d8d10682f4a0`). Restricting the root build to Jackson Core supplied the public caller's artifacts. The packaged benchmark, its generated index and its embedded core identity remain unverified. [First failed receipt](../../../../../results/2026/12/10/20261210-151221-resolve-16ba6fd0552a-pr-1775-the-plan-s/outputs/verification/readiness/receipts/16ba6fd0552a2b755ff4e9eeac15cfe367aa09ab34cb77999aab968fea077dd8.json) · [Setup correction](../../../../../setups/pr-jackson-core-1775-0c856beed399/judgment-events/f7364c717437abd04e1e535c7bfa08ef34ffc08536be4924915ad9215197408a.json) · [Subject routing](routing.json)

Throughput remains open. A comparison needs the same landed harness around each verified core, a matched workload, hardware, JVM, warm-up and fork settings, and measured timings. Exact output for these seven histories also leaves other strings, escape configurations and buffer boundaries open. [Registered scope](plan.json)

## Publication and usage

Generation `df13ab0142d548dc8adc2173c22c56a4e3318e3e2163792d821c88390a9a0d24` used plan revision 1. The first and only caller job was `20261210-104856-pr-jackson-core-1775-review-55a2f924`, from source commit `c7ef09c7e9b440c29a9123f49073ded5ce7b35c4`. Its collector receipt has SHA-256 `e327bf79d08a29b66edde7c25a6f48d2106495ef240633aa1ed7a85f206036a4`. The job took 103 seconds overall. The measured step used 86.2 seconds of wall time, 60.2 CPU seconds and 871,571,456 bytes of peak memory. All 14 public readbacks completed. [Review and attempt ledger](review.json)
