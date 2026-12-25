# Local adapters

`itl-adapters` separates source history and foreground execution from event
recording. It has no dependency on the engine, project schemas or CLI. A
consumer can choose features with `default-features = false`. This crate
enables all three by default.

| Feature | Interface | Runtime |
| --- | --- | --- |
| `git` | `git::root`, `git::resolve`, `git::log`, `git::merged`, `git::ranges`, `git::messages`, `git::file`, `git::changed_files` | Unix and Git 2.43 or later |
| `jj` | `jj::resolve`, `jj::workspace`, `jj::predecessors` | Includes `git` and requires an existing local jj repository |
| `harness` | `harness::kind`, `harness::run`, `harness::run_with_env`, `harness::run_with_stdout` | Single-threaded Linux process, `libc` |

## Local history

Pass a working directory and an explicit revision. Git accepts `HEAD`,
`HEAD~N`, `HEAD^N` or a commit ID. A unique prefix of at least seven hexadecimal digits works too. The log returns 1 to
100,000 reachable commits in Git's default traversal order, starting at
the tip and stopping at the requested limit. Each record contains only
the full object ID and its ordered parent IDs. A shallow clone stops at
its local boundary and retains parent IDs beyond it. An unavailable
revision or an unborn HEAD returns an error. A commit alone establishes
no link to an agent.

`git::merged` returns a commit and, if it is a merge, the commits that it brings in. `git::messages` reads the
messages of given commits and when each was made. A message says whatever its author wrote.

`git::ranges` verifies up to 256 pairs of full IDs at a time, in input order.
A successful result lists every commit reachable from the head and outside the base history,
parents before children. The base must be an ancestor. The reader uses local parent IDs only
and never fetches. A missing endpoint, incomplete walk, unrelated base or exhausted budget
leaves that range unresolved. One range can hold 4,096 commits and one batch up to 16,384.
A failed combined walk is retried in smaller batches so one very large branch cannot hide
a short independent range. `git::outside` lists up to 128 candidate ancestors outside known landed
histories. Only a verified range establishes membership for [commit reviews](../cli/README.md#see-who-reviewed-a-change).

For an explicit content comparison, `git::file` takes the resolved commit ID,
a literal repository-relative path and a byte limit. It checks the tree entry
for a regular file and reads the raw blob with no checkout filters.
`git::changed_files` takes the resolved commit and a fingerprint function.
It compares each parent with the commit using NUL-delimited raw tree differences,
then checks sizes and reads distinct regular blobs in one `cat-file` process.
Each path retains its parent ID and its original bytes. Oversized files have
no fingerprint. A missing object or exceeded aggregate limit fails the lookup.

The reader calls fixed Git plumbing commands. It disables lazy fetches,
transports, bundle addresses, optional locks, hooks, the filesystem monitor,
pagers, replacement objects and grafts. It discards inherited Git overrides
and subprocess diagnostics. A caller supplies trusted tools through absolute
PATH entries.

A Git without `GIT_NO_LAZY_FETCH`, such as 2.43.0, starts a fetch when a partial
clone lacks an object. The closed transports refuse it before it contacts anything
or changes a file. The lookup fails just as it does on a newer Git.

For colocated jj use `@`, `@-` or a unique lowercase commit or change ID prefix of at
least four characters. The reader requires one saved revision in a registered
colocated checkout with a local `.jj/repo` directory. It runs `jj log` with
`--ignore-working-copy --at-operation=@`, then reads that exact object
through Git. It neither snapshots unsaved files nor merges operations.
Use a trusted local repository. The jj binary still loads its repository
settings and may maintain internal caches.

For a secondary checkout or an internal Git store, `jj::workspace` verifies the saved checkout,
the owner’s repository, the Git store and the exact root in `jj workspace list`. A repository
with a config ID must have its matching local registration. Fresh repositories without an ID
need no setup. A missing or ambiguous saved parent stops relative resolution. A full object ID
still works in a merge working copy. A linked Git
worktree must also appear in Git’s own worktree list. `jj::predecessors` reads only the specified
object’s direct edges from `jj evolog`, with its operation ID. Both readers ignore the working
copy, pin the operation selector and refuse project-local jj configuration files.
`git::objects` checks a bounded batch of full IDs against local commits. `git::writer_refs`
and `git::writer_chain` identify the control and journal history used to verify a line replacement.

## Foreground execution

Call `run` from the main thread before starting other threads. The child
inherits the terminal, standard streams, environment and working directory.
Use `run_with_env` to override specific environment entries for the child and its descendants.
The program and arguments are passed as native OS strings. The adapter
records nothing. The optional label from `kind` is `codex`, `claude` or
`other`, based on the executable basename alone.

The wrapper waits for the direct child, forwarding SIGINT and SIGTERM
addressed to the wrapper. Terminal Ctrl-C already reaches the foreground
group. The caller gets the child's exit status, including termination by a
signal, and decides how to surface it. An executable that fails to start
returns an I/O error.

For a noninteractive program, `run_with_stdout` pipes the child's stdout
through a bounded relay. The caller receives the exit status and a separate
result containing the bytes or a capture error. Linux `poll` watches the
signal descriptor alongside the readable pipe or writable output. The relay
never changes the caller's descriptor flags. It continues forwarding above
the capture limit. A descendant retaining the write end after the child
exits makes the recording incomplete. A closed downstream pipe can interrupt
the producer. Consume the output promptly and keep it private.
