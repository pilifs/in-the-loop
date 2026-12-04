# Proof Workflow review

Parsing and serializing HTML should respect the element-specific initial newline and null-character rules at the DOM boundary.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Predict both pins serialize one LF and reparse to A. The merge succeeds for the single-node control but loses the leading LF with the empty first node. Both revisions returned `2,1,[65]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json) · candidate [`RC-ed77014c15`](../../../../../review-candidates.md#rc-ed77014c15)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `1eb02ea3948e`.** The original JVM returned `{"return": "[10, 65]"}`.

**Landed revision `fcdb20f8f059`.** The original JVM returned `{"return": "[65]"}`.

[Landed comparison](https://github.com/jhy/jsoup/compare/1eb02ea3948ea7bc2aaac4019f615736f266828f...fcdb20f8f059b86a3ce1fc39bd93c8eed5e8893e) · [Submitted PR](https://github.com/jhy/jsoup/pull/2616) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns LF,A; merge returns A.

Put LF then the letter A immediately inside textarea.

HTML’s textarea insertion rule ignores the first LF character token immediately following the start tag.

Falsifier — A leading LF remains on the merge, or A disappears.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68/change-plan/receipts/c884e21d51e1d7c8044fce394253d698d146763a74ad443ab28e11ac949fb4f3.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[10, 65]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)
- **fix** · finite original JVM · matched. {"return": "[65]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)

### Variation · q2

Both return A,LF.

Reverse only the order of those two input characters, giving A then LF.

After the first non-LF character the special start-tag rule no longer applies.

Falsifier — The trailing newline disappears or moves.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68/change-plan/receipts/182c9ff4cd5fb5522753bdd29151ba43dae44df4af191300b2f5b71e89ef6f21.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[65, 10]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)
- **fix** · finite original JVM · matched. {"return": "[65, 10]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)

### Control · q3

Both yield ab in the paragraph and a,U+FFFD,b in SVG, in that order.

Put a NUL between a and b in a body paragraph, and separately between a and b in an SVG g element in HTML. Inspect each wholeText.

HTML body rules ignore a NUL token; foreign content replaces it. The surrounding letters keep a text node on both sides.

Falsifier — A literal NUL on either pin, a missing letter, or the wrong replacement behavior in either context.

Independent control — Independent expected readback: HTML body rules ignore a NUL token; foreign content replaces it. The surrounding letters keep a text node on both sides.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/change-plan/receipts/73e2fc19e075da059e87319ca04729a0666ad7b9e8465acb0d96dd8aff337fb4.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[97, 98]|[97, 65533, 98]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)
- **fix** · finite original JVM · matched. {"return": "[97, 98]|[97, 65533, 98]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)

### Challenge · q4

Parent writes one LF immediately after the opening tag; reparsing yields A. Merge writes two LFs; reparsing yields LF,A.

Create an HTML pre element with one TextNode containing LF,A. Serialize and reparse; read wholeText.

The first serialized LF is consumed by the HTML parser. Preserving the DOM text across that boundary requires one additional LF.

Falsifier — The merged spelling has only one LF, or the round trip changes the two text code points.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/change-plan/receipts/31d3a2ff0cdc6a71e21761a6511741e56c544d7109b95a3a0b00330b4e433b87.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1,1,[65]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,2,[10, 65]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)

### Remaining defect · q5

Predict both pins serialize one LF and reparse to A. The merge succeeds for the single-node control but loses the leading LF with the empty first node.

Split the same pre text into two adjacent TextNodes containing the empty string and LF,A. Confirm childNodeSize()==2, then repeat the serialization round trip.

Both DOMs contain exactly the same visible text. Printer consults only the first child when deciding to emit a protective LF; the first node here serializes to zero characters.

Falsifier — The merge produces LF,A after reparsing the two-node form, or the two-node fixture does not retain its node boundary.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68/change-plan/receipts/bd8c6885222b5ca8d0be04b3ec46683c154f660f69d3d126ae6a5af9bae231ac.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2,1,[65]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)
- **fix** · finite original JVM · matched. {"return": "2,1,[65]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/observations.json)

### Formal obligation · general

Parsing and serializing HTML should respect the element-specific initial newline and null-character rules at the DOM boundary.

All supported inputs and caller histories at this public entry on the two pinned revisions.

HtmlTextHandlingTest covers initial newlines, reparsing and NUL in several contexts. Its null-only body fixture requires zero child nodes: the old insertion path could append an empty TextNode after removing the NUL. A normalized text() comparison would erase whitespace differences, and wholeText alone cannot distinguish a ghost empty child from no child.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.6 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68/change-plan/receipts/b34ff37e62161ed569b91a3effc73e194e86680697d45af2d2b9cde956720be0.json)

[`20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jsoup-2616-c7432d68.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jsoup-2616-62be7254/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
