# sqlite-jdbc-1486 calibration review

**Covered.** The independent reader reopened both databases. A null stream of length zero became an empty BLOB on parent. Length one raised NullPointerException at bind and left no row. Landed committed SQL NULL at both lengths. Both pins preserved the BLOB controls and rejected negative length.

The SQLite JDBC three-argument binary-stream setter as observed by a second database reader. [Upstream pull request](https://github.com/xerial/sqlite-jdbc/pull/1486)

Parent `77ea1b1a9b6238f3c7c64fc46e90af2f7206c286` and landed `201218fa2e0aa974529bc9b283d9a33b54289f9f`.

**Remaining obligation.** Only the binary InputStream setter on the recorded platform and native versions.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Close the JDBC writer after each transaction, reopen its on-disk database with Python sqlite3; record row id, nullness, storage type and length alongside bind exceptions.

Added a separate read-only database process and retained the database image in the observation.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

| Revision | Original driver | Native SQLite | Independent SQLite | Platform |
|---|---|---|---|---|
| parent | 3.53.4.1-SNAPSHOT | 3.53.4 | 3.46.1 | Linux/amd64 |
| fix | 3.53.4.1-SNAPSHOT | 3.53.4 | 3.46.1 | Linux/amd64 |

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-202000-guided-java-pr-calib-sqlite-jdbc-1486-c44a79be](../../../../../jobs/2026/12/03/20261203-202000-guided-java-pr-calib-sqlite-jdbc-1486-c44a79be.json) | passed | 42.4 |

## Readbacks

- [observations.json](runs/20261203-202000-guided-java-pr-calib-sqlite-jdbc-1486-c44a79be/observations.json)

[Proof Workflow report](review.md)

## Suggested refinement

Require an independent post-close query whenever immediate null or empty values are ambiguous.
