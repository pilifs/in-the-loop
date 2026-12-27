# Campaign revocation · Q177

On 27 December 2026, I repeated the failing boundary from
[selective-review](campaign-rehearsal-lab-q113-results.md) with a smaller
fixture independent of LAB. The inputs were invented. Each experiment had
its own disposable journal, repository, stores, verifier and clock. The
[canonical writer](../../factory/campaign-admission.md) ran only in those
repositories. I left the ordinary writer and LAB's files unchanged.

## Before and after

At `3c51f04e3bcb`, removal of a campaign's exact grant left it active.
A new assignment succeeded. After a reviewed freeze and revocation in a
separate workshop, the writer accepted the return and moved the line once.

With [the change](../../factory/campaign-dispatch.md), the same controls
observed a pause. The assignment was refused. The return was blocked
before submission and settled as `never-sent`. The line stayed put.
I repeated the return with real workshop dispatch, both reads, independent
reports and a checked private receipt. A new signature did not release
the pause. After the dispatcher resumed and the whole was reviewed again,
the same contribution reached the disposable line exactly once.

## Ordering and recovery

| Intervention | Observation |
| --- | --- |
| Fail a generation check between the two changes in Work, then exit the client | Neither change persisted. The original selection and active phase survived. |
| Repeat the signed request, exit after Work committed and before the caller saw the answer | The reopened service saw an empty grant slot at generation two and a pause. Retrying returned the same ID with one pause. |
| Revoke one campaign before assignment | Both members of another campaign received their start. An ordinary delivery completed independently. |
| Revoke during work and immediately before private acceptance | Trial and acceptance stopped. A trial from before the pause was stale after resume. |
| Interrupt a recorded acceptance before its Git move and revoke | The private ref waited. Revalidation under a new grant completed the original move once. |
| Revoke while already paused and change manager | The old phase survived. The replacement needed refreshed protections, a new grant and a separate resume. An abandoned campaign stayed abandoned. |
| Revoke after submission as the writer takes its decision lock | No receipt or movement. The outstanding attempt settled as `refused`. A retry could not land it. |
| Reach expiry during final coverage | The writer refused and the line did not move. No automatic pause was added. |
| Interrupt immediately after the ref transaction | Revocation could not enter while the campaign lock was held. It succeeded after the interruption. Recovery found the one accepted receipt while paused. |

## Fault controls

I planted one fault per rule with independent in-memory substitutions in
[the quick tests](../../factory/test_campaign_revocation.py). Run
`2dc2a9e557f640afa93576d7acf7ebff` detected all five. The controls removed
the pause, reused an earlier grant during final coverage, reported an
accepted return as refused, skipped the resume check and ignored expiry.
The substitutions were removed. All seven tests passed in
`7abf7c6aef3444ac851ee1fad6a05f7a`.

## Remaining checks

This did not run LAB's full scenario or change its judge. A rehearsal
that replaces a revoked grant needs an explicit resume after the new
signature, also when changing managers. A never-sent freeze needs
settlement before a fresh freeze. The separate request for a correction
after two contributions fail together remains outside this change.
No operational campaign was enabled.

## First permission at consolidation

Ma-r found that at `3c4b6f8690000b24b4c5f5460b0b6897fad6788b` a workshop
could complete its private work without a grant and then have no way to
obtain the signature required for its first return. The operator could
only renew an earlier grant at this phase.

The focused check failed in `2933dbfaef19433ca9a2524f44ab4ca2` and
passed after the repair in `559299c138ee4f3ab1de6c8d7c800e4b`.
A separate workshop finished its private work without any grant.
The writer refused the return and the line did not move. The first
signature was then issued at consolidation. The same reviewed work
landed once. Closing before revocation left the campaign closed.
