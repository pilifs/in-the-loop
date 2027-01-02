# Factory operational API contracts

Factory owns the specification, version and backward compatibility of each resource.
Clients own presentation and verify their copy against the approved Factory release.
Each new resource needs its own disclosure decision, contract and compatibility evidence.

## Pairs briefing v1

The [offline contract](pairs_briefing_v1/README.md) defines the proposed briefing,
session and review receipts. Use its [separate pin](pairs_briefing_v1.sha256) and
[synthetic checks](pairs_briefing_v1/CASES.md). This bundle adds no live operation.
The board permit cannot authorize briefing text or a refresh. A refresh can ask only
for an interpretation, with no approval, message or assignment power.

## Pairs v2

**Status** · Agreed for synthetic testing. The [frozen specification](pairs_board_v2/README.md)
still says draft. Check the same release on both sides before any live use. Independent review
and explicit operator approval are still required. See the [operator guide](../../build/observability/pairs.md).

Factory serves only `GET /v2/pairs` over a private Unix socket. The browser gateway exposes
`GET /api/v2/pairs` on its own origin. All answers use `pairs.board/2`. Only successes carry
`pairs-desk/2`. The numeric board version advances with each publication in an epoch,
including a freshness update. It cannot select an API version.

The specification defines the fields, ordering, transport, limits and refusal semantics.
The [release pin](pairs_board_v2.sha256) covers the [manifest](pairs_board_v2/SHA256SUMS).
At reviewed revision `0948b716276f9ee8b0726e6a333c5346e9c7d2b3` its SHA-256 was
`a27aba7275fe8183cd031159e1414c2f829cd587b0c9d2fc3df6ad3cd9477690`.
Keep the bundle and pin fixed. Even an added optional field or enum member breaks a closed reader.

## Compatibility checks

Run `python3 lib/tools/test_costs.py run --changed` before a commit. For relevant changes the
[selector](../../lib/tools/test_costs.py) includes the quick Pairs producer and transport tests.
The [wire tests](../../build/observability/test_pairs_wire.py) check the inventory and each digest against
the independently recorded release, then run the pinned checker with Python 3.11+ and jsonschema 4.
The [reader tests](../../build/observability/test_pairs_read.py) check actual HTTP successes and refusals
and follow an accepted handoff across worker closure. The viewer and Node are unnecessary.

Block an incompatible backend change and fix or revert it in Factory. Keep the last compatible
provider available while authorized. Respect denial and expiry through rollback. If a client
misreads a conforming answer, give its owner a minimal synthetic case.

An incompatible proposal needs an explicitly approved major version, separate route and bundle,
and a migration plan. Design coexistence first. Today's single permit and publication cannot serve
two versions. Keep v2 supported for authorized clients during migration. Retirement needs a separate
decision after consumers migrate.

## Changelog

- 25 December 2026 · The pinned v2 release passed 17 positive and 40 negative examples.
  Compatibility checks now cover simultaneous changes to both pins and the bundle, swapped
  refusal statuses and loss of a verified receipt. The API and provider are unchanged.
