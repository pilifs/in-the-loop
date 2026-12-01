## Preservation review

- Registered checks [4 established](#claim-89e25a7fbdc69e44ccbe7af0).
- Control checks [1 established](#claim-e3f0997d847d1ee7dc6e1b4e).
- Allowed differences [q1](#claim-89e25a7fbdc69e44ccbe7af0), [q2](#claim-923dbf719ab77ae2c9fcbaa7), [q4](#claim-20efbf2ac4199f4609774433).
  [q1](#claim-89e25a7fbdc69e44ccbe7af0) applies {"allowedChanges": [{"expectedNew": {"return": "H\nA\nB\n"}, "input": 0}]}. Source {"kind": "selected claim", "record": "4d55c0d5ff12c30bb10193323876421b5eab0ed7847e8c470e22a6c46ee59090"}.
  [q2](#claim-923dbf719ab77ae2c9fcbaa7) applies {"allowedChanges": [{"expectedNew": {"return": "H\nB\nA\n"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f51de2b16cc585a0f3561c8df8c82050df9b99f49787a2854eb0c376f8678d09"}.
  [q4](#claim-20efbf2ac4199f4609774433) applies {"allowedChanges": [{"expectedNew": {"return": "H\nA\nB\n"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3679c0cb5b715b0b0fbb1628d35cc27497794db2781aae4ab314205438cece6f"}.
- Established [q1](#claim-89e25a7fbdc69e44ccbe7af0). Create a previously nonexistent file, write A then B
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-89e25a7fbdc69e44ccbe7af0"></a>
**q1** · supplied deployments · established

The observation is Create a previously nonexistent file, write A then B.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "H\nA\nB\n"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "4d55c0d5ff12c30bb10193323876421b5eab0ed7847e8c470e22a6c46ee59090"}.
The domain is [{"args": ["1"], "expected": {"return": "A\nB\n"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Create a previously nonexistent file, write A then B"].

[Original evidence](<receipts/7a14b03221de7059af43e44a2a6c9ee2163dc1fb694cc126ba8d337a8e880c35.json>).

<a id="claim-923dbf719ab77ae2c9fcbaa7"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two data writes to B then A.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "H\nB\nA\n"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f51de2b16cc585a0f3561c8df8c82050df9b99f49787a2854eb0c376f8678d09"}.
The domain is [{"args": ["2"], "expected": {"return": "B\nA\n"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two data writes to B then A"].

[Original evidence](<receipts/7ab9d003ab95993c5950d78ad12a5fafa291cd50ef9580b4b47d71146a4fcad1.json>).

<a id="claim-e3f0997d847d1ee7dc6e1b4e"></a>
**q3** · supplied deployments · established

The observation is Prepopulate the path with X followed by LF; leave append=true.
The recorded intent is preserve, supplied by {"kind": "control", "record": "aa0283fd498672f03448174e4c9ac0fa8ec6c8294c74adf8cf13060f4c242ecb"}.
The domain is [{"args": ["3"], "expected": {"return": "X\nA\nB\n"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Prepopulate the path with X followed by LF; leave append=true"].

[Original evidence](<receipts/1ea7aaf9ffb2da26f44cf34842cf497627737f996c6a9b4933a80c05b5a7035e.json>).

<a id="claim-20efbf2ac4199f4609774433"></a>
**q4** · supplied deployments · established

The observation is Keep the intent fixture and read the released output of MemoryMappedFileManager.getFileManager instead.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "H\nA\nB\n"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3679c0cb5b715b0b0fbb1628d35cc27497794db2781aae4ab314205438cece6f"}.
The domain is [{"args": ["4"], "expected": {"return": "A\nB\n"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the intent fixture and read the released output of MemoryMappedFileManager.getFileManager instead"].

[Original evidence](<receipts/1b70717bd98558f1e5d59ceea9b397e1a8447eb7df247c27564b66923658f69d.json>).

<a id="claim-2b6d23c750cfefd4dec6dc88"></a>
**q5** · supplied deployments · established

The observation is Append to a previously created zero-length file with the same layout.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9514cd7ad64f42bd0aaed3fe6aa1878bea1e99cd5487a43fdb35b4d60c88427e"}.
The domain is [{"args": ["5"], "expected": {"return": "A\nB\n"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Append to a previously created zero-length file with the same layout"].

[Original evidence](<receipts/4017fdaf9039b348049bfa03412123c5944ae9f35d0e6684066dd72109e8d7c7.json>).


<a id="entries"></a>
### Public entries

<a id="entry-d0e2f9c436d860d021eef24c"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

