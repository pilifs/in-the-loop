# Disposable session migration results

## Existing reader example

On 27 December 2026 the first Q106 reader comparison called
`factory.session_occurrence_fixture.exercise()` on an invented checkout under
the experiment limit. At `b34164ec7b4ecda67bf80b96908a186002114393` the call to
`Scene.archive` reached the plain Q101 planner and failed with
`AttributeError` because `ArchiveSource` has no `seek`. Both the fixture and
the protected source were already on the integrated base `1681d44ac4453fc9862e5108ab64692f17c11cfd`.
This is an outstanding compatibility issue in the existing example. It confers no
release or transfer authority. The Q106 consumer exercises the grant-bound writer
separately. Keep the old example out of switch evidence until its own check passes.
