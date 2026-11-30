# Review a Java pull request

Use the repository-operated checkout that your watcher monitors. Its operator supplies the watcher, the configured brief author and domain agent, a verification runner, the toolchains and the repository sources allowed on that machine. Submission reads public GitHub metadata. A maintainer needs the PR URL and access to this checkout.

```sh
python3 llm-dlc/tools/brief_queue.py prove https://github.com/apache/commons-io/pull/879
python3 llm-dlc/tools/brief_queue.py status https://github.com/apache/commons-io/pull/879
python3 llm-dlc/tools/brief_queue.py report https://github.com/apache/commons-io/pull/879 --revision 4f1e3e564d0b
```

Pass an existing file of PR links in place of the URL to submit a list. The **Proof Workflow** generates a brief for each distinct PR. The submission returns its pinned comparison, queue entry and report path. Repeating a pair reopens it. A changed pair gets its own directory and a link to the previous report. Status and report retrieval use the checkout's records and work offline. Before the review is ready, the report command returns its status and destination.

For an open PR the comparison starts at the merge base and ends at the submitted head. For a landed PR it covers the landed change. A one-parent multi-commit landing requires evidence of the aggregate change. When a revision is unavailable, the review identifies the missing fact.

To commission work on this verification product, submit the written brief with `python3 llm-dlc/tools/brief_queue.py add path/to/brief.md`. The **Brief Workflow** keeps its existing settings, including `--no-setup`. Links used as examples in the brief remain examples.

The project worker runs `brief_queue.py project-setup URL --revision SHA` after setup. It verifies the input lock, each task's offline receipt and the collector digests of the original artifact inventories. The resulting `handoff.json` names the JDK, immutable revisions and job receipts. If a small inventory was retained only in the collector's patch, the worker reconstructs it and checks its byte count and digest.
