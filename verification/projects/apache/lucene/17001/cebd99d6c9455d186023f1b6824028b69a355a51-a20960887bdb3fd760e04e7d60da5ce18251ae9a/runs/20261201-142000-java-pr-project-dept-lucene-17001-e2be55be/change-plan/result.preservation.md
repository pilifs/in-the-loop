## Preservation review

- Registered checks [3 established](#claim-a7f8a9879fa19b8e5e4374fa).
- Control checks [1 established](#claim-7a1fb178d1d0c61b256ebfb8).
- Allowed differences [q1](#claim-a7f8a9879fa19b8e5e4374fa), [q2](#claim-47d8ddca719508e6aef38ff9).
  [q1](#claim-a7f8a9879fa19b8e5e4374fa) applies {"allowedChanges": [{"expectedNew": {"return": "[ab:1:3, ac:4:6]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "105e07975df12c342e5d4b36c5739fbc61107e55b2ecfc99312565a045cd299b"}.
  [q2](#claim-47d8ddca719508e6aef38ff9) applies {"allowedChanges": [{"expectedNew": {"return": "[ac:1:3, ab:4:6]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1c577cf2daf8a2213158edac67e738a05279102d0d1f9f39ff4bf6324784a6bd"}.
- Established [q1](#claim-a7f8a9879fa19b8e5e4374fa). Extract matches from xab!ac?.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-a7f8a9879fa19b8e5e4374fa"></a>
**q1** · supplied deployments · established

The observation is Extract matches from xab!ac?..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[ab:1:3, ac:4:6]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "105e07975df12c342e5d4b36c5739fbc61107e55b2ecfc99312565a045cd299b"}.
The domain is [{"args": ["1"], "expected": {"return": "IllegalArgumentException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Extract matches from xab!ac?."].

[Original evidence](<receipts/d7962668bd7246dae7eda1b3fd66c223cd15ff92ad6b742efee77bba561f52ad.json>).

<a id="claim-47d8ddca719508e6aef38ff9"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the matches by using xac!ab?..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[ac:1:3, ab:4:6]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1c577cf2daf8a2213158edac67e738a05279102d0d1f9f39ff4bf6324784a6bd"}.
The domain is [{"args": ["2"], "expected": {"return": "IllegalArgumentException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the matches by using xac!ab?."].

[Original evidence](<receipts/28ee8319ea8d7ea7b5bb46a650a0f5fcdd6068ae4f3445ef27049ba47d4cddd3.json>).

<a id="claim-7a1fb178d1d0c61b256ebfb8"></a>
**q3** · supplied deployments · established

The observation is Use `new SimplePatternTokenizer(Operations.determinize(new RegExp("ab\|ac").toAutomaton(), Operations.DEFAULT_DETERMINIZE_WORK_LIMIT))` on the original input..
The recorded intent is preserve, supplied by {"kind": "control", "record": "d08b25d57c67a8321eb299376e650474c20898144bef8058d67f7679c879ed58"}.
The domain is [{"args": ["3"], "expected": {"return": "[ab:1:3, ac:4:6]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `new SimplePatternTokenizer(Operations.determinize(new RegExp(\"ab\\|ac\").toAutomaton(), Operations.DEFAULT_DETERMINIZE_WORK_LIMIT))` on the original input."].

[Original evidence](<receipts/914552d30e3bfde2247cd02ccbe4c947bb3b4926f76c0465d4faa3f90d23e78d.json>).

<a id="claim-f958900f5a71dc1832c47dff"></a>
**q4** · supplied deployments · established

The observation is Feed the original input and pattern to the public String constructor of SimplePatternSplitTokenizer..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "7994b1563f001d8440eb9362981aef3f22a51486186913dd53dbbe9d6064d178"}.
The domain is [{"args": ["4"], "expected": {"return": "[x:0:1, !:3:4, ?:6:7]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Feed the original input and pattern to the public String constructor of SimplePatternSplitTokenizer."].

[Original evidence](<receipts/15d7f0186af075d069df6ce50f12a270151d0c76fae676f3b58496800478e61a.json>).


<a id="entries"></a>
### Public entries

<a id="entry-e94f0bc0c3dd7f54d950b590"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

