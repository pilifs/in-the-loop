# How agents find their way

The brief is the commission. Use these materials to put a proposed design under pressure. The two original ideas are to retain the evidence behind a model request and to ask what a change would disturb. This companion adds a third question. **What would a reviewer need to decide whether to change how a factory works?**

| When you need to… | Open |
|---|---|
| Start from an actual problem in the Java factory | [Investigations](investigations.md) |
| Compare ways to organize work, test an implicit domain cue or challenge a proposed split | [Experiment guide](experiments.md) |
| See a concrete ambiguous history and independent assessments | [Synthetic cases](cases.json) |
| Check the examples and inspect the consequences of removing evidence | [Offline probe](probe.py) |

From this directory, with Python 3.11 or later, run

```sh
python3 probe.py
python3 probe.py --json
```

The probe needs only the standard library and the adjacent data. It performs no agent calls and starts no jobs. It is a worked example of the distinction between a search result and a judgment. Its field names, example queries and storage choices are disposable. Port the behavioral checks to the actual product and change the representation as needed.

## One question, two defensible answers

Find all five cases before narrowing the selection. In A an older resolver returned a specific refusal. B records a declared variation on a supported configuration. C lacks the resolver's reply. D stops after a refusal. E supplies a later use of B's artifact. A, B and C have the same recorded tool call count and check result. No receipt settles the economic value of those calls.

The sample interpretations of A disagree about priorities. One wants a deterministic improvement. The other wants to preserve a way to investigate alternatives. Neither reviewer has to retract their account before the other can work. Let an agent write a third analysis over exactly the same observations.

### What the first review could look like

> **Which cases should we inspect before extending the resolver?**  
> The call-count search returned A, B and C. Searching the recorded replies for an unsupported layout returned A and D. Case C has a missing reply. B used a declared variation. D stopped after one recorded call.  
>  
> **What changed when we looked again?**  
> The later record E uses B’s artifact. That link adds evidence to the discussion about B. The old search and the earlier agent’s available information are unchanged.

Let reviewers open the four original cases, inspect the missing reply, change the search, open the later reference and return a different interpretation. Avoid asking them to decide which filter is the ground truth. A refusal is evidence of a particular response. Whether the resolver should have supported that input remains open.

## Starting points in the repository

These links use [10a33036](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/loops/README.md). Inspect their current counterparts before choosing a change.

- [Product boundaries](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/engine/guide.md) and [standard observations](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/engine/standard/README.md) describe the engine, adapter and reader responsibilities.
- [Earlier work lookup](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/llm-dlc/tools/earlier_work.py#L69-L92) offers routes to earlier fixtures. [Fork records](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/llm-dlc/tools/fork_record.py#L2-L25) already distinguish mechanically derived facts, a worker's account and a parent's curation.
- [Local turn receipts](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/llm-dlc/tools/loop_review/turns.md#L595-L645) explain gaps between a wrapper, a provider request and a conversation. [Selective sharing](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/engine/python/README.md#send-one-question-without-sending-your-history) provides an existing path for a second reader.
- [The two applications](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/loops/README.md) should exercise one public interface. [The existing regression command](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/loops/check.sh) is `bash loops/check.sh` from the repository root on a prepared Linux checkout. Add focused checks for the new behavior and record which broader checks ran.
- [The earlier causal graph brief](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/briefs/accepted/getintheloop-causal-graph-north-star.md#L154-L182) motivates proposals and checked returns. Reuse those capabilities wherever possible.

Keep this submission self-contained. No older attachment or private path is needed to start.
