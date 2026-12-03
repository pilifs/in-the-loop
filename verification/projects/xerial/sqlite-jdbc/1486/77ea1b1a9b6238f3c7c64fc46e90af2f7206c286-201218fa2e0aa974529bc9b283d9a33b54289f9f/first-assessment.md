# First assessment

fix: preserve SQL null bindings for null streams

Parent `77ea1b1a9b6238f3c7c64fc46e90af2f7206c286` and landed `201218fa2e0aa974529bc9b283d9a33b54289f9f`.

The source-only classifier recorded the following questions before measurement. [Frozen source and packaging evidence](routing.json)

- What does the change to shipped-runtime mean for callers of the shipped API? Consumer: callers of the shipped API. Method: `original-jvm`.
- Which source contract or test invocation changed? Consumer: upstream test authors. Method: `pinned-source`.

## Guided registration

The two nonnegative null-stream binds persist SQL NULL on landed; the parent writes an empty blob at length zero and throws at length one.

setBinaryStream(int,InputStream,int) with null at 0 and 1, empty and nonempty streams, and negative length. Close the JDBC writer after each transaction, reopen its on-disk database with Python sqlite3; record row id, nullness, storage type and length alongside bind exceptions.

Independent control. A non-null empty stream and a nonempty sentinel use the same setter and fixed independent reader.

Falsifier. A different bind or row observation, failure of a positive control or a reader still sharing the writer connection.

Evidence ceiling. Durable SQLite rows on the recorded native platform and reader.

The caller author had read the evaluator notes and setup decisions. The isolated classifier saw upstream sources and packaging.
