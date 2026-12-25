# Long-session metrics

On 25 December 2026, revision `3b5a9bcdb6133effd466d2e9953b0a0c88a279e1` still scanned all calls
and tools for every prompt. With 512 prompts, these two lists held 1,024 rows and received 524,288 visits.
Prepared revision `514453b36df2b9121ff6cc08b08d1050a16f6e0d` visits each row once in that phase.
The four serialized outputs matched byte for byte.

The implementation commit is “Group session metrics by assigned prompt, commit and window”.
The SHA-256 digests of `llm-dlc/tools/metrics.py` identify the measured versions across history rewrites.

| Version | SHA-256 |
| --- | --- |
| Before | `64030849e835c5e22c047a5cc210782f674c3b0bf9572db3019fbd9cf39c0c86` |
| After | `881d9c3940f7ff56d5a0047a77b7c47b176e9a0818cbc33d8ee4180cd8aa441f` |

## Source visits

[The grouping tests](../tools/test_metrics.py) use one model call and one tool per prompt.
Each prompt has its own commit and context window. Counting iterators measure the source lists
separately in each phase, excluding the destination table and subsequent work inside a group.

| Prompts | Prompt table, before → after | Commit table, before → after | Window table, before → after |
| ---: | ---: | ---: | ---: |
| 128 | 32,768 → 256 | 49,152 → 384 | 32,768 → 256 |
| 256 | 131,072 → 512 | 196,608 → 768 | 131,072 → 512 |
| 512 | 524,288 → 1,024 | 786,432 → 1,536 | 524,288 → 1,024 |

[Session aggregation](../tools/metrics.py) groups calls and tools by prompt, then calls by commit,
then main calls by window. It consumes each group in source order and releases the index between phases.
The commit table also reads prompts and tools once for counts and time. The window table reads prompts once.
These traversals scale linearly at fixed density. Other work includes cut-point searches, interval sorting
and cache-event analysis. A large input still causes `cache_events` to scan later calls to price rereads.

## Output comparison

Before editing, I saved the UTF-8 whole document, bounded document, events and rollup from the mixed
fixture and the 512-prompt fixture. All eight files compared equal. The mixed fixture covers child calls
before and after the first prompt, overlapping tools, an unfinished tool, a cut inside a prompt, duplicate
cut points, a withdrawn log, empty windows, compactions, an unpriced model and work after the last commit.
In the order above, the mixed outputs were 11,701, 8,940, 3,726 and 4,344 bytes.

Review exposed four mistakes the original fixture could miss. The expanded case has two main calls
in one window, multiple prompts with measurable time in one commit and a child with its own model time.
I saved its four outputs from the unchanged initial revision and compared them with the new code.
`Grouping.test_serialized_metrics_match_the_original_scans` pins these digests for 13,082, 9,590,
4,609 and 4,364 bytes. The test fails if a group is reversed, the first call supplies the window end,
a commit loses the earlier prompt's time or child model time is added to the main agent's time.

An additional scratch comparison used 256 seeded synthetic sessions with up to three child agents,
repeated message blocks, out-of-order starts and overlapping tools. It included two-session rollups
with shared changes. All 14,921,223 bytes matched across the four formats.

## Time and memory

The table shows medians for `metrics.session` on CPython 3.14.4. Each pair received the same in-memory
inputs after a warm-up. I alternated which version ran first over 12 pairs, collected garbage before each
call and timed with `perf_counter_ns`. Three separate pairs used `tracemalloc` from call entry to return.
Peak includes the output. The last column subtracts traced bytes still allocated at return to estimate
temporary space. Neither measurement includes input construction or serialization.

| Prompts, commits, windows | Milliseconds, before → after | Peak bytes, before → after | Temporary bytes, before → after |
| --- | ---: | ---: | ---: |
| 512, 512, 512 | 63.93 → 17.00 | 2,516,176 → 2,522,512 | 82,648 → 85,064 |
| 512, 0, 1 | 27.93 → 14.86 | 1,553,032 → 1,573,624 | 68,856 → 85,472 |
| 52, 13, 9 | 9.59 → 8.35 | 988,112 → 990,432 | 41,784 → 41,416 |

All three inputs have 512 calls and 512 tools. The first is `Grouping.dense(512)`. The second drops all
commits and compactions. The third keeps every tenth prompt and fortieth commit from the first of each,
and every sixtieth compaction, adjusting cuts to the retained lines. The largest peak increase was 20,592
bytes (1.33%). In a separate profile of the first input, `cProfile` counted 432,349 calls before and
172,260 after. Reading the transcript took the largest share after grouping changed. Timings are indicative.
The regression tests assert counts and output, with no elapsed-time threshold.

## Stopping point

The grouping goal is met on the prepared revision above. All 27 focused metrics tests passed.
`python3 lib/tools/test_costs.py run --changed` passed 1,294 quick tests and 190 replays
in run `97d54703d3fd4751bf8804707dc3606d`. Inventory lint and the landing preview passed.
The 1,852 slower tests omitted by that selection and the promotion suite remain unrun.
All measurements used synthetic inputs. Attribution, cache behavior, pricing, schemas, generated
reports and publication are unchanged. Integration is separate.
