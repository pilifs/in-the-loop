# Run a campaign, for its operator

**A campaign can't be started today.** Its parts work only in throwaway folders with invented members, and there is no installed command.
This page says how an operator would run one, so that Filip can decide about a first real campaign. The [joint rehearsal](../../../../llm-dlc/loops/campaign-rehearsal-lab-q113-results.md#the-joint-rehearsal) went through
these steps in such folders, except where this page says otherwise.

A campaign lets two to five pairs work on one objective under one manager. Their work meets on a private branch and comes back to the line
once. Use it when contributions touch each other and a check of the whole finds what no single review can see. If they don't touch each other,
ordinary [Pairs](../../../../factory/pairs.md) has fewer steps and no manager.

## Who does what

| Who | Does | Never does |
| --- | --- | --- |
| Filip | Signs the grant, answers questions about the scope, decides about activation, holds and the end | |
| Advisor in `main:18` | Sends the parent question to the manager and gets exceptions and one summary back | Writes to a pair of the campaign |
| Dispatcher | Admits, starts, resumes, replaces the manager, reopens once, closes, gives seats back | Chooses the work |
| Manager | Assigns within the grant, merges privately, tries the whole, asks for the return, may pause | Reopens, resumes, lands, or changes the objective |
| The two of a pair | Build and review one contribution, and close their own round | Land a contribution by itself |
| Independent reviewer | Reviews the whole, and each combination with a newer line | Is a member of the campaign or its manager |
| Window 0, `main:0` | Lands the one combined return, like any other approved work | Lands a part of it |

For `main:18` the campaign is **one parent**. It sees that question, the exceptions and the summary, and it writes only to the manager.
Everything between the pairs stays with the manager until the combined return goes to `main:0`.

## Before the start

1. **All parts are on the line and reviewed.** In a freshly synced checkout `python3 -m factory.campaign_rehearsal parts` names the revision of each, or what is missing.
   It says nothing about the review, so compare each revision with its own handoff.
2. **The rehearsal has shown it.** `results FOLDER` says `demonstrated` for each scenario. An open gap there is a reason not to start.
3. **The line is guarded.** The writer refuses private work outside the combined return. Without that a private branch is only a name.
4. **The seats are free.** Each pair has closed its last round and has no open delivery. [Admission](../../../../factory/campaigns.md#read-or-recover-ownership) takes all seats or none.
5. **The objective is frozen**, with its required outcomes and the check of the whole. A change needs another admission.
6. **Filip has signed the grant** for this campaign, these pairs, these tasks and at most 24 hours. The [limits](../../../../factory/campaign-dispatch.md#proposed-operator-approval)
   are 60 messages about work, 40 closes, 8 exchanges with the parent, 3 starts for each pair and 12 discoveries. Nothing renews itself.

7. **The queue is connected.** Right after the grant and before the first assignment the dispatcher connects it to the [recorded receipts](../../../../factory/campaign-receipts.md). From then on it hears of messages and work only from the records, and nobody can enter them by hand.

## While it runs

| To know | Read |
| --- | --- |
| Phase, manager, seats, holds, open work | [`Campaigns.inspect`](../../../../factory/campaigns.md#read-or-recover-ownership) |
| What waits, and for whom | [`CampaignQueue.inspect`](../../../../factory/campaign-queue.md#read-a-result) |
| The private branch, and whether a step is unfinished | [`Branches.inspect` and `survey`](../../../../factory/campaigns.md#work-on-a-private-head) |
| Trials, reviews, freezes and the writer's answers | [`Integration.history`](../../../../factory/campaign-integration.md#recover-without-a-second-acceptance) |
| Whether a message arrived | [`CampaignDispatch.status`](../../../../factory/campaign-dispatch.md#sender-and-recipient-interfaces) |

**Stop and ask Filip** if the scope or authority would change, if two tasks fail together or nobody can say which one is at fault, if the line went back
instead of on, or if the manager changes during a correction. Pause first, then ask. A pause freezes the branch, the assignments, the return, the end and the
seats. Reviews that come in are kept. Ordinary work and other campaigns go on.

## When something goes wrong

| What happened | What to do |
| --- | --- |
| Nobody knows whether a message arrived | Look up that delivery. If it was never read, withdraw it and retry the same message for the same seat. A new message is no way to repeat an old one |
| A step was recorded, and the branch hasn't moved | Repeat the same step. It finishes once. After a pause its check runs again first |
| The manager is gone | Pause, replace, protect again, let Filip sign a new grant, settle what the former manager had open, resume. Their messages have no effect any more, and a correction that was opened for them doesn't pass on |
| A merge fails its check | The branch stays at its last good head. Go on with other work from there |
| The line moved and nothing breaks | Take it in, check and review the whole again, freeze again. No correction, no decision of Filip |
| The line moved and the whole breaks | Find out for certain what became of the old return. Only if it was refused or never sent, the dispatcher reopens one task for its own pair |
| The writer's reply is lost | Ask the writer's record about exactly this attempt, with its candidate and base. A line that has moved proves nothing, somebody else may have landed. Until it is settled, don't submit again, don't reopen and don't abandon |
| An input changes after its acceptance | That task and everything that needs it are done again. The others keep their reviews |

**Roll back** by not returning. As long as no return is accepted or unsettled, nothing of the campaign is on the line, and the dispatcher can abandon it. After the acceptance only an ordinary change can take it back.

## The end

A round ends when each of the two closes it. The message only asks for it. As long as one round is open whose work is done, the pair gets no next task, and the campaign can't finish.

Each contribution names the one receipt. What is still open is listed by name. The dispatcher closes the campaign and then gives back each pair as a whole, once both have closed their rounds.
After that they can take ordinary work. An abandoned campaign ends without a receipt. Its holds, open deliveries and open tasks stay, and each has to be settled or cleared before a pair is given back.
After the last pair, retire the integration workspace. The private branch and everything it accepted stay readable.

## Open before any real campaign

The [results page](../../../../llm-dlc/loops/campaign-rehearsal-lab-q113-results.md#can-the-factory-run-campaigns-now) has the evidence.

- **A revoked grant stops the messages, and not the return.** In the rehearsal the return landed after the revocation. New tasks stop only where the [planning intake](../../../../factory/planning-dispatch.md) is enrolled. Until that is decided, pause the campaign first and then revoke the grant.
- If a contribution with a good review doesn't fit the others, no message can ask its pair for a correction.
- Everything was rehearsed with invented members. How long people wait for each other isn't known.

**Activation is a decision of its own.** It needs these gaps closed, the whole rehearsal shown on one version of the line, real sessions and keys, an installed
command, and the archive and cleanup told about the private branch. None of that follows from a good rehearsal, and none of it has been prepared.
