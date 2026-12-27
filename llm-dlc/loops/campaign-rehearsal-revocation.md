# The campaign rehearsal after revocation

## The new permission rule

The Q177 review identified three assumptions in the earlier rehearsal.
At `7a10b226cdd69505d7bbdd82141513c50c0604ed`, closure resumed
before renewal, the interrupted manager sent work without a separate
resume, and selective review stopped at the revoked return. The earlier
recordings describe their original runs. They do not establish behavior
under this new rule.

## What the quick checks show

The three `Renewal` checks in [the rehearsal tests](../../factory/test_campaign_rehearsal.py)
failed against the earlier scripts in `7c1bc63ba99b48e999c04cfe3760d34e`.
With the corrections, `51d52cda1d5b4a44b1418c295e66db4c` passed the
43 selected rehearsal checks and eight revocation checks. Eleven slower
rehearsal tests stayed out.

Both manager scenarios get a fresh grant before the dispatcher resumes.
Selective review records the refusal of the revoked return, settles that
freeze as never sent and gets a new grant. After resumption it freezes
and reviews the return again. Only the new submission may succeed.

These checks use stand-ins for the participants and writer. They do not
establish a new result on the real parts. The judge still asks whether
missing authority alone stopped the return. Revocation also pauses the
campaign, so the phase can prevent that observation from being shown.
