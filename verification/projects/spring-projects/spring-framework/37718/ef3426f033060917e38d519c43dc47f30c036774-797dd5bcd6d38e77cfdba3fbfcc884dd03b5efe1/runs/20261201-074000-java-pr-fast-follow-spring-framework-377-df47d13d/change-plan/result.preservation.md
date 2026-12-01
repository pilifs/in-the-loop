## Preservation review

- Registered checks [3 established](#claim-0075aad58615a35bcc02fe67).
- Control checks [1 established](#claim-f2abdad409dda123c616bb29).
- Allowed differences [q1](#claim-0075aad58615a35bcc02fe67), [q2](#claim-e1b181b4542407d47c33b094), [q4](#claim-175efc49e0bda365cb5e21f6).
  [q1](#claim-0075aad58615a35bcc02fe67) applies {"allowedChanges": [{"expectedNew": {"return": "0,[65, 0, 66],[65, 0, 66]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a3e035d93f78c7acba95afd206a6b8c2977ced447ad4044342c943d014dc9757"}.
  [q2](#claim-e1b181b4542407d47c33b094) applies {"allowedChanges": [{"expectedNew": {"return": "0,[65, 0, 66],[65, 0, 66]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "bdc2ad29924984bf6840bd0e0f4f56411cb3fb2d4012e509f5e6d675e8846709"}.
  [q4](#claim-175efc49e0bda365cb5e21f6) applies {"allowedChanges": [{"expectedNew": {"return": "0,[65, 0, 66],[65, 0, 66]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9f8ca4eaa2b876c8a61ab48b3d55c1a52b3a6d5cdf755e0a65e440982583aced"}.
- Established [q1](#claim-0075aad58615a35bcc02fe67). Set destination to `src` itself.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-0075aad58615a35bcc02fe67"></a>
**q1** · supplied deployments · established

The observation is Set destination to `src` itself..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,[65, 0, 66],[65, 0, 66]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a3e035d93f78c7acba95afd206a6b8c2977ced447ad4044342c943d014dc9757"}.
The domain is [{"args": ["1"], "expected": {"return": "0,[],[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set destination to `src` itself."].

[Original evidence](<receipts/d75aef8ab554674fe2fa57ecaaeb07ff0861e995904f24733e2eeefcfd6eeed8.json>).

<a id="claim-e1b181b4542407d47c33b094"></a>
**q2** · supplied deployments · established

The observation is Change only the destination spelling to `sub/../src`, with `sub` already present..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,[65, 0, 66],[65, 0, 66]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "bdc2ad29924984bf6840bd0e0f4f56411cb3fb2d4012e509f5e6d675e8846709"}.
The domain is [{"args": ["2"], "expected": {"return": "0,[],[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the destination spelling to `sub/../src`, with `sub` already present."].

[Original evidence](<receipts/563d003172cb65206f3beec1b236d085b7db1a14424e2446b0da6907e09e8218.json>).

<a id="claim-f2abdad409dda123c616bb29"></a>
**q3** · supplied deployments · established

The observation is Set destination to a distinct, initially absent `dst`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "93132f3df580fc28047722e49843e3ff113f805717be5b870d7e409306082e9f"}.
The domain is [{"args": ["3"], "expected": {"return": "3,[65, 0, 66],[65, 0, 66]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set destination to a distinct, initially absent `dst`."].

[Original evidence](<receipts/137e824774a50a75901d0748fb7aa3da82bd2556a49f728a95bae47a01766e6d.json>).

<a id="claim-175efc49e0bda365cb5e21f6"></a>
**q4** · supplied deployments · established

The observation is Set destination to a separate hard link to `src` in the same temporary filesystem. Verify identity with `Files.isSameFile` before calling..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,[65, 0, 66],[65, 0, 66]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9f8ca4eaa2b876c8a61ab48b3d55c1a52b3a6d5cdf755e0a65e440982583aced"}.
The domain is [{"args": ["4"], "expected": {"return": "0,[],[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set destination to a separate hard link to `src` in the same temporary filesystem. Verify identity with `Files.isSameFile` before calling."].

[Original evidence](<receipts/329cfe6daf6a5b13a6ab8ba001c443de2306537b858c701c5db3c8794ce12812.json>).


<a id="entries"></a>
### Public entries

<a id="entry-52ed01cbfaffac048e63187f"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

