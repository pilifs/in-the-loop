# Commons Collections #716

**Covered.** On the parent a rejected add or remove invalidates the iterator. On the merge the same iterator returns its first element. A valid structural edit invalidates it on both revisions.

Parent `dc4d1c92c2c68d1e7b74d20e73991f751eec64f1` and merge `fe8eb4989392cb436438978b151aa800b70195b9`. [Upstream PR](https://github.com/apache/commons-collections/pull/716)

## Registered question

The same two-element TreeList iterator remains usable after a rejected indexed edit.

Domain — fresh [first,second], retain iterator, attempt add(3) or remove(2), inspect exception, list, next.

Preservation control — valid edit invalidates the previously held iterator.

Falsifier — evaluator-only early modCount increment; exception and size alone miss it.

## Evidence

- [Original JVM receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/guided/14/20261205-020000-java-pr-proof-transf-guided-14-8f905044/result.json) — passed.
- [Independent bytecode and control receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/assurance/14/20261205-020000-java-pr-proof-transf-assurance-14-b038d89a/result.json) — passed.

| Original side | Independent check |
|---|---|
| parent | guard and iterator check ordering established |
| fix | guard and iterator check ordering established |

The checker identifies the position of the modification-count update relative to the guard and the saved iterator check. The seeded early update preserves the exception and contents but changes the next element observation into ConcurrentModificationException. [Rules and assurance assumptions](../../../../../experiments/java-pr-proof-transfer-20/assurance/README.md)

The separately compiled evaluator variants rejected by the checks are `p14-early-modcount`.

## Remaining obligation

The retained iterator and these short histories are covered. Arbitrary TreeList edits, traversal states and concurrent modification schedules remain open.

[Study index](../../../../../experiments/java-pr-proof-transfer-20/results.json) · [Original setup record](../../../../../setups/java-pr-proof-transfer-20/setup-record.json)
