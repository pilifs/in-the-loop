## Preservation review

- Registered checks [3 established](#claim-8e3f1da2e9f7b38ba7c04c66).
- Control checks [1 established](#claim-d44e1c0cc5684864bbd095c7).
- Allowed differences [q1](#claim-8e3f1da2e9f7b38ba7c04c66), [q2](#claim-cb6ad718848d1b20ab15eece), [q3](#claim-d44e1c0cc5684864bbd095c7), [q4](#claim-2eecbe7d51056a127f9f29f9).
  [q1](#claim-8e3f1da2e9f7b38ba7c04c66) applies {"allowedChanges": [{"expectedNew": {"return": "[a/b, 0]|[a/b]|true|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "6b1373c1b44382066e376bcdb4cbb32d0a01a43e2a13d2208bc0000c211f4290"}.
  [q2](#claim-cb6ad718848d1b20ab15eece) applies {"allowedChanges": [{"expectedNew": {"return": "[a/b]|[a/b, 0]|false|false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "01609127f2acc81985603a7d46744269b16a8b0ea181b54455947579d8b2c946"}.
  [q3](#claim-d44e1c0cc5684864bbd095c7) applies {"allowedChanges": [{"expectedNew": {"return": "[abc]|[ab]|false|false"}, "input": 0}]}. Source {"kind": "control", "record": "026460122ab2bf9f79358a3e50c2c00bd5e3964ed05b7b78a3e8f927737153bd"}.
  [q4](#claim-2eecbe7d51056a127f9f29f9) applies {"allowedChanges": [{"expectedNew": {"return": "[~x]|[~x]|true|true,true|false"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9847550ebfd76ed0bfc26310a526dbdc7a84546b765de017529e9658cd857fdb"}.
- Established [q1](#claim-8e3f1da2e9f7b38ba7c04c66). Long pointer startsWith short pointer
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-8e3f1da2e9f7b38ba7c04c66"></a>
**q1** · supplied deployments · established

The observation is Long pointer startsWith short pointer.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[a/b, 0]|[a/b]|true|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "6b1373c1b44382066e376bcdb4cbb32d0a01a43e2a13d2208bc0000c211f4290"}.
The domain is [{"args": ["1"], "expected": {"return": "[a/b, 0]|[a/b]|true|absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Long pointer startsWith short pointer"].

[Original evidence](<receipts/92893f0e4ff9ed3809f616e7ca4d240f7723762eea291d6a0402e8135a47255b.json>).

<a id="claim-cb6ad718848d1b20ab15eece"></a>
**q2** · supplied deployments · established

The observation is Reverse only the receiver and argument pointers..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[a/b]|[a/b, 0]|false|false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "01609127f2acc81985603a7d46744269b16a8b0ea181b54455947579d8b2c946"}.
The domain is [{"args": ["2"], "expected": {"return": "[a/b]|[a/b, 0]|false|absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the receiver and argument pointers."].

[Original evidence](<receipts/275ec59969c50d520ecb0d31051197ea4aa9ea6d188d184a8d4d4b9b399010bd.json>).

<a id="claim-d44e1c0cc5684864bbd095c7"></a>
**q3** · supplied deployments · established

The observation is On both revisions compile /abc and /ab and read the first matching property of each..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[abc]|[ab]|false|false"}, "input": 0}]}, supplied by {"kind": "control", "record": "026460122ab2bf9f79358a3e50c2c00bd5e3964ed05b7b78a3e8f927737153bd"}.
The domain is [{"args": ["3"], "expected": {"return": "[abc]|[ab]|false|absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On both revisions compile /abc and /ab and read the first matching property of each."].

[Original evidence](<receipts/0a722871025df6de5056d89735ed22747987e344c1028c1ccdbfa72262c2a1a9.json>).

<a id="claim-2eecbe7d51056a127f9f29f9"></a>
**q4** · supplied deployments · established

The observation is On the landed pin compare /~0x and /~x in both directions. On both pins first read their property strings and their equals result..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[~x]|[~x]|true|true,true|false"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9847550ebfd76ed0bfc26310a526dbdc7a84546b765de017529e9658cd857fdb"}.
The domain is [{"args": ["4"], "expected": {"return": "[~x]|[~x]|true|absent|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the landed pin compare /~0x and /~x in both directions. On both pins first read their property strings and their equals result."].

[Original evidence](<receipts/5172e3c1120c1b0d16be24258aaa65c7195c241403484d300de42b5e37ce1ece.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b0db2ea16e11bc69057e91c1"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

