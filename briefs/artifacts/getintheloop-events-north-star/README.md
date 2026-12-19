# Start by watching work happen

The assignment is to implement the event path across the Java factory. Build a useful experience on an ordinary laptop at the same time. The small version should work without a factory. The large version should reveal how an application extends it.

The brief is `getintheloop-events-north-star.md`. This package stands alone. It replaces the previous writer assignment for this run. It needs neither the old package nor the four pilot briefs.

## Where to go

| Goal | Open | First useful result |
|---|---|---|
| Give someone a useful first session | [Session and commit experience](sessions.md) | A local history a person recognizes, with two sessions leading to one commit |
| Decide where behavior belongs | [Application integration](applications.md) | One familiar command and a separately configured reaction, both visible in history |
| Migrate the real workflow | [Factory map](factory.md) | The producers and consumers of all nine families, including how they connect |
| Start with existing data | [Disposable writer example](lab/README.md) | A real Git repository, private writer records and a pending request under local control |
| Decide where to deepen the implementation | [Demonstration and finish](demonstration.md) | A repeatable ordinary workflow and a concise account of what now runs on ITL |

## One way to approach it

1. Try the current local commands and the writer example. Draw the shortest route from an existing record to the ITL history a person should see.
2. Connect one everyday action to an event and make an existing consumer use it. Follow the ordinary Java workflow in both directions from there. Get all nine families represented early enough that they can influence the design.
3. Replace any demonstration-only wiring with the maintained producers, adapters and consumers the product will use. Try one small custom event outside Java. Remove duplicated work where the new path has earned it.
4. Run the product from a clean local start. Rebuild a view, inspect the resulting event history and document the easiest way for someone to add their own behavior.

Choose a different order if it gets working software into use faster. When continuing across sessions, leave a short note with the latest runnable example, the application code now using ITL and the next unconnected handoff. Spend the run implementing the product.

## For the person commissioning the work

The ZIP contains one brief and a sibling `getintheloop-events-north-star.artifacts/` folder. Extract both into `briefs/inbox/manual/` in the default watcher checkout. Review `/intake-brief getintheloop-events-north-star`. The [intake process](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/briefs/README.md) adds the committed router and pins the supporting files. There are no follow-on briefs to admit.

The proposal keeps the earlier product settings. It starts a fresh Codex Astra 6.3 domain session at max effort, uses compact handover and automatic review, skips generation and setup, and sets no fixed cycle cap. The normal budget, stopping and operator controls still apply. The only commissioned work is the implementation. All test workflows are isolated.
