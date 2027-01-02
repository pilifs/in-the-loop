# One campaign queue behind a parent Q

CAM-04 runs **only in the isolated [CAM-01 fixture](campaigns.md)**. It records
decisions in that fixture's ITL Work journal. It creates no central task entries,
offers, messages, real workspaces, merges or admissions. The ordinary dispatcher
has no campaign route here. The only contact for the parent is the admitted
manager. There is no live queue command.

## Inspect an invented campaign

From the checkout root, the following example uses the existing local ITL client.
All participants, criteria, evidence and task names are invented. The context
creates a temporary repository and journal, and removes them on exit.

```python
from factory.base.refs import key
from factory.rules import campaign_queue as rules
from factory.rules.campaigns import DISPATCHER
from factory.services import campaign_fixture as lab
from factory.services.campaign_queue import CampaignQueue
from factory.services.campaigns import Campaigns

with lab.rehearsal() as journal:
    manager = lab.agent("atlas")
    spec = dict(task=rules.task_id("atlas", "layout"), check=key("readable tiles"),
                content=key("tile inputs"), priority=1, needs=[], canonical=[], shares=["tiles"])
    requirements = {spec["task"]: spec["check"]}
    offer = lab.proposal(journal)
    offer["frozen"] = rules.commission(offer, requirements)
    desk = Campaigns(journal)
    admission = desk.admit(DISPATCHER, offer)
    journal.protect(desk.inspect("atlas"))
    desk.change(DISPATCHER, "atlas", admission, 1, "start", key("fixture start"))

    queue = CampaignQueue(journal)
    queue.change(manager, queue.inspect("atlas"), "commission", key("full edition"), required=requirements)
    queue.change(manager, queue.inspect("atlas"), "plan", key("first part"), specs=[spec])
    before = queue.inspect("atlas")
    args = dict(team="Ash", round="7", phase="tiles")
    selection = queue.change(manager, before, "assign", key("needs layout"), **args)
    reopened = CampaignQueue(journal)
    assert reopened.change(manager, before, "assign", key("needs layout"), **args) == selection
    print(rules.describe(reopened.inspect("atlas")))
```

The [queue service](../build/orchestration/campaigns/campaign_queue.py) requires the exact disposable
journal type. The [entry declaration](../build/orchestration/campaigns/campaign-queue-events.toml)
is copied only into that journal. The frozen edition in this fixture is a digest
over the campaign ID, parent, edition and complete required task-to-check map.
A missing required plan is already open work. The manager cannot shrink that
map at initialization. Production would need a separately verified commission.

## Read a result

In the [three-pair exercise](../llm-dlc/loops/campaign-queue-results.md),
a decision held Ash while Birch completed a discovered task. Cedar could then
work on its dependent chart. The parent view at that point was

```text
Q801 atlas · active · manager a3020068cd51 generation 1
Pairs 1/3 active · 2 reserved for tasks
Tasks 1 working · 0 in review · 1 on branch · 3 open
Next — · waiting for Filip on atlas/task/layout (check) · exceptions 2 · pending decisions 1
```

The manager label is a display prefix. Use the full binding in the inspection.
Active counts working or reviewing pairs. Reserved includes a blocked or
uncertain assignment. A team waiting on an answer is unavailable until
reconciled. Review includes a reviewed contribution awaiting acceptance.
Open counts unfinished leaves, including working and blocked tasks, plus
missing required plans. A replacement never counts alongside its predecessor.
The two exceptions above are the pending decision and a required outcome with
no plan. `tasks`, `missing`, `assemblies`, `summary.decisions` and `history`
explain each count. An empty task list before commissioning cannot establish
completion. An on-branch count says nothing about canonical integration.

## Record a decision

Use `queue.change(manager, seen, action, reason, **fields)`. The reason is the
digest of a separate decision record. Keep prose and private details out of
Work. `seen` is an inspection. The queue checks the manager, generation,
membership head, queue head, protections and journal snapshot again. A replay
of an identical successful request returns only its receipt ID.

| Action | Required fields and effect |
|---|---|
| `commission` | `required` opens a queue reservation so membership cannot consolidate between assignments. Its team anchors the reservation and can still take work. |
| `restore` | No extra fields. Explicitly replace a missing queue reservation on an eligible campaign. Existing task reservations stay intact. |
| `plan` | `specs` contains new required tasks as in the example. IDs follow `CAMPAIGN/task/NAME`. A task's `check` must match the manifest. `content` identifies its inputs. |
| `discover` | One entry in `specs`, its source task in `source` and `scope` of `within` or `uncertain`. Keep a decision pending for uncertain scope. Origin alone creates no prerequisite. |
| `priority` | `task` and `priority`. Lowest number first, then full task ID. |
| `depend` | `task`, `needs` and `canonical` add prerequisites. Local names and exact canonical revisions are separate. Reject cycles and reopen affected work. |
| `reshape` | Replace `sources` by `specs` in one decision. Split one task or combine several. Preserve the union of external prerequisites and shared paths. |
| `block` | `task` and `issue` of `delay`, `scope`, `commitment` or `check`. The reason identifies the question. Preserve its version and owner. |
| `resume` | `task` and exact `decision`. The manager may resolve only a delay. |
| `retire` | `task` ends the named optional part and its replacements. All affected tasks must be unassigned, unaccepted, free of pending decisions and have no outside dependents. Required work and its parts cannot be retired. |
| `assign` | `team`, `round` and `phase`. Choose the first eligible task for an available team. Round names are unique per team. Record a fresh attempt and its CAM-01 reservation together. |
| `reconcile` | `task` and exact `item` after evidence that delivery and work have stopped. A new assignment can then use a different team. |
| `accept`, `adopt` | `task` and `item` settle a reviewed contribution with an exact current private receipt. A successor uses `adopt` only after a fresh history observation under the new tenure. |
| `finish` | No extra fields. Require `readyToReturn`, settle the queue reservation and enter CAM-01 consolidation together. This grants no release, delivery or admission. |

