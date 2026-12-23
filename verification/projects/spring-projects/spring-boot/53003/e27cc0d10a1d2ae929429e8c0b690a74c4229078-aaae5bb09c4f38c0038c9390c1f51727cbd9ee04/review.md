# Proof Workflow review

Spring Boot #53003 · Keep empty query options out of MongoDB connection strings

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows V03.1 to V03.4 are the brief’s. Rows V03.5 to V03.9 were added by this run and registered with them, before any measurement. V03.5 takes up the second text the brief describes under its setup and leaves outside its claims. The observations are of PropertiesMongoConnectionDetails in the two pinned module/spring-boot-mongodb archives, 4.0.11-SNAPSHOT, with the MongoDB driver 5.6.5 on Temurin 25.0.5+8. No client is created, no name is resolved and no connection is opened. The mongodb+srv protocol, whose parsing needs DNS, additional hosts, ports, encoded names and the SSL bundle are outside the rows. V03.9 covers its 20 inputs and none beside them.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `e27cc0d10a1d`.** The original JVM observation was `{"return": "text String(28)=mongodb://db.example/orders?; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null"}`.

**Landed revision `aaae5bb09c4f`.** The original JVM observation was `{"return": "text String(27)=mongodb://db.example/orders; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/e27cc0d10a1d2ae929429e8c0b690a74c4229078...aaae5bb09c4f38c0038c9390c1f51727cbd9ee04) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/53003) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V03.1

`U?` → `U`. Both give `orders`, the one-element host list `[db.example]` and a null replica set.

Leave the replica set unset. Read the exact string and parsed fields.

There are zero option pairs to introduce. Compare against the literal URI assembled from the supplied host and database.

Falsifier — A trailing delimiter on the merge, a missing path or a driver field inconsistent with the fixture.

Alternative implementation — A trailing delimiter on the merge, a missing path or a driver field inconsistent with the fixture.

Distinguishing public observation — Leave the replica set unset. Read the exact string and parsed fields. `U?` → `U`. Both give `orders`, the one-element host list `[db.example]` and a null replica set.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "text String(28)=mongodb://db.example/orders?; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "text String(27)=mongodb://db.example/orders; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

### Variation · V03.2

`U?` → `U`. The replica set remains null on both.

Set only the replica set name to three ASCII spaces.

Whitespace-only text supplies no usable replica set name. The blank input and absence should have the same effect.

Falsifier — A whitespace option or a delimiter survives on the merge, or this input differs from absence.

Alternative implementation — A whitespace option or a delimiter survives on the merge, or this input differs from absence.

Distinguishing public observation — Set only the replica set name to three ASCII spaces. `U?` → `U`. The replica set remains null on both.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "text String(28)=mongodb://db.example/orders?; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "text String(27)=mongodb://db.example/orders; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

### Control · V03.3

Both give `U?replicaSet=rs0`, database `orders` and required name `rs0`.

Set the replica set name to `rs0`.

One actual option requires a separator and the driver independently exposes the name.

Falsifier — A missing, doubled or misplaced delimiter, or a null or different required name.

Alternative implementation — A missing, doubled or misplaced delimiter, or a null or different required name.

Distinguishing public observation — Set the replica set name to `rs0`. Both give `U?replicaSet=rs0`, database `orders` and required name `rs0`.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "text String(42)=mongodb://db.example/orders?replicaSet=rs0; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set String(3)=rs0"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "text String(42)=mongodb://db.example/orders?replicaSet=rs0; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set String(3)=rs0"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

### Challenge · V03.4

On both, A keeps its first text and `rs0`. B loses the replica set on both. Its raw query is the empty string → null.

Keep the same details object. Obtain A with `rs0`, clear the name using `setReplicaSetName(null)` and obtain B. Reread A after B. Feed B’s text to `java.net.URI.create(...).getRawQuery()`.

An empty query and an absent query have different URI representations. A captured driver object should preserve its earlier values while the next call sees the new properties.

Falsifier — A changes, B retains the old option, or the merged raw query is present even though the parsed replica set is null.

Alternative implementation — The driver accepts the URI while the rendered text retains an empty query.

Distinguishing public observation — Keep the same details object. Obtain A with `rs0`, clear the name using `setReplicaSetName(null)` and obtain B. Reread A after B. Feed B’s text to `java.net.URI.create(...).getRawQuery()`. On both, A keeps its first text and `rs0`. B loses the replica set on both. Its raw query is the empty string → null.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "A: text String(42)=mongodb://db.example/orders?replicaSet=rs0; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set String(3)=rs0 | B after setReplicaSetName(null): text String(28)=mongodb://db.example/orders?; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null | A read again is unchanged: true | raw query of A String(14)=replicaSet=rs0, of B String(0)="} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "A: text String(42)=mongodb://db.example/orders?replicaSet=rs0; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set String(3)=rs0 | B after setReplicaSetName(null): text String(27)=mongodb://db.example/orders; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null | A read again is unchanged: true | raw query of A String(14)=replicaSet=rs0, of B null"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

### Challenge · V03.5

The query is `&authSource=authdb` → `authSource=authdb`. Both parse the same credential source, `authdb`.

Set the user name `user` and the authentication database `authdb`, and no password or replica set. Read the text, the parsed values, the credential and the generic URI’s raw query.

One real option needs one separator before it. The parent joins an empty first element to it with `&`. By its class file the driver skips an empty option.

Falsifier — The merge keeps a separator before the first option, drops `authSource`, or either side parses another credential source.

Alternative implementation — The change removes the question mark when there is no option and leaves the empty first option in front of a real one.

Distinguishing public observation — Set the user name `user` and the authentication database `authdb`, and no password or replica set. Read the text, the parsed values, the credential and the generic URI’s raw query. The query is `&authSource=authdb` → `authSource=authdb`. Both parse the same credential source, `authdb`.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "text String(52)=mongodb://user:@db.example/orders?&authSource=authdb; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null; credential of String(4)=user from String(6)=authdb; raw query String(18)=&authSource=authdb"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "text String(51)=mongodb://user:@db.example/orders?authSource=authdb; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null; credential of String(4)=user from String(6)=authdb; raw query String(17)=authSource=authdb"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

### Control · V03.6

Both give the query `replicaSet=rs0&authSource=authdb`, in that order, and parse both values.

The same user name and authentication database, with the replica set name `rs0`.

Two real options need one `?` and one `&`. The change concerns an absent first option only.

Falsifier — The order changes, a separator is missing or doubled, or either parsed value is lost.

Alternative implementation — The order changes, a separator is missing or doubled, or either parsed value is lost.

Distinguishing public observation — The same user name and authentication database, with the replica set name `rs0`. Both give the query `replicaSet=rs0&authSource=authdb`, in that order, and parse both values.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "text String(66)=mongodb://user:@db.example/orders?replicaSet=rs0&authSource=authdb; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set String(3)=rs0; credential of String(4)=user from String(6)=authdb; raw query String(32)=replicaSet=rs0&authSource=authdb"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "text String(66)=mongodb://user:@db.example/orders?replicaSet=rs0&authSource=authdb; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set String(3)=rs0; credential of String(4)=user from String(6)=authdb; raw query String(32)=replicaSet=rs0&authSource=authdb"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

### Control · V03.7

Both return the text `U?` as it was given.

Set the URI property itself to `U?`. The host and database properties stay set and are ignored.

An explicit URI goes to the driver’s constructor as it is, and the driver keeps the text it was given.

Falsifier — Either side changes the caller’s own text.

Alternative implementation — Either side changes the caller’s own text.

Distinguishing public observation — Set the URI property itself to `U?`. The host and database properties stay set and are ignored. Both return the text `U?` as it was given.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "text String(28)=mongodb://db.example/orders?; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "text String(28)=mongodb://db.example/orders?; database String(6)=orders; hosts size=1 / [0]=String(10)=db.example; required replica set null"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

### Challenge · V03.8

The texts differ → are the same. The driver objects and the client settings are equal on both. With `rs0` all three differ on both.

Compare Boot’s object for an unset replica set with `new ConnectionString(U)`: by text, by `equals`, and by the client settings each gives. Repeat with `rs0`.

By its class file `ConnectionString.equals` compares the parsed values and not the text, and `MongoClientSettings` is built from the parsed values.

Falsifier — The driver objects or the settings differ on the parent, or `rs0` makes no difference to them.

Alternative implementation — A test that compares driver objects or client settings would pass on the parent as well.

Distinguishing public observation — Compare Boot’s object for an unset replica set with `new ConnectionString(U)`: by text, by `equals`, and by the client settings each gives. Repeat with `rs0`. The texts differ → are the same. The driver objects and the client settings are equal on both. With `rs0` all three differ on both.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "without a replica set, against the text without a query: same text false, equal driver objects true, equal client settings true | with rs0, against the same: same text false, equal driver objects false, equal client settings false"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "without a replica set, against the text without a query: same text true, equal driver objects true, equal client settings true | with rs0, against the same: same text false, equal driver objects false, equal client settings false"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

### Challenge · V03.9

Texts as assembled: 4 → 20. On the parent 12 end in a bare `?` and 4 have an empty option before `authSource`. All 20 parse to the given values on both.

All 20 combinations of a replica set name (null, empty, three spaces, a tab, `rs0`), a user name or none, and an authentication database or none. Compare each text with one assembled from the inputs by the caller.

Of five names four are unusable, and of the four user and database combinations one gives an option. That is 4 × 3 = 12 inputs without an option, 4 × 1 = 4 with `authSource` alone and 4 with `rs0`.

Falsifier — A merged text differs from the assembled one, the parent’s counts differ, or an input parses to another value.

Alternative implementation — The change repairs null and the empty name of the landed tests, and not another blank name or a combination with authentication.

Distinguishing public observation — All 20 combinations of a replica set name (null, empty, three spaces, a tab, `rs0`), a user name or none, and an authentication database or none. Compare each text with one assembled from the inputs by the caller. Texts as assembled: 4 → 20. On the parent 12 end in a bare `?` and 4 have an empty option before `authSource`. All 20 parse to the given values on both.

Independent control — V03.3 — One actual option requires a separator and the driver independently exposes the name.

Independent control — V03.3

- **parent** · finite original JVM · matched. {"return": "20 inputs; text as assembled from them 4, a question mark and nothing after it 12, an empty option before the first 4, anything else []; database, host and replica set parsed as given 20"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)
- **fix** · finite original JVM · matched. {"return": "20 inputs; text as assembled from them 20, a question mark and nothing after it 0, an empty option before the first 0, anything else []; database, host and replica set parsed as given 20"} [Evidence](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/observations.json)

## Preservation and coverage

Registered controls include V03.3, V03.6, V03.7.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 11.4 minutes after submission.

[`20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d` job specification](../../../../../jobs/2026/12/23/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d.json)

[Execution record and original classpath](runs/20261223-074150-boot-v03-v04-mongodb-v03-dfc1655d/execution.json)

examples/615-boot-compose-postgres-database/caller/PublicCaller.java (as of b1dedc72c398) pairs a connection detail with a second reader, the PostgreSQL driver. That pairing is kept with the MongoDB driver and java.net.URI as the readers, and the original text is kept beside the parsed values. No Compose service, file, observation or verdict of it is reused. Recorder.java is byte-identical to the one of Spring Boot #52179’s caller, registered at 94c1a335194c. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
