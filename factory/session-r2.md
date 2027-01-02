# The private R2 store for session cuts

[The adapter](../build/publication/sessions/session_archive_r2.py) carries out the [session archive's](session-archive.md) reads and conditional writes as requests
to R2's S3 API. **It is off.** Nothing selects it, and it can't open a connection by itself. It reads no credential file and no environment
variable. The caller hands over the routing, the keys and the connection. No request has ever gone to R2 with it.

All checks run against [a stand-in](../build/publication/sessions/session_r2_fixture.py) on this machine. It is this repository's reading of the protocol and no evidence
about R2. [What R2 still has to show](#what-r2-has-to-show-first) comes before any private trial.

## Exercise it

```sh
python3 factory test run factory/test_session_archive_r2.py
```

The tests use invented bytes, a fresh home and caches, and no network address. Once started, the stand-in is a process of its own that keeps
its objects in one folder. Clients in other processes reach it through a Unix socket.

## What a request is bound to

- `Private` names the approved [layout](../build/publication/sessions/session_archive_store.py), the repository, the endpoint, a reading key and, only for a writer,
  a second key for writing. A bucket of the originals or the public logs is refused, and so is any host other than a private R2 endpoint.
- An object `store` says which repository, destination, environment, generation, bucket and access class the bucket is for. The adapter reads
  it first. If it is missing or different, no other request follows. `prepare` writes it once, and only into an empty bucket.
- Object names contain the digest of the same facts. A request for another repository, store or stream, or with the wrong duty, sends nothing.
- Only a TLS connection to the configured host is used. Each request takes a slot of the
  [host's transfer limit](../llm-dlc/specification.md#transfer-and-storage) and is refused by its signature after at most 60 seconds.

There is no delete, no write without a condition and no other store to fall back to.

## Owners and the pointer

R2 checks a condition only on the object it writes. A lease for the whole store can't be enforced there. So **an owner holds one stream**.
`Writer.claim(seconds, request)` takes over the stream of that request.

1. A claim replaces the stream's pointer against the version it read. It keeps the head and raises the owner generation. The pointer has
   a new version from then on, and `If-Match` with the old one fails at the store. That stops an earlier owner in any process, also after a restart.
2. Each pointer change has a sequence number and a fresh nonce. After the change, a create-only record `moves-…` keeps the whole pointer.
   A read compares the pointer with its record and asks for the next one. A new process finds a removed or older pointer that way.
3. If an owner stops between a change and its record, readers get a retry. The next claim writes the record and goes on.
4. Every write is signed to end with the lease. The writer also checks its own clock and the archive's permission right before it sends.

Parts, cuts and receipts are created only if absent and are read back in full. An owner who was replaced can still create them until its lease
ends. That moves no pointer, and every reader checks them in full.

A version is the store's own token. It is sent back as it came and never compared with a digest. An inherited object is read again in full.

## What may happen next

| The writer gets | It means | Next |
| --- | --- | --- |
| `Denied` | Wrong store, key, duty, repository or permission | Stop. Trying again changes nothing |
| `Conflict` | Another owner, a lease that ended, or a pointer that disappeared, went back or differs from its record | Claim again. If the claim says the same, stop and hand back |
| `LostReply` | A write may have arrived | The same request again. It reads what is there before it writes |
| `Retry` | Nothing was stored, or a read failed | The same request again, after `after` seconds if the store named a time |
| `Gap` | An answer that proves nothing, or a condition the store doesn't support | Stop until the cause is known |

The adapter doesn't wait or repeat by itself.

## Prevented here, or only noticed

| Case | With the stand-in | What it needs from R2 |
| --- | --- | --- |
| An owner who was replaced writes late | Prevented by the changed version | `If-Match` checked in the same step as the write |
| A lease ended and nobody took over | Prevented. The stand-in checks the deadline where it writes | The same. A store may check the deadline only when a request arrives |
| A pointer was removed or put back from outside | Noticed at the next read or claim, not prevented | The records stay, and nobody else can write or delete |
| The same, right after a move that has no record yet | Not noticed. That move was never reported as done, and the same request makes it again | The store keeps the pointer |
| An old owner writes right after such a rollback | Noticed by the record. The pointer has already changed | Nobody else can put an old version back |
| Pointer and records were rolled back together | Not noticed in the bucket | The [ITL journal](session-events.md) has to be compared with it |
| Permission was withdrawn after the last check | The write can still arrive. Readers are refused | A permission check at the store |

If R2 checks the deadline only on arrival, a write of the last owner can land after its lease. A successor then either sees that move or has
already prevented it. No move is lost, but the lease has not held to the second.

**Strict expiry needs one of two things that aren't here.** Either the store checks the deadline in the step in which it writes. Or a trusted,
durable authority holds the pointer that counts, so that a late result can no longer advance it. A service that only checks the time and sends one
write after the other isn't enough, because its write can still take effect late in R2.

Such an authority would also decide on permission at that moment, and an old version put back into the bucket wouldn't count. It is a new service with
a new permission, so it is the user's decision. **Until that is settled, writes to R2 stay off.**

## What R2 has to show first

Nobody looked these up online in this round. Check each in R2's current documentation, then in the trial.

- `If-Match` and `If-None-Match: *` on a `PUT` hold when two machines write at once. A read right after a write shows it everywhere.
- A signature in the query string covers the condition headers and `Content-MD5` for a `PUT`. The store refuses it after its deadline.
  Find out whether that is checked on arrival or at the write, and how far the clocks may differ.
- The same `ETag` never names other bytes, and a replaced pointer never gets an old one back.
- What a missing object with `If-Match`, a refused key, a missing bucket and a rate limit look like. A claim and a move write the same pointer
  shortly after each other, which a limit per object can slow down.
- Every reply to a read names its length. Without one the adapter asks for a retry.
- Lists are sorted, complete and say how many names a page has.
- Whether a writing key can be kept from deleting and overwriting. If it can't, creating without replacing is this adapter's habit and no
  property of the bucket. A lock on the bucket would be a retention rule and needs the user's decision.

## Checklist for a private trial

Not requested and not prepared. Only the user can start one, with invented cuts only.

1. **Configuration.** One new, empty bucket, not shared with originals, restricted material or public logs. No domain, `r2.dev` address, Worker
   binding, lifecycle rule or copy job. A layout with its own destination, environment and generation.
2. **Separate duties.** Two keys for this bucket alone, one that reads and one that writes. The observer gets the first. Agents get neither.
   A person supplies `lambda: http.client.HTTPSConnection(host, timeout=30)` in the trial's own script.
3. **Limits.** Isolated home, journal, state and caches. The host's transfer limit stays in force. Decide the number of requests beforehand.
4. **Go through.** `prepare`, one claim, two appends, both restores, and an interruption on each side of the pointer with a second machine
   finishing it. Compare with an independent copy of the bytes.
5. **Refusals to see.** The reading key writes. A key asks for another bucket. The generation is wrong. An object exists already. A version is old.
   The pointer is missing. A signature ran out. The deadline passes during a slow upload. A replaced owner writes. Two machines race, many times.
   More than one page of names. Too many writes to one pointer.
6. **Evidence.** For each request the time, class, method, status, error code and size. No key, host, signature or content.
7. **Hand back.** At any difference stop, start nothing new and leave the objects. The user revokes both keys and decides what happens to the bucket.
   If a pointer is wrong, its last record has the full text. Putting it back is the user's step, too.

A trial is no switch. The [release decisions](session-readers.md#how-to-supply-the-inputs) and the move itself stay where they are.

## Cost

An append of one small part takes 22 requests at the first cut and 142 at the fortieth. The number grows with every earlier part, as in the rehearsal.
[Measured counts](../llm-dlc/loops/ink-q176-results.md#requests)