The [selection rules](../build/orchestration/campaigns/rules/campaign_queue.py) skip tasks waiting for evidence,
a decision or a conflicting resource. Use the same relative path or interface
label in `shares` for competing tasks. A folder also covers its descendants.
Splits can assign independent parts in parallel. A manager may refine a folder
to the specific paths each part needs. Record why those paths cover the work.
Each part has its own checks.
Retiring a part or ruling it outside scope leaves its siblings intact. The
source ends only with its last part. To retire a combination shared across
discoveries, name the combination itself. The original split still needs an
assembly check over **all surviving parts** on the current history, even if
only one remains. A combination carries all component checks. Changing a
prerequisite invalidates dependent results and assembly evidence. An older
attempt remains reserved until reconciled.

## Fixture boundaries

The workshop dispatcher may select [recorded receipts](campaign-receipts.md)
before the first assignment. In that case advance delivery and activity
from the original dispatch batch. The separate observations below serve
standalone tests. A supplied acceptance cannot satisfy a connected close.

`queue.observe(seen, action, evidence, **fields)` records a synthetic source
fact with its own fixture actor. The evidence is a digest. These stand-ins
exercise consumers of the contracts. They do not confer real authority or
prove Git ancestry. There is no call to the dispatcher.

- **CAM-02.** Read `tasks[task]["held"]["work"]` after assignment. It matches
  [the queue example](../build/orchestration/campaigns/campaign_fixture.py), including the membership
  head before opening the item. Each attempt records the task version,
  inputs, private prerequisite receipts and any canonical cut separately.
  Observe `delivery` with `task`, `item` and `status` of `sent`, `received`
  or `unknown`. Use `activity` for `active` then `in-review`. A lost reply
  is not a refusal or proof that a worker is idle. `withdrawn` with the same
  task and item stands for verified cessation, including any work taken.
- **CAM-05.** `review` takes `task`, `item`, the exact `revision`, positive
  `review` and `checks` references, and `criteria=key(task_row["criteria"])`.
  This computes an expected receipt only. Observe `branch` with the private
  `tip` and the **complete current set** of receipt digests in `included`.
  Match `key(held["expected"])` from the exact assignment. Neither a same-named
  task in another campaign nor a review alone releases a dependency.
  For a split, `assembly` names the original `task`, current `tip`, the
  exact leaf receipts in `included`, original `criteria` digest and combined
  `review` and `checks` digests. Missing evidence keeps the assembly open.
- **Other inputs.** `line` supplies the canonical `tip` and exact `landed`
  revisions confirmed on that tip. A private revision alone cannot satisfy
  this condition. `input` supplies a changed `content` digest for a `task`.
  A fixture `ruling` names the pending `task`, `decision` and `answer` of
  `within` or `outside` for scope, or `retain` for the original commitment
  or check. Only an explicit `outside` ruling can remove an optional prerequisite
  from waiting consumers. They reopen with the same checks and must reconcile
  stale attempts. A changed commission requires a separately authorized amendment.
  No action here approves it.

## Recover after an interruption

1. Reopen `CampaignQueue(journal)` on the same throwaway journal **inside**
   the fixture lifetime. Starting a new fixture creates unrelated history.
   Inspect by campaign ID. Compare its parent, frozen edition, current manager
   and generation with CAM-01. Inspecting does not send, acknowledge or settle.
2. After an uncertain write, repeat exactly the same actor, original inspection,
   action, reason and fields. Work commits the queue event, pointers and any
   membership changes together. The same input returns the same ID, even
   after later decisions. On a conflict, inspect before deciding again.
3. Read pending decisions, versions, attempts and held items. Resolve delivery
   uncertainty from the sender's evidence. Never infer permission from queue
   state or release a reservation because of elapsed time. Recheck current
   private and canonical inclusion before taking new work.
4. During a pause or hold the queue is read-only. Obtain fresh observations
   after authorized resumption. After abandonment the dispatcher reconciles
   outstanding membership items through CAM-01. A settlement outside this
   queue remains visible as an exception and cannot reactivate old work.
   While active, use `restore` if the queue marker was lost. For a lost task
   reservation, confirm `withdrawn` and then `reconcile`. The pair remains
   unavailable until then. This cannot release a reservation reissued to
   someone else. Preserve history. Do not rewrite reservations by hand.
5. Require all necessary outcomes, assemblies and decisions before `finish`.
   The result is one campaign ready for its separate integration and admission
   checks. The queue alone stops at consolidation. In the integrated workshop
   only the dispatcher can [reopen one failed return](campaign-integration.md#freeze-and-respond-to-line-movement).
   The manager assigns the original pair a fresh round and finishes again after acceptance.
