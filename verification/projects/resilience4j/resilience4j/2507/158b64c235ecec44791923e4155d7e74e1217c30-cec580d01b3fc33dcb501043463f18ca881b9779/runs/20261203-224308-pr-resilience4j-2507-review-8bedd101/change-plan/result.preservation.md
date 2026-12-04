## Preservation review

- Registered checks [5 established](#claim-0c1cce848b171815be46ddef).
- Control checks [2 established](#claim-1db0e9aaa5fb2cfadcf92841).
- Allowed differences [q1](#claim-0c1cce848b171815be46ddef), [q2](#claim-cf5a1ed82298a93827a4dd49), [q4](#claim-ab9d30caaf4a61bffb009c72), [q5](#claim-743c5ee6f173c2ec37f1348f), [q7](#claim-e539e91cfb8a2bea2b7ef9c5).
  [q1](#claim-0c1cce848b171815be46ddef) applies {"allowedChanges": [{"expectedNew": {"return": "pre=10[A] base=10[A] child=50[ABC] same=false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f5646fb2ec7e65043321e6100844dbb23b5b40a9c8995e452f429ecfda80dd60"}.
  [q2](#claim-cf5a1ed82298a93827a4dd49) applies {"allowedChanges": [{"expectedNew": {"return": "pre=10[A] base=10[A] child=50[ACB] same=false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3180914df454f259fe5a0db7174abca5afec6d8a3753b9c87d01a64c17ed00cf"}.
  [q4](#claim-ab9d30caaf4a61bffb009c72) applies {"allowedChanges": [{"expectedNew": {"return": "base=10[A] first=50[ABC] sibling=10[AD] allDistinct=true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4e40ca03219cbb94f0f78a18c53a785ef55faa89ad2ab2ec4b8735a1b3d2464f"}.
  [q5](#claim-743c5ee6f173c2ec37f1348f) applies {"allowedChanges": [{"expectedNew": {"return": "first=IAE baseMaxCore=4/2 base=10[A] retry=4/2,10[A],distinct"}, "input": 0}]}. Source {"kind": "selected claim", "record": "0a5fa5af34cd4cf7f06218b432dfb525ddc2a1870066be91ca528459b114fe49"}.
  [q7](#claim-e539e91cfb8a2bea2b7ef9c5) applies {"allowedChanges": [{"expectedNew": {"return": "once=10[AB] base=10[A] first=10[ABB] second=10[ABB] firstIsSecond=true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3ed45bcd20528a95ca5f24ecf4b2ee018a0542d3f864d41d32afabe7ac77b6d9"}.
- Established [q1](#claim-0c1cce848b171815be46ddef). Starting from the retained base, call d = from(base).queueCapacity(50).contextPropagator(B,C). Snapshot the base before d.build(). Build once and read base and child.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-0c1cce848b171815be46ddef"></a>
**q1** · supplied deployments · established

The observation is Starting from the retained base, call d = from(base).queueCapacity(50).contextPropagator(B,C). Snapshot the base before d.build(). Build once and read base and child..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "pre=10[A] base=10[A] child=50[ABC] same=false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f5646fb2ec7e65043321e6100844dbb23b5b40a9c8995e452f429ecfda80dd60"}.
The domain is [{"args": ["q1"], "expected": {"return": "pre=50[A] base=50[ABC] child=50[ABC] same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Starting from the retained base, call d = from(base).queueCapacity(50).contextPropagator(B,C). Snapshot the base before d.build(). Build once and read base and child."].

[Original evidence](<receipts/0e6b6ff385ffb7f2023c7d013b6a3672e37b2c8bc96ea932f9182285733a329f.json>).

<a id="claim-cf5a1ed82298a93827a4dd49"></a>
**q2** · supplied deployments · established

The observation is Repeat row 1 on a fresh fixture. Reverse only the two arguments of the instance overload to contextPropagator(C,B)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "pre=10[A] base=10[A] child=50[ACB] same=false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3180914df454f259fe5a0db7174abca5afec6d8a3753b9c87d01a64c17ed00cf"}.
The domain is [{"args": ["q2"], "expected": {"return": "pre=50[A] base=50[ACB] child=50[ACB] same=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat row 1 on a fresh fixture. Reverse only the two arguments of the instance overload to contextPropagator(C,B)."].

[Original evidence](<receipts/2d2723ce43a3aff6b391a2a9c06ae86dbd989a4a36cb5c099a57c30c635ca24a.json>).

<a id="claim-1db0e9aaa5fb2cfadcf92841"></a>
**q3** · supplied deployments · established

The observation is Keep the same base. Construct the child independently with custom(), the same explicit settings, queue 50 and one contextPropagator(A,B,C) call. Snapshot the base before and after building the child..
The recorded intent is preserve, supplied by {"kind": "control", "record": "727d35a6a6ee01be9d0badb8f735f10d5de130ffd578b00eae8c07b26a73a7a1"}.
The domain is [{"args": ["q3"], "expected": {"return": "pre=10[A] base=10[A] child=50[ABC] same=false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the same base. Construct the child independently with custom(), the same explicit settings, queue 50 and one contextPropagator(A,B,C) call. Snapshot the base before and after building the child."].

[Original evidence](<receipts/f6a3a800c827dc09c645c1ac7c84bdfe46d528e341f19e9804995bb094fa90dd.json>).

<a id="claim-ab9d30caaf4a61bffb009c72"></a>
**q4** · supplied deployments · established

The observation is Complete row 1. Retain its child as first. From the same base build sibling = from(base).contextPropagator(D).build(). Read base, first and sibling again, in that order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "base=10[A] first=50[ABC] sibling=10[AD] allDistinct=true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4e40ca03219cbb94f0f78a18c53a785ef55faa89ad2ab2ec4b8735a1b3d2464f"}.
The domain is [{"args": ["q4"], "expected": {"return": "base=50[ABCD] first=50[ABCD] sibling=50[ABCD] allSame=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Complete row 1. Retain its child as first. From the same base build sibling = from(base).contextPropagator(D).build(). Read base, first and sibling again, in that order."].

[Original evidence](<receipts/f6e51835e98c66f44086658a980ceb0add73560ba0a83549712562281854ee43.json>).

<a id="claim-743c5ee6f173c2ec37f1348f"></a>
**q5** · supplied deployments · established

The observation is On a fresh base call from(base).coreThreadPoolSize(5).build(). Catch the build exception, read base max/core and queue/list, then try from(base).build() with no overrides. Read its settings if it succeeds..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "first=IAE baseMaxCore=4/2 base=10[A] retry=4/2,10[A],distinct"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "0a5fa5af34cd4cf7f06218b432dfb525ddc2a1870066be91ca528459b114fe49"}.
The domain is [{"args": ["q5"], "expected": {"return": "first=IAE baseMaxCore=4/5 base=10[A] retry=IAE"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a fresh base call from(base).coreThreadPoolSize(5).build(). Catch the build exception, read base max/core and queue/list, then try from(base).build() with no overrides. Read its settings if it succeeds."].

[Original evidence](<receipts/1be42311237ec0b57488c092144abc45d56f0d31c9558d87a54d346aebfa5945.json>).

<a id="claim-666fd52983a0e9017d12a65a"></a>
**q6** · supplied deployments · established

The observation is Keep a valid base. Configure a second custom() builder from scratch with the base settings except core 5 and max 4. Record whether its setters finish, which exception build() throws and the retained base state..
The recorded intent is preserve, supplied by {"kind": "control", "record": "88f722a88418742c161c8dd006caf4aefc4010af522f1ec56e537a19fe6185fc"}.
The domain is [{"args": ["q6"], "expected": {"return": "setters=ok build=IAE baseMaxCore=4/2 base=10[A]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep a valid base. Configure a second custom() builder from scratch with the base settings except core 5 and max 4. Record whether its setters finish, which exception build() throws and the retained base state."].

[Original evidence](<receipts/2cd2e2939c87c1543a3eb1e52236604e8fec7bc33ac66faf762d23c4adf9c1d0.json>).

<a id="claim-e539e91cfb8a2bea2b7ef9c5"></a>
**q7** · supplied deployments · established

The observation is On a fresh base set d = from(base).contextPropagator(B). Build once, retain first and snapshot its list. Without another setter call, build second on the same d. Re-read base, first and second..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "once=10[AB] base=10[A] first=10[ABB] second=10[ABB] firstIsSecond=true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3ed45bcd20528a95ca5f24ecf4b2ee018a0542d3f864d41d32afabe7ac77b6d9"}.
The domain is [{"args": ["q7"], "expected": {"return": "once=10[AB] base=10[ABB] first=10[ABB] second=10[ABB] firstIsSecond=true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a fresh base set d = from(base).contextPropagator(B). Build once, retain first and snapshot its list. Without another setter call, build second on the same d. Re-read base, first and second."].

[Original evidence](<receipts/35f89aded007090b2955cc0e52c72f8e96a4875aba3def872a10e3634a7cb02c.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8b2fbb6553408c6f69536e20"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

