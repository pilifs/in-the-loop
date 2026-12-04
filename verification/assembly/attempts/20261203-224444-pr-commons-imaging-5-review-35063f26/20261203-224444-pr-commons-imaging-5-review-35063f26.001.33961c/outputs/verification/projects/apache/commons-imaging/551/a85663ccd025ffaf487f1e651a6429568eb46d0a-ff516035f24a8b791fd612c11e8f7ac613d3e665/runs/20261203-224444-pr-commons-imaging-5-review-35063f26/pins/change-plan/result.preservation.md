## Preservation review

- Registered checks [5 established](#claim-a86fda83de79bcea713e6d94).
- Control checks [2 established](#claim-f3c20579a4d5b305d37df7b1).
- Allowed differences [q1](#claim-a86fda83de79bcea713e6d94), [q4](#claim-47bdbd805cdaafef8fdc1435), [q5](#claim-47bd3cc03afb1126489638fa), [q7](#claim-177f30d0680b9ebdbb12b6d4).
  [q1](#claim-a86fda83de79bcea713e6d94) applies {"allowedChanges": [{"expectedNew": {"return": "E(32,6000000000,ArithmeticException) calls=[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "857e7a58feb67d4b5b80773f9a120104dc1d54e05b2512d558319c5b35be15a9"}.
  [q4](#claim-47bdbd805cdaafef8fdc1435) applies {"allowedChanges": [{"expectedNew": {"return": "E(32,6000000000,ArithmeticException) calls=[] / E(32,6000000000,ArithmeticException)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2e633386c341302b97792bf71c941ff534b25c6d511c4f44561fc733c5f5a1d3"}.
  [q5](#claim-47bd3cc03afb1126489638fa) applies {"allowedChanges": [{"expectedNew": {"return": "size=0 add=true get(0)=x size=1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "94fc66d7f7b487f03b366da3a714c8bb8b1c54a2ac0e357f8416321452ebe403"}.
  [q7](#claim-177f30d0680b9ebdbb12b6d4) applies {"allowedChanges": [{"expectedNew": {"return": "E(32,3,none) calls=[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ce1eb2f003c53450d937d56443b843163875fa2d89e4c92cd61d4610857e7b66"}.
- Established [q1](#claim-a86fda83de79bcea713e6d94). Call array(3, factory, 2_000_000_000) with the recording factory. The width is accounting data. The actual array has three slots.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a86fda83de79bcea713e6d94"></a>
**q1** · supplied deployments · established

The observation is Call array(3, factory, 2_000_000_000) with the recording factory. The width is accounting data. The actual array has three slots..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "E(32,6000000000,ArithmeticException) calls=[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "857e7a58feb67d4b5b80773f9a120104dc1d54e05b2512d558319c5b35be15a9"}.
The domain is [{"args": ["array-overflow"], "expected": {"return": "E(32,1705032704,none) calls=[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call array(3, factory, 2_000_000_000) with the recording factory. The width is accounting data. The actual array has three slots."].

[Original evidence](<receipts/b01b30a84f30bc36f08cbf7d900c4f086a748d3f9ff5f8fa8d0fbbe2fa711605.json>).

<a id="claim-518a417e68ecc4fbcc7eddac"></a>
**q2** · supplied deployments · established

The observation is Repeat 551.1 changing only the declared width from 2,000,000,000 to 8. Keep count, limit, factory behavior and observations fixed..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "4d13e825628ecf1d7d06c7a2b8c3b7c96be7c95ef0268523bea4de4de7fd12cd"}.
The domain is [{"args": ["array-admitted"], "expected": {"return": "return=same length=3 calls=[3]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat 551.1 changing only the declared width from 2,000,000,000 to 8. Keep count, limit, factory behavior and observations fixed."].

[Original evidence](<receipts/e1a1e872c4147b215e839d98a3a0460acc3b0074c13cbe3f7456341c04eb7f49.json>).

<a id="claim-f3c20579a4d5b305d37df7b1"></a>
**q3** · supplied deployments · established

The observation is Call the unchanged intArray(8), then intArray(9). Record the first array and the second outcome..
The recorded intent is preserve, supplied by {"kind": "control", "record": "c1a04f199fa7e58e00b21437e2c6dd9d3c19eb792b34d26e4b47b71c0b25396c"}.
The domain is [{"args": ["int-boundary"], "expected": {"return": "int[8] allZero=true / E(32,9,none)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call the unchanged intArray(8), then intArray(9). Record the first array and the second outcome."].

[Original evidence](<receipts/bf610db416c9bf569348ef32b999a53c68f856f3c1e8a677de1b82a0a2e5b97b.json>).

<a id="claim-47bdbd805cdaafef8fdc1435"></a>
**q4** · supplied deployments · established

The observation is Regroup 551.1’s same 6,000,000,000 declared bytes as four slots of 1,500,000,000. Call array with a four-slot recording factory, catch the outcome, then call public check(4, 1_500_000_000)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "E(32,6000000000,ArithmeticException) calls=[] / E(32,6000000000,ArithmeticException)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2e633386c341302b97792bf71c941ff534b25c6d511c4f44561fc733c5f5a1d3"}.
The domain is [{"args": ["regrouped"], "expected": {"return": "E(32,1705032704,none) calls=[] / E(32,6000000000,ArithmeticException)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Regroup 551.1’s same 6,000,000,000 declared bytes as four slots of 1,500,000,000. Call array with a four-slot recording factory, catch the outcome, then call public check(4, 1_500_000_000)."].

[Original evidence](<receipts/5733da2cec5a0d4ad314c33b432539870a6797c9164bde78ca25287416dd9ba6.json>).

<a id="claim-47bd3cc03afb1126489638fa"></a>
**q5** · supplied deployments · established

The observation is Call Allocator.<String>arrayList(3). If it returns, read its initial size, append "x", then read index 0 and the final size..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "size=0 add=true get(0)=x size=1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "94fc66d7f7b487f03b366da3a714c8bb8b1c54a2ac0e357f8416321452ebe403"}.
The domain is [{"args": ["list-three"], "expected": {"return": "E(32,36,none)"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call Allocator.<String>arrayList(3). If it returns, read its initial size, append \"x\", then read index 0 and the final size."].

[Original evidence](<receipts/0a45b25547a7c9e0b9a2a09b5930a4a654ff743169439077fe4a7bbc546e8aa6.json>).

<a id="claim-87d754460b391b36dc8f9bac"></a>
**q6** · supplied deployments · established

The observation is Repeat 551.5’s list history with capacity 2..
The recorded intent is preserve, supplied by {"kind": "control", "record": "04c1f475b8a739fa852bb6bc2b062c6b9be3de97a2255928ec0e3afa93c07eef"}.
The domain is [{"args": ["list-two"], "expected": {"return": "size=0 add=true get(0)=x size=1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat 551.5’s list history with capacity 2."].

[Original evidence](<receipts/6e24dbdf61f77741c67d376a0d9e47fa576fc030853c26ed960fbd7bfb26997e.json>).

<a id="claim-177f30d0680b9ebdbb12b6d4"></a>
**q7** · supplied deployments · established

The observation is Call array(3, factory, 12). Read the exception’s request and limit in the same units as 551.1..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "E(32,3,none) calls=[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ce1eb2f003c53450d937d56443b843163875fa2d89e4c92cd61d4610857e7b66"}.
The domain is [{"args": ["array-over-limit"], "expected": {"return": "E(32,36,none) calls=[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call array(3, factory, 12). Read the exception’s request and limit in the same units as 551.1."].

[Original evidence](<receipts/9c3a136aba96c0e386647a5a1ad8943a2937c765744a5cbd55ee0cd4a2dc258e.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b43112366204e64cab85ba04"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

