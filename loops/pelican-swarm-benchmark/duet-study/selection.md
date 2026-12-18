# What depends on the choice of votes?

[Why compare the same reader seat?](seats.md)


## Try a different pair of votes

```sh
python3 loops/pelican-swarm-benchmark/duet-study/challenge.py --all
```

Each two-letter report gives retell then reread in manuscript order.
Before debate, B means Brief and F means File. Afterward S means
the starting book and E the last book. The line numbers follow the
two sets of four source votes. Pair the first line with the fifth,
the second with the sixth and so on.

Count a split on the first direct pair (**first**), on any available
pair (**any**), twice in the same direction at one order (**repeated**)
or in that direction on every pair (**stable**). A story can support
opposite splits (**competing**). An unanswered question leaves the pair
unresolved (**incomplete**). The counts overlap.

## Why a strict screen can still lose a lead

On [Commons Pool](../../java-formal-verification/pool-status.md), the same
calculation pairs two menus, holding the client, case, record order and
decision repeat fixed. There are six comparisons per client and case.
The first cyclic order puts the plan first. The other two put replay or
coverage first. Count the two readings of the requested record, leaving
out the extra status condition.

* **Diagnostic 54, Haiku.** With the plan first, both menus led to the
  plan and both recommendations stayed open. With either other order,
  the plain menu led to the plan and the domain menu to replay. All
  four matched comparisons split between open and refuted. See lookups
  `3-0-ask` and `2-0-ask`, then `4-0-ask` and `5-0-ask`.
* **Primary 2, Haiku.** Just one split in six, at the second reading
  with replay first. The domain reader switched from refuted to open
  on identical prepared input (`2-4-ask`). Both readings on the plain
  side said refuted (`3-4-ask`).
* All three Luna groups were incomplete. Twenty of 36 paired reports
  were available across both clients. A dash marks a missing pair.

Asking only for the first report or requiring a consistent split would
miss both leads. I would offer reviewers a separate filter for disagreements
that recur at **one order** on unchanged repeats. Inspect the chosen records
before drawing any conclusion about how the menus affected later decisions.

The same crossed comparison in the Python reader treats the three
record orders as separate cases. Among the 36 planned menu contrasts,
five differed, 15 matched and 16 were unresolved. Among the 36 repeat
contrasts, one differed, 21 matched and 14 were unresolved. A repeat
can be available on one menu even if the other lookup never ran.
