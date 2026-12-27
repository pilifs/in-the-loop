# A short write in a compressed restore

## Failure during close

On 27 December 2026 the reviewer exercised the disabled archive reader after
handoff of `022e48a2a6c65597c1d7e819a429d9d86641518f`. This revision was still
outside the writer line at `09cc04e2c443945972eccf5b9b5a9b18e3b9b551`.
No production loss was observed.

On Python 3.14.4 a 20,000-byte invented input stayed buffered until gzip closed.
The destination accepted the ten-byte header and failed on the first compressed
body write. The caller received the failure. Later, Python's buffer finalizer
tried to write through a dead reference to the gzip stream. The reviewer observed
16 unraisable `RuntimeError: lost gzip_file` errors across short writes, zero and
missing counts and output exceptions.

The earlier probes used empty or tiny inputs, or a large block that failed
during copying. None observed finalization after a failed buffer flush on close.

The [archive reader](../../factory/services/session_archive.py) now asks gzip
to drain the buffered input while the copy's error handler can still disconnect
the destination. The compressor uses `Z_NO_FLUSH` so this adds no synchronization
marker. The adapter's flush leaves the caller's stream alone. On failure, gzip
finishes cleaning up with no further writes to that stream.

## Comparison

The [new control](../../factory/test_session_archive.py) used Python 3.14.4, a
fresh directory store and a seeded 20,000-byte payload. After accepting the header,
the sink gave a short count, zero, no count or an I/O error. A collector watched
`sys.unraisablehook` through garbage collection. Against the submitted reader
the control observed four `lost gzip_file` errors. Against the revised reader
it observed none. The requested exception reached the caller in every case.
A new stream restored the exact input.

A separate controlled probe repeated four failures at four offsets for each
of 0, 20,000, 32,767, 32,768, 32,769 and 1,068,576 input bytes. All 96 failures
left the destination alone after its first failed write. No finalizer errors
were observed. Each successful restore matched the bytes of the original gzip
writer, decompressed to the original payload and read the source twice.
The path stayed disabled throughout.
