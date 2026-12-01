# Java PR intake, 30 November 2026 — generation record

The input contains ten distinct bare PR URLs. No matching comparison record or shared setup request was found in the available case and setup directories. Each case uses the full landed range. Runtime outcomes remain open.

| PR | State | Authoring-time check and open question |
|---|---|---|
| apache/kafka#24444 | written | Read the integration test on both pins and the landed CLI entry. The sole change is all partitions to one topic/partition. Traced the selector to Admin.electLeaders and the output categories to success, no-op and failure. The mock traces and historical flake frequency remain unmeasured. |
| apache/lucene#16982 | written | Compared the five Javadoc additions with the aggregate patch and pinned default scorer, supplier, collector and iterator. all(4) and half-open boundaries force returns 1 or 3 then NO_MORE_DOCS. Linked #7246 supplies history and #16981 is a distinct fix. Runtime callback sequences remain open. |
| google/guava#8922 | written | Compared the two implementation paths on both pins. The PR mentions new tests, but neither aggregate nor landed inventory changes a test file. For bytes 01..08 and their reversal, unsigned scalar arithmetic gives f3d2cee53d149ec9 and 2493b47cc124f01c. Public digest, buffer position and backend coverage remain unmeasured. |
| apache/kafka#24425 | not yet | |
| google/guava#8882 | not yet | |
| google/guava#8921 | not yet | |
| google/guava#8919 | not yet | |
| google/guava#8920 | not yet | |
| apache/kafka#24438 | not yet | |
| apache/kafka#24440 | not yet | |
