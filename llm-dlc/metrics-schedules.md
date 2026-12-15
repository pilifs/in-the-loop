# Comparing metrics schedules

Use a colocated private checkout with the existing writer. This diagnostic opens the ledger read-only and keeps its observations in memory. A public Git clone still has every published tree. It has no private delivery clock.

```sh
ledger="$(git rev-parse --path-format=absolute --git-common-dir)/itl-writer-v1/events.sqlite"
python3 llm-dlc/tools/writer_metrics_report.py --ledger "$ledger"
python3 llm-dlc/tools/writer_metrics_report.py --ledger "$ledger" --repo "$PWD" --observe 180 --interval 3
```

The first command reads one consistent SQLite snapshot. The second also samples transitions every three seconds for three minutes, then measures actual Git diffs and checks affected session pairs at confirmed checkpoints. Git reads can take longer than sampling. This report exports counts and timing distributions. It never reads a session log, reschedules work, takes a delivery, renders a file or changes a ref.

## Read the result

- **Observed** counts requests and publications separately. Several requests can be covered by one input. An unchanged publication produces no Git commit. Only link a publication to the matching accepted or satisfied submission. A missing link can mean journal reconciliation is still pending.
- **Scheduling** compares the previous 45-second quiet period and 120-second per-request limit with the active deadline 30 minutes after the oldest uncovered request. The previous scheduler set the quiet period before the consumer can identify already covered requests. A delayed request can extend this period without adding work to a batch. Both simulations use the latest indexed input, assume transfers are ready and rendering succeeds immediately, and account for shared inputs and changed sessions. They count opportunities. They cannot tell how many bytes, commits or retries would disappear. The fixed UTC buckets use actual render commit times and answer a different question.
- **Coverage comparison** assigns each simulated request to the earliest actual input covering it in the journal. A single published view can cover several simulated batches. One simulated batch can also span several published views. Read both counts alongside unfinished requests and views outside the completed batches.
- **Timing** separates indexing, request creation, render indexing and first observation of a confirmed checkpoint. Indexed times come from delivery creation. A clock that was never sampled remains unknown. Short leases or failures can occur between samples. Check sample counts and maximum gap before interpreting a percentile. Stale attempts include all producers.
- **Coverage** checks only affected pairs at each confirmed checkpoint against the viewer's session, digest and policy checks. A gap can be temporary. Previous coherent totals remain dated and a withdrawal takes precedence. Pair-check duration measures this report's work. A site or viewer export still requires its own coverage checks.

## Active schedule

The operator selected the 30-minute window after a replay of 648 landings estimated 53 render opportunities against 266 under the earlier policy. There were 206 observed metrics commits. The report keeps both simulations for comparison, with the original quiet-period schedule as its baseline.

Each new request is due 1,800 seconds after creation. When the oldest comes due, maintenance renders the latest admitted tree once and records coverage for pending inputs included in that tree. A request arriving during a render for a later revision keeps its own deadline. Checks, acknowledgements, private transfer and retries run independently. Pages can lag longer if maintenance is stopped, inputs are missing or publication has to retry. Previously scheduled work retains its deadlines during rollout.

Investigate a material difference between simulated and observed publications. Historical intervals can include a different scheduler. Review `jobWithoutSessionTrigger` and `receiptWithoutSessionTrigger` with a complete loop render. Both inputs can affect totals independently. Review `lateOlderPublications` and `storedViewDiffersFromHighWater` against admission ancestry before trusting a late publication as coverage. The observer cannot repair the writer.

The report introduces no flush, retention decision, second publication target or new release gate. Checkpoints and promotions still use the exact selected revision.
