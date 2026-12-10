# Proof Workflow review

Does a Base16 configured with the ASCII alphabet 1023456789ABCDEF recover the actual byte it encoded when the exact returned array is fed back to its decoder?

## Finite original-JVM domains

**RT.5** · `u >= 0 && u <= 255`

- Parent — 256 selectors observed. The property on the complete guard was False. [JVM receipt](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- Fix — 256 selectors observed. The property on the complete guard was True. [JVM receipt](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

The separate strict checker grades are parent `open`, fix `open`.

[Previous assessment](../commission05-first/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** qualify the checker candidate violation independently

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-commons-codec-434-6273afdee9af`), 2026-12-10T07:20:28Z: Bind the same-array caller and the 256 unsigned byte histories for the configured Base16 inverse. Why: The generated plan fixed the public calls and both side oracles. Bind each input and its control to the separately compiled caller and prepared provider bytes before executing either revision, and register the paired change-plan readback of the seven material JVM histories. Changes: check, control, prediction, question. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-commons-codec-434-6273afdee9af`), 2026-12-10T07:20:56Z: Bind RT.strict to the pins deployment through its native attempt. Why: The deployment inventory requires an ordinary question for each ordinary deployment selector. RT.strict is emitted by the native attempt and its four replays. Record that same pins binding on the checker route so this id has a single producer. Changes: check, prediction. [Record](plan-revisions/2.json)

## Maintainer input

- Does the same-array public history recover every unsigned one-byte input on the specified deployment?
- What grade does the strict checker support on each side, and which operation is first if it stops?

**Parent `143dd5228c02`.** The original JVM observation was `{"return": "10/16"}`.

**Landed revision `f890da3cb532`.** The original JVM observation was `{"return": "10/1"}`.

[Landed comparison](https://github.com/apache/commons-codec/compare/143dd5228c02e8ea5db8414aedd9efdb4f9d19ee...f890da3cb5320745009160065ffe95aeb23b91a1) · [Submitted PR](https://github.com/apache/commons-codec/pull/434) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · RT.1

The configured codec emits 10 for input 1 and recovers 1 from its own two emitted bytes. The parent lacks this inverse.

T, input 1, same receiver. Read ordered wire text and unsigned single-byte decode as text/value.

T assigns digits 0 and 1 to the symbols 1 and 0 respectively. Standard uppercase assigns the opposite values.

Falsifier — Any different spelling, length, unsigned value or exception on either pin.

Alternative implementation — The encoder installs T while the decoder continues using standard uppercase digits.

Distinguishing public observation — Pass the actual array returned by encode to decode and read both the two emitted characters and the one decoded byte.

Independent control — RT.3: a fresh default uppercase codec encodes 1 to 01 and decodes that returned array to 1.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "10/16"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "10/1"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Variation · RT.2

After reversing the two input nibbles, the configured codec emits 01 and recovers 16. The parent lacks this inverse.

Repeat RT.1, changing only the input byte from 1 to 16. Alphabet, receiver configuration and call order are fixed.

Digit 1 precedes digit 0 in this input. Base16 emits the high digit first. A standard reader parses 01 as 1.

Falsifier — Either pin differs from its two-character spelling and one-byte readback, including a throw.

Alternative implementation — The decoder special-cases the reported 10 and otherwise uses standard digit positions.

Distinguishing public observation — Pass the newly emitted 01 array to the same codec and read its single returned byte.

Independent control — RT.3: a fresh default uppercase codec encodes 1 to 01 and decodes that returned array to 1.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "01/1"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "01/16"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Control · RT.3

A standard uppercase codec recovers 1 from its own spelling 01 on both pins.

Use a fresh Base16.builder().get() with input 1 and the same-array encode/decode history.

The untouched standard hexadecimal positions of 0 and 1 encode high digit first.

Falsifier — A different spelling, length, value or exception on either pin.

Alternative implementation — Changing the custom inverse accidentally installs the swapped inverse or encoder on the default builder.

Distinguishing public observation — Read both default wire characters and the decoded byte from this fresh codec.

Independent control — RT.6: a fresh default reader decodes the independent ASCII literal 2F to the single unsigned byte 47 without a preceding encode.

Remaining central question — Does a freshly configured nonstandard codec recover all 256 original bytes from its actual output?

Independent control — RT.6

- **parent** · finite original JVM · matched. {"return": "01/1"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "01/1"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.4

A second reader configured with T can decode the unchanged emitted array for 1. The parent lacks independent recovery.

Keep the encoder, input 1, T and actual array of RT.1. Construct a second identically configured codec for the decode.

The digit positions depend only on T. The inverse does not need the state of the writer.

Falsifier — An exception, a different wire or a result differing from the registered side, including a landing that recovers 1 only on the writing instance.

Alternative implementation — A codec remembers its last input and returns it for its own output, leaving a new reader with the standard inverse.

Distinguishing public observation — Use a distinct reader that has never encoded a value and pass it the unchanged emitted array.

Independent control — RT.3: a fresh default uppercase codec encodes 1 to 01 and decodes that returned array to 1.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "10/16"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "10/1"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.5

For all 256 registered keys the configured codec emits the correct two characters and recovers the input from its actual emitted array on the landing. The parent lacks this universal property.

Every int u in [0,255], once per side. RT.5 is the universal conjunction of the registered per-key outcomes, with independent RT.3. RT.keys separately grades all exact measured tuples.

For h=floor(u/16), l=u mod 16 the wire is T[h] followed by T[l]. Standard hex swaps the digit values of 0 and 1 in each position; 14 times 14 parent inputs are fixed.

Falsifier — A false landing selector or all true parent selectors contradict the predicted universal result. Incomplete or unbound coverage, or an absent independent control, leaves it open.

Alternative implementation — The decoder handles only the reported input and its reversal, or a correct total is obtained from the wrong keys.

Distinguishing public observation — Preserve the measured text and single decoded byte by input and side, compare each with the independent positional oracle and compare its truth with the measured selector predicate.

Independent control — RT.3: a fresh default uppercase codec encodes 1 to 01 and decodes that returned array to 1.

Independent control — RT.3

- **parent** · complete finite original JVM · matched. [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · complete finite original JVM · matched. [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.keys

Every keyed tuple has the predicted spelling and decoded value. The parent recovers exactly 196 inputs, changes 60 and rejects none. The landing recovers all 256.

An ordinary public history loops over the same guard in ascending order. For each u call the same one-byte encode-to-decode history, then serialize the measured input, two wire characters and unsigned decoded byte separated by TAB, ending every row with LF. Use distinct diagnostic fields for a wrong length or an exception and keep later keys. Return the full text so the ordinary collector retains the actual rows.

The independent positional oracle gives a two-character wire for each u, then standard hex gives the parent readback and the inverse of T gives the landed readback.

Falsifier — Any changed tuple, missing or duplicate input, unexpected exception, nonconforming length or wrong count falsifies the exact side prediction, even if the universal predicate or its totals agree.

Alternative implementation — One parent input is repaired and another regresses, leaving the same 196 successful round trips and a false universal result.

Distinguishing public observation — Compare the full ordinary JVM return with the preregistered side text. Read wire and decoded value at each key, list all discrepancies and compare with the selector outcomes and control.

Independent control — RT.3: a fresh default uppercase codec encodes 1 to 01 and decodes that returned array to 1.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "0\t11\t17\n1\t10\t16\n2\t12\t18\n3\t13\t19\n4\t14\t20\n5\t15\t21\n6\t16\t22\n7\t17\t23\n8\t18\t24\n9\t19\t25\n10\t1A\t26\n11\t1B\t27\n12\t1C\t28\n13\t1D\t29\n14\t1E\t30\n15\t1F\t31\n16\t01\t1\n17\t00\t0\n18\t02\t2\n19\t03\t3\n20\t04\t4\n21\t05\t5\n22\t06\t6\n23\t07\t7\n24\t08\t8\n25\t09\t9\n26\t0A\t10\n27\t0B\t11\n28\t0C\t12\n29\t0D\t13\n30\t0E\t14\n31\t0F\t15\n32\t21\t33\n33\t20\t32\n34\t22\t34\n35\t23\t35\n36\t24\t36\n37\t25\t37\n38\t26\t38\n39\t27\t39\n40\t28\t40\n41\t29\t41\n42\t2A\t42\n43\t2B\t43\n44\t2C\t44\n45\t2D\t45\n46\t2E\t46\n47\t2F\t47\n48\t31\t49\n49\t30\t48\n50\t32\t50\n51\t33\t51\n52\t34\t52\n53\t35\t53\n54\t36\t54\n55\t37\t55\n56\t38\t56\n57\t39\t57\n58\t3A\t58\n59\t3B\t59\n60\t3C\t60\n61\t3D\t61\n62\t3E\t62\n63\t3F\t63\n64\t41\t65\n65\t40\t64\n66\t42\t66\n67\t43\t67\n68\t44\t68\n69\t45\t69\n70\t46\t70\n71\t47\t71\n72\t48\t72\n73\t49\t73\n74\t4A\t74\n75\t4B\t75\n76\t4C\t76\n77\t4D\t77\n78\t4E\t78\n79\t4F\t79\n80\t51\t81\n81\t50\t80\n82\t52\t82\n83\t53\t83\n84\t54\t84\n85\t55\t85\n86\t56\t86\n87\t57\t87\n88\t58\t88\n89\t59\t89\n90\t5A\t90\n91\t5B\t91\n92\t5C\t92\n93\t5D\t93\n94\t5E\t94\n95\t5F\t95\n96\t61\t97\n97\t60\t96\n98\t62\t98\n99\t63\t99\n100\t64\t100\n101\t65\t101\n102\t66\t102\n103\t67\t103\n104\t68\t104\n105\t69\t105\n106\t6A\t106\n107\t6B\t107\n108\t6C\t108\n109\t6D\t109\n110\t6E\t110\n111\t6F\t111\n112\t71\t113\n113\t70\t112\n114\t72\t114\n115\t73\t115\n116\t74\t116\n117\t75\t117\n118\t76\t118\n119\t77\t119\n120\t78\t120\n121\t79\t121\n122\t7A\t122\n123\t7B\t123\n124\t7C\t124\n125\t7D\t125\n126\t7E\t126\n127\t7F\t127\n128\t81\t129\n129\t80\t128\n130\t82\t130\n131\t83\t131\n132\t84\t132\n133\t85\t133\n134\t86\t134\n135\t87\t135\n136\t88\t136\n137\t89\t137\n138\t8A\t138\n139\t8B\t139\n140\t8C\t140\n141\t8D\t141\n142\t8E\t142\n143\t8F\t143\n144\t91\t145\n145\t90\t144\n146\t92\t146\n147\t93\t147\n148\t94\t148\n149\t95\t149\n150\t96\t150\n151\t97\t151\n152\t98\t152\n153\t99\t153\n154\t9A\t154\n155\t9B\t155\n156\t9C\t156\n157\t9D\t157\n158\t9E\t158\n159\t9F\t159\n160\tA1\t161\n161\tA0\t160\n162\tA2\t162\n163\tA3\t163\n164\tA4\t164\n165\tA5\t165\n166\tA6\t166\n167\tA7\t167\n168\tA8\t168\n169\tA9\t169\n170\tAA\t170\n171\tAB\t171\n172\tAC\t172\n173\tAD\t173\n174\tAE\t174\n175\tAF\t175\n176\tB1\t177\n177\tB0\t176\n178\tB2\t178\n179\tB3\t179\n180\tB4\t180\n181\tB5\t181\n182\tB6\t182\n183\tB7\t183\n184\tB8\t184\n185\tB9\t185\n186\tBA\t186\n187\tBB\t187\n188\tBC\t188\n189\tBD\t189\n190\tBE\t190\n191\tBF\t191\n192\tC1\t193\n193\tC0\t192\n194\tC2\t194\n195\tC3\t195\n196\tC4\t196\n197\tC5\t197\n198\tC6\t198\n199\tC7\t199\n200\tC8\t200\n201\tC9\t201\n202\tCA\t202\n203\tCB\t203\n204\tCC\t204\n205\tCD\t205\n206\tCE\t206\n207\tCF\t207\n208\tD1\t209\n209\tD0\t208\n210\tD2\t210\n211\tD3\t211\n212\tD4\t212\n213\tD5\t213\n214\tD6\t214\n215\tD7\t215\n216\tD8\t216\n217\tD9\t217\n218\tDA\t218\n219\tDB\t219\n220\tDC\t220\n221\tDD\t221\n222\tDE\t222\n223\tDF\t223\n224\tE1\t225\n225\tE0\t224\n226\tE2\t226\n227\tE3\t227\n228\tE4\t228\n229\tE5\t229\n230\tE6\t230\n231\tE7\t231\n232\tE8\t232\n233\tE9\t233\n234\tEA\t234\n235\tEB\t235\n236\tEC\t236\n237\tED\t237\n238\tEE\t238\n239\tEF\t239\n240\tF1\t241\n241\tF0\t240\n242\tF2\t242\n243\tF3\t243\n244\tF4\t244\n245\tF5\t245\n246\tF6\t246\n247\tF7\t247\n248\tF8\t248\n249\tF9\t249\n250\tFA\t250\n251\tFB\t251\n252\tFC\t252\n253\tFD\t253\n254\tFE\t254\n255\tFF\t255\n"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "0\t11\t0\n1\t10\t1\n2\t12\t2\n3\t13\t3\n4\t14\t4\n5\t15\t5\n6\t16\t6\n7\t17\t7\n8\t18\t8\n9\t19\t9\n10\t1A\t10\n11\t1B\t11\n12\t1C\t12\n13\t1D\t13\n14\t1E\t14\n15\t1F\t15\n16\t01\t16\n17\t00\t17\n18\t02\t18\n19\t03\t19\n20\t04\t20\n21\t05\t21\n22\t06\t22\n23\t07\t23\n24\t08\t24\n25\t09\t25\n26\t0A\t26\n27\t0B\t27\n28\t0C\t28\n29\t0D\t29\n30\t0E\t30\n31\t0F\t31\n32\t21\t32\n33\t20\t33\n34\t22\t34\n35\t23\t35\n36\t24\t36\n37\t25\t37\n38\t26\t38\n39\t27\t39\n40\t28\t40\n41\t29\t41\n42\t2A\t42\n43\t2B\t43\n44\t2C\t44\n45\t2D\t45\n46\t2E\t46\n47\t2F\t47\n48\t31\t48\n49\t30\t49\n50\t32\t50\n51\t33\t51\n52\t34\t52\n53\t35\t53\n54\t36\t54\n55\t37\t55\n56\t38\t56\n57\t39\t57\n58\t3A\t58\n59\t3B\t59\n60\t3C\t60\n61\t3D\t61\n62\t3E\t62\n63\t3F\t63\n64\t41\t64\n65\t40\t65\n66\t42\t66\n67\t43\t67\n68\t44\t68\n69\t45\t69\n70\t46\t70\n71\t47\t71\n72\t48\t72\n73\t49\t73\n74\t4A\t74\n75\t4B\t75\n76\t4C\t76\n77\t4D\t77\n78\t4E\t78\n79\t4F\t79\n80\t51\t80\n81\t50\t81\n82\t52\t82\n83\t53\t83\n84\t54\t84\n85\t55\t85\n86\t56\t86\n87\t57\t87\n88\t58\t88\n89\t59\t89\n90\t5A\t90\n91\t5B\t91\n92\t5C\t92\n93\t5D\t93\n94\t5E\t94\n95\t5F\t95\n96\t61\t96\n97\t60\t97\n98\t62\t98\n99\t63\t99\n100\t64\t100\n101\t65\t101\n102\t66\t102\n103\t67\t103\n104\t68\t104\n105\t69\t105\n106\t6A\t106\n107\t6B\t107\n108\t6C\t108\n109\t6D\t109\n110\t6E\t110\n111\t6F\t111\n112\t71\t112\n113\t70\t113\n114\t72\t114\n115\t73\t115\n116\t74\t116\n117\t75\t117\n118\t76\t118\n119\t77\t119\n120\t78\t120\n121\t79\t121\n122\t7A\t122\n123\t7B\t123\n124\t7C\t124\n125\t7D\t125\n126\t7E\t126\n127\t7F\t127\n128\t81\t128\n129\t80\t129\n130\t82\t130\n131\t83\t131\n132\t84\t132\n133\t85\t133\n134\t86\t134\n135\t87\t135\n136\t88\t136\n137\t89\t137\n138\t8A\t138\n139\t8B\t139\n140\t8C\t140\n141\t8D\t141\n142\t8E\t142\n143\t8F\t143\n144\t91\t144\n145\t90\t145\n146\t92\t146\n147\t93\t147\n148\t94\t148\n149\t95\t149\n150\t96\t150\n151\t97\t151\n152\t98\t152\n153\t99\t153\n154\t9A\t154\n155\t9B\t155\n156\t9C\t156\n157\t9D\t157\n158\t9E\t158\n159\t9F\t159\n160\tA1\t160\n161\tA0\t161\n162\tA2\t162\n163\tA3\t163\n164\tA4\t164\n165\tA5\t165\n166\tA6\t166\n167\tA7\t167\n168\tA8\t168\n169\tA9\t169\n170\tAA\t170\n171\tAB\t171\n172\tAC\t172\n173\tAD\t173\n174\tAE\t174\n175\tAF\t175\n176\tB1\t176\n177\tB0\t177\n178\tB2\t178\n179\tB3\t179\n180\tB4\t180\n181\tB5\t181\n182\tB6\t182\n183\tB7\t183\n184\tB8\t184\n185\tB9\t185\n186\tBA\t186\n187\tBB\t187\n188\tBC\t188\n189\tBD\t189\n190\tBE\t190\n191\tBF\t191\n192\tC1\t192\n193\tC0\t193\n194\tC2\t194\n195\tC3\t195\n196\tC4\t196\n197\tC5\t197\n198\tC6\t198\n199\tC7\t199\n200\tC8\t200\n201\tC9\t201\n202\tCA\t202\n203\tCB\t203\n204\tCC\t204\n205\tCD\t205\n206\tCE\t206\n207\tCF\t207\n208\tD1\t208\n209\tD0\t209\n210\tD2\t210\n211\tD3\t211\n212\tD4\t212\n213\tD5\t213\n214\tD6\t214\n215\tD7\t215\n216\tD8\t216\n217\tD9\t217\n218\tDA\t218\n219\tDB\t219\n220\tDC\t220\n221\tDD\t221\n222\tDE\t222\n223\tDF\t223\n224\tE1\t224\n225\tE0\t225\n226\tE2\t226\n227\tE3\t227\n228\tE4\t228\n229\tE5\t229\n230\tE6\t230\n231\tE7\t231\n232\tE8\t232\n233\tE9\t233\n234\tEA\t234\n235\tEB\t235\n236\tEC\t236\n237\tED\t237\n238\tEE\t238\n239\tEF\t239\n240\tF1\t240\n241\tF0\t241\n242\tF2\t242\n243\tF3\t243\n244\tF4\t244\n245\tF5\t245\n246\tF6\t246\n247\tF7\t247\n248\tF8\t248\n249\tF9\t249\n250\tFA\t250\n251\tFB\t251\n252\tFC\t252\n253\tFD\t253\n254\tFE\t254\n255\tFF\t255\n"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Control · RT.6

A fresh standard uppercase reader decodes literal 2F to exactly one byte, 47, on both pins.

Base16.builder().get().decode(ASCII("2F")) with no preceding encode. Read result length and unsigned byte.

2 times 16 plus 15 equals 47. The fixture is independent of any encoder output.

Falsifier — An exception, different length, or a value other than 47 on either pin.

Alternative implementation — A default reader recovers only data that was previously encoded by that instance.

Distinguishing public observation — Decode the supplied literal before the receiver has encoded anything.

Independent control — RT.3: a fresh default uppercase codec encodes 1 to 01 and decodes that returned array to 1.

Remaining central question — Can a custom reader invert its own emitted bytes throughout the registered alphabet and input guard?

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "47"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "47"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.strict

Over the same guard, the public spelling-and-recovery predicate has a counterexample on the parent and is true throughout on the landing.

PublicCaller#roundTrips(int), argument u, on the two original deployments. The source reads the two emitted bytes, then calls decode with that array.

The same positional oracle has a parent counterexample at 1. Inversion of the permutation restores both digits on the landing.

Falsifier — A bound counterexample on the landing or a sound universal result on the parent would contradict the prediction. An unsupported operation or an exhausted bound leaves the strict claim open.

Alternative implementation — A proof driver checks encoding or compares an oracle array to itself while omitting the configured decode result.

Distinguishing public observation — Bind the strict entry to the real encoder and decoder. Replay the predicate on the original JVM and retain a checked witness or the first operation preventing qualification.

Independent control — RT.3: a fresh default uppercase codec encodes 1 to 01 and decodes that returned array to 1.

Independent control — RT.3

- **parent** · finite original JVM · refuted by original JVM. 4 direct predicate readbacks. Violating input(s) 1, 16. The strict checker remains open at `qualify the checker candidate violation independently`. [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 4 direct predicate readbacks. The strict checker remains open at `The tool's own checker's counterexample roundTrips(u=10) does not reproduce: the method returns true in the interpreter and the property holds on it. The path to it goes past a loop the tool's own checker covers by an invariant (java.util.Arrays.fill at pc 5): the invariant says less of the loop than its iterations do, so a state past it may be one no run reaches, and nothing is proved or refuted. The first stop is that the unwinding of 1 loop was exhausted at --unwind 32: java.util.Arrays.fill (line 3287, pc 5), which goes round 71 times: --unwind 71 covers it. Run it again with --unwind 71, which follows every iteration exactly`. Its first stop is an exhausted unwinding that unwind 71 covers: a `project-caller-target/v2` registration can take that bound. [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/native-fix.json)

### Challenge · RT.u000

Input 0 spells 11 and reads back as 17 on the parent and 0 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 0. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 0. The parent standard decoder assigns the emitted symbols values 1 and 1. The configured inverse assigns 0 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 0.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u001

Input 1 spells 10 and reads back as 16 on the parent and 1 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 1. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 1. The parent standard decoder assigns the emitted symbols values 1 and 0. The configured inverse assigns 0 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 1.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u002

Input 2 spells 12 and reads back as 18 on the parent and 2 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 2. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 2. The parent standard decoder assigns the emitted symbols values 1 and 2. The configured inverse assigns 0 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 2.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u003

Input 3 spells 13 and reads back as 19 on the parent and 3 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 3. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 3. The parent standard decoder assigns the emitted symbols values 1 and 3. The configured inverse assigns 0 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 3.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u004

Input 4 spells 14 and reads back as 20 on the parent and 4 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 4. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 4. The parent standard decoder assigns the emitted symbols values 1 and 4. The configured inverse assigns 0 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 4.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u005

Input 5 spells 15 and reads back as 21 on the parent and 5 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 5. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 5. The parent standard decoder assigns the emitted symbols values 1 and 5. The configured inverse assigns 0 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 5.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u006

Input 6 spells 16 and reads back as 22 on the parent and 6 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 6. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 6. The parent standard decoder assigns the emitted symbols values 1 and 6. The configured inverse assigns 0 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 6.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u007

Input 7 spells 17 and reads back as 23 on the parent and 7 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 7. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 7. The parent standard decoder assigns the emitted symbols values 1 and 7. The configured inverse assigns 0 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 7.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u008

Input 8 spells 18 and reads back as 24 on the parent and 8 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 8. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 8. The parent standard decoder assigns the emitted symbols values 1 and 8. The configured inverse assigns 0 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 8.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u009

Input 9 spells 19 and reads back as 25 on the parent and 9 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 9. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 9. The parent standard decoder assigns the emitted symbols values 1 and 9. The configured inverse assigns 0 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 9.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u010

Input 10 spells 1A and reads back as 26 on the parent and 10 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 10. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 10. The parent standard decoder assigns the emitted symbols values 1 and 10. The configured inverse assigns 0 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 10.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u011

Input 11 spells 1B and reads back as 27 on the parent and 11 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 11. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 11. The parent standard decoder assigns the emitted symbols values 1 and 11. The configured inverse assigns 0 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 11.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u012

Input 12 spells 1C and reads back as 28 on the parent and 12 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 12. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 12. The parent standard decoder assigns the emitted symbols values 1 and 12. The configured inverse assigns 0 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 12.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u013

Input 13 spells 1D and reads back as 29 on the parent and 13 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 13. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 13. The parent standard decoder assigns the emitted symbols values 1 and 13. The configured inverse assigns 0 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 13.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u014

Input 14 spells 1E and reads back as 30 on the parent and 14 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 14. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 14. The parent standard decoder assigns the emitted symbols values 1 and 14. The configured inverse assigns 0 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 14.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u015

Input 15 spells 1F and reads back as 31 on the parent and 15 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 15. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 0 and 15. The parent standard decoder assigns the emitted symbols values 1 and 15. The configured inverse assigns 0 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 15.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u016

Input 16 spells 01 and reads back as 1 on the parent and 16 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 16. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 0. The parent standard decoder assigns the emitted symbols values 0 and 1. The configured inverse assigns 1 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 16.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u017

Input 17 spells 00 and reads back as 0 on the parent and 17 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 17. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 1. The parent standard decoder assigns the emitted symbols values 0 and 0. The configured inverse assigns 1 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 17.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u018

Input 18 spells 02 and reads back as 2 on the parent and 18 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 18. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 2. The parent standard decoder assigns the emitted symbols values 0 and 2. The configured inverse assigns 1 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 18.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u019

Input 19 spells 03 and reads back as 3 on the parent and 19 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 19. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 3. The parent standard decoder assigns the emitted symbols values 0 and 3. The configured inverse assigns 1 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 19.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u020

Input 20 spells 04 and reads back as 4 on the parent and 20 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 20. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 4. The parent standard decoder assigns the emitted symbols values 0 and 4. The configured inverse assigns 1 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 20.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u021

Input 21 spells 05 and reads back as 5 on the parent and 21 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 21. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 5. The parent standard decoder assigns the emitted symbols values 0 and 5. The configured inverse assigns 1 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 21.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u022

Input 22 spells 06 and reads back as 6 on the parent and 22 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 22. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 6. The parent standard decoder assigns the emitted symbols values 0 and 6. The configured inverse assigns 1 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 22.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u023

Input 23 spells 07 and reads back as 7 on the parent and 23 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 23. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 7. The parent standard decoder assigns the emitted symbols values 0 and 7. The configured inverse assigns 1 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 23.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u024

Input 24 spells 08 and reads back as 8 on the parent and 24 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 24. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 8. The parent standard decoder assigns the emitted symbols values 0 and 8. The configured inverse assigns 1 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 24.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u025

Input 25 spells 09 and reads back as 9 on the parent and 25 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 25. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 9. The parent standard decoder assigns the emitted symbols values 0 and 9. The configured inverse assigns 1 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 25.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u026

Input 26 spells 0A and reads back as 10 on the parent and 26 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 26. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 10. The parent standard decoder assigns the emitted symbols values 0 and 10. The configured inverse assigns 1 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 26.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u027

Input 27 spells 0B and reads back as 11 on the parent and 27 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 27. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 11. The parent standard decoder assigns the emitted symbols values 0 and 11. The configured inverse assigns 1 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 27.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u028

Input 28 spells 0C and reads back as 12 on the parent and 28 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 28. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 12. The parent standard decoder assigns the emitted symbols values 0 and 12. The configured inverse assigns 1 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 28.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u029

Input 29 spells 0D and reads back as 13 on the parent and 29 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 29. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 13. The parent standard decoder assigns the emitted symbols values 0 and 13. The configured inverse assigns 1 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 29.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u030

Input 30 spells 0E and reads back as 14 on the parent and 30 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 30. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 14. The parent standard decoder assigns the emitted symbols values 0 and 14. The configured inverse assigns 1 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 30.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u031

Input 31 spells 0F and reads back as 15 on the parent and 31 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 31. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 1 and 15. The parent standard decoder assigns the emitted symbols values 0 and 15. The configured inverse assigns 1 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 31.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u032

Input 32 spells 21 and reads back as 33 on the parent and 32 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 32. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 0. The parent standard decoder assigns the emitted symbols values 2 and 1. The configured inverse assigns 2 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 32.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u033

Input 33 spells 20 and reads back as 32 on the parent and 33 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 33. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 1. The parent standard decoder assigns the emitted symbols values 2 and 0. The configured inverse assigns 2 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 33.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u034

Input 34 spells 22 and reads back as 34 on the parent and 34 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 34. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 2. The parent standard decoder assigns the emitted symbols values 2 and 2. The configured inverse assigns 2 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 34.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u035

Input 35 spells 23 and reads back as 35 on the parent and 35 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 35. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 3. The parent standard decoder assigns the emitted symbols values 2 and 3. The configured inverse assigns 2 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 35.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u036

Input 36 spells 24 and reads back as 36 on the parent and 36 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 36. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 4. The parent standard decoder assigns the emitted symbols values 2 and 4. The configured inverse assigns 2 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 36.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u037

Input 37 spells 25 and reads back as 37 on the parent and 37 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 37. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 5. The parent standard decoder assigns the emitted symbols values 2 and 5. The configured inverse assigns 2 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 37.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u038

Input 38 spells 26 and reads back as 38 on the parent and 38 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 38. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 6. The parent standard decoder assigns the emitted symbols values 2 and 6. The configured inverse assigns 2 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 38.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u039

Input 39 spells 27 and reads back as 39 on the parent and 39 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 39. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 7. The parent standard decoder assigns the emitted symbols values 2 and 7. The configured inverse assigns 2 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 39.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u040

Input 40 spells 28 and reads back as 40 on the parent and 40 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 40. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 8. The parent standard decoder assigns the emitted symbols values 2 and 8. The configured inverse assigns 2 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 40.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u041

Input 41 spells 29 and reads back as 41 on the parent and 41 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 41. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 9. The parent standard decoder assigns the emitted symbols values 2 and 9. The configured inverse assigns 2 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 41.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u042

Input 42 spells 2A and reads back as 42 on the parent and 42 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 42. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 10. The parent standard decoder assigns the emitted symbols values 2 and 10. The configured inverse assigns 2 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 42.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u043

Input 43 spells 2B and reads back as 43 on the parent and 43 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 43. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 11. The parent standard decoder assigns the emitted symbols values 2 and 11. The configured inverse assigns 2 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 43.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u044

Input 44 spells 2C and reads back as 44 on the parent and 44 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 44. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 12. The parent standard decoder assigns the emitted symbols values 2 and 12. The configured inverse assigns 2 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 44.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u045

Input 45 spells 2D and reads back as 45 on the parent and 45 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 45. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 13. The parent standard decoder assigns the emitted symbols values 2 and 13. The configured inverse assigns 2 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 45.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u046

Input 46 spells 2E and reads back as 46 on the parent and 46 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 46. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 14. The parent standard decoder assigns the emitted symbols values 2 and 14. The configured inverse assigns 2 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 46.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u047

Input 47 spells 2F and reads back as 47 on the parent and 47 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 47. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 2 and 15. The parent standard decoder assigns the emitted symbols values 2 and 15. The configured inverse assigns 2 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 47.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u048

Input 48 spells 31 and reads back as 49 on the parent and 48 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 48. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 0. The parent standard decoder assigns the emitted symbols values 3 and 1. The configured inverse assigns 3 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 48.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u049

Input 49 spells 30 and reads back as 48 on the parent and 49 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 49. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 1. The parent standard decoder assigns the emitted symbols values 3 and 0. The configured inverse assigns 3 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 49.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u050

Input 50 spells 32 and reads back as 50 on the parent and 50 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 50. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 2. The parent standard decoder assigns the emitted symbols values 3 and 2. The configured inverse assigns 3 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 50.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u051

Input 51 spells 33 and reads back as 51 on the parent and 51 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 51. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 3. The parent standard decoder assigns the emitted symbols values 3 and 3. The configured inverse assigns 3 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 51.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u052

Input 52 spells 34 and reads back as 52 on the parent and 52 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 52. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 4. The parent standard decoder assigns the emitted symbols values 3 and 4. The configured inverse assigns 3 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 52.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u053

Input 53 spells 35 and reads back as 53 on the parent and 53 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 53. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 5. The parent standard decoder assigns the emitted symbols values 3 and 5. The configured inverse assigns 3 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 53.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u054

Input 54 spells 36 and reads back as 54 on the parent and 54 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 54. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 6. The parent standard decoder assigns the emitted symbols values 3 and 6. The configured inverse assigns 3 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 54.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u055

Input 55 spells 37 and reads back as 55 on the parent and 55 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 55. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 7. The parent standard decoder assigns the emitted symbols values 3 and 7. The configured inverse assigns 3 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 55.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u056

Input 56 spells 38 and reads back as 56 on the parent and 56 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 56. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 8. The parent standard decoder assigns the emitted symbols values 3 and 8. The configured inverse assigns 3 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 56.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u057

Input 57 spells 39 and reads back as 57 on the parent and 57 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 57. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 9. The parent standard decoder assigns the emitted symbols values 3 and 9. The configured inverse assigns 3 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 57.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u058

Input 58 spells 3A and reads back as 58 on the parent and 58 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 58. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 10. The parent standard decoder assigns the emitted symbols values 3 and 10. The configured inverse assigns 3 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 58.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u059

Input 59 spells 3B and reads back as 59 on the parent and 59 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 59. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 11. The parent standard decoder assigns the emitted symbols values 3 and 11. The configured inverse assigns 3 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 59.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u060

Input 60 spells 3C and reads back as 60 on the parent and 60 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 60. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 12. The parent standard decoder assigns the emitted symbols values 3 and 12. The configured inverse assigns 3 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 60.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u061

Input 61 spells 3D and reads back as 61 on the parent and 61 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 61. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 13. The parent standard decoder assigns the emitted symbols values 3 and 13. The configured inverse assigns 3 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 61.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u062

Input 62 spells 3E and reads back as 62 on the parent and 62 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 62. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 14. The parent standard decoder assigns the emitted symbols values 3 and 14. The configured inverse assigns 3 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 62.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u063

Input 63 spells 3F and reads back as 63 on the parent and 63 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 63. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 3 and 15. The parent standard decoder assigns the emitted symbols values 3 and 15. The configured inverse assigns 3 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 63.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u064

Input 64 spells 41 and reads back as 65 on the parent and 64 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 64. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 0. The parent standard decoder assigns the emitted symbols values 4 and 1. The configured inverse assigns 4 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 64.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u065

Input 65 spells 40 and reads back as 64 on the parent and 65 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 65. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 1. The parent standard decoder assigns the emitted symbols values 4 and 0. The configured inverse assigns 4 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 65.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u066

Input 66 spells 42 and reads back as 66 on the parent and 66 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 66. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 2. The parent standard decoder assigns the emitted symbols values 4 and 2. The configured inverse assigns 4 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 66.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u067

Input 67 spells 43 and reads back as 67 on the parent and 67 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 67. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 3. The parent standard decoder assigns the emitted symbols values 4 and 3. The configured inverse assigns 4 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 67.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u068

Input 68 spells 44 and reads back as 68 on the parent and 68 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 68. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 4. The parent standard decoder assigns the emitted symbols values 4 and 4. The configured inverse assigns 4 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 68.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u069

Input 69 spells 45 and reads back as 69 on the parent and 69 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 69. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 5. The parent standard decoder assigns the emitted symbols values 4 and 5. The configured inverse assigns 4 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 69.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u070

Input 70 spells 46 and reads back as 70 on the parent and 70 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 70. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 6. The parent standard decoder assigns the emitted symbols values 4 and 6. The configured inverse assigns 4 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 70.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u071

Input 71 spells 47 and reads back as 71 on the parent and 71 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 71. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 7. The parent standard decoder assigns the emitted symbols values 4 and 7. The configured inverse assigns 4 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 71.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u072

Input 72 spells 48 and reads back as 72 on the parent and 72 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 72. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 8. The parent standard decoder assigns the emitted symbols values 4 and 8. The configured inverse assigns 4 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 72.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u073

Input 73 spells 49 and reads back as 73 on the parent and 73 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 73. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 9. The parent standard decoder assigns the emitted symbols values 4 and 9. The configured inverse assigns 4 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 73.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u074

Input 74 spells 4A and reads back as 74 on the parent and 74 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 74. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 10. The parent standard decoder assigns the emitted symbols values 4 and 10. The configured inverse assigns 4 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 74.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u075

Input 75 spells 4B and reads back as 75 on the parent and 75 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 75. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 11. The parent standard decoder assigns the emitted symbols values 4 and 11. The configured inverse assigns 4 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 75.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u076

Input 76 spells 4C and reads back as 76 on the parent and 76 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 76. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 12. The parent standard decoder assigns the emitted symbols values 4 and 12. The configured inverse assigns 4 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 76.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u077

Input 77 spells 4D and reads back as 77 on the parent and 77 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 77. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 13. The parent standard decoder assigns the emitted symbols values 4 and 13. The configured inverse assigns 4 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 77.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u078

Input 78 spells 4E and reads back as 78 on the parent and 78 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 78. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 14. The parent standard decoder assigns the emitted symbols values 4 and 14. The configured inverse assigns 4 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 78.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u079

Input 79 spells 4F and reads back as 79 on the parent and 79 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 79. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 4 and 15. The parent standard decoder assigns the emitted symbols values 4 and 15. The configured inverse assigns 4 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 79.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u080

Input 80 spells 51 and reads back as 81 on the parent and 80 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 80. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 0. The parent standard decoder assigns the emitted symbols values 5 and 1. The configured inverse assigns 5 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 80.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u081

Input 81 spells 50 and reads back as 80 on the parent and 81 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 81. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 1. The parent standard decoder assigns the emitted symbols values 5 and 0. The configured inverse assigns 5 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 81.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u082

Input 82 spells 52 and reads back as 82 on the parent and 82 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 82. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 2. The parent standard decoder assigns the emitted symbols values 5 and 2. The configured inverse assigns 5 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 82.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u083

Input 83 spells 53 and reads back as 83 on the parent and 83 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 83. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 3. The parent standard decoder assigns the emitted symbols values 5 and 3. The configured inverse assigns 5 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 83.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u084

Input 84 spells 54 and reads back as 84 on the parent and 84 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 84. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 4. The parent standard decoder assigns the emitted symbols values 5 and 4. The configured inverse assigns 5 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 84.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u085

Input 85 spells 55 and reads back as 85 on the parent and 85 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 85. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 5. The parent standard decoder assigns the emitted symbols values 5 and 5. The configured inverse assigns 5 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 85.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u086

Input 86 spells 56 and reads back as 86 on the parent and 86 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 86. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 6. The parent standard decoder assigns the emitted symbols values 5 and 6. The configured inverse assigns 5 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 86.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u087

Input 87 spells 57 and reads back as 87 on the parent and 87 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 87. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 7. The parent standard decoder assigns the emitted symbols values 5 and 7. The configured inverse assigns 5 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 87.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u088

Input 88 spells 58 and reads back as 88 on the parent and 88 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 88. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 8. The parent standard decoder assigns the emitted symbols values 5 and 8. The configured inverse assigns 5 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 88.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u089

Input 89 spells 59 and reads back as 89 on the parent and 89 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 89. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 9. The parent standard decoder assigns the emitted symbols values 5 and 9. The configured inverse assigns 5 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 89.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u090

Input 90 spells 5A and reads back as 90 on the parent and 90 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 90. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 10. The parent standard decoder assigns the emitted symbols values 5 and 10. The configured inverse assigns 5 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 90.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u091

Input 91 spells 5B and reads back as 91 on the parent and 91 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 91. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 11. The parent standard decoder assigns the emitted symbols values 5 and 11. The configured inverse assigns 5 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 91.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u092

Input 92 spells 5C and reads back as 92 on the parent and 92 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 92. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 12. The parent standard decoder assigns the emitted symbols values 5 and 12. The configured inverse assigns 5 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 92.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u093

Input 93 spells 5D and reads back as 93 on the parent and 93 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 93. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 13. The parent standard decoder assigns the emitted symbols values 5 and 13. The configured inverse assigns 5 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 93.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u094

Input 94 spells 5E and reads back as 94 on the parent and 94 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 94. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 14. The parent standard decoder assigns the emitted symbols values 5 and 14. The configured inverse assigns 5 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 94.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u095

Input 95 spells 5F and reads back as 95 on the parent and 95 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 95. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 5 and 15. The parent standard decoder assigns the emitted symbols values 5 and 15. The configured inverse assigns 5 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 95.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u096

Input 96 spells 61 and reads back as 97 on the parent and 96 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 96. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 0. The parent standard decoder assigns the emitted symbols values 6 and 1. The configured inverse assigns 6 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 96.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u097

Input 97 spells 60 and reads back as 96 on the parent and 97 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 97. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 1. The parent standard decoder assigns the emitted symbols values 6 and 0. The configured inverse assigns 6 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 97.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u098

Input 98 spells 62 and reads back as 98 on the parent and 98 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 98. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 2. The parent standard decoder assigns the emitted symbols values 6 and 2. The configured inverse assigns 6 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 98.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u099

Input 99 spells 63 and reads back as 99 on the parent and 99 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 99. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 3. The parent standard decoder assigns the emitted symbols values 6 and 3. The configured inverse assigns 6 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 99.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u100

Input 100 spells 64 and reads back as 100 on the parent and 100 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 100. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 4. The parent standard decoder assigns the emitted symbols values 6 and 4. The configured inverse assigns 6 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 100.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u101

Input 101 spells 65 and reads back as 101 on the parent and 101 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 101. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 5. The parent standard decoder assigns the emitted symbols values 6 and 5. The configured inverse assigns 6 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 101.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u102

Input 102 spells 66 and reads back as 102 on the parent and 102 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 102. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 6. The parent standard decoder assigns the emitted symbols values 6 and 6. The configured inverse assigns 6 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 102.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u103

Input 103 spells 67 and reads back as 103 on the parent and 103 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 103. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 7. The parent standard decoder assigns the emitted symbols values 6 and 7. The configured inverse assigns 6 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 103.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u104

Input 104 spells 68 and reads back as 104 on the parent and 104 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 104. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 8. The parent standard decoder assigns the emitted symbols values 6 and 8. The configured inverse assigns 6 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 104.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u105

Input 105 spells 69 and reads back as 105 on the parent and 105 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 105. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 9. The parent standard decoder assigns the emitted symbols values 6 and 9. The configured inverse assigns 6 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 105.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u106

Input 106 spells 6A and reads back as 106 on the parent and 106 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 106. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 10. The parent standard decoder assigns the emitted symbols values 6 and 10. The configured inverse assigns 6 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 106.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u107

Input 107 spells 6B and reads back as 107 on the parent and 107 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 107. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 11. The parent standard decoder assigns the emitted symbols values 6 and 11. The configured inverse assigns 6 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 107.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u108

Input 108 spells 6C and reads back as 108 on the parent and 108 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 108. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 12. The parent standard decoder assigns the emitted symbols values 6 and 12. The configured inverse assigns 6 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 108.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u109

Input 109 spells 6D and reads back as 109 on the parent and 109 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 109. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 13. The parent standard decoder assigns the emitted symbols values 6 and 13. The configured inverse assigns 6 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 109.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u110

Input 110 spells 6E and reads back as 110 on the parent and 110 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 110. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 14. The parent standard decoder assigns the emitted symbols values 6 and 14. The configured inverse assigns 6 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 110.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u111

Input 111 spells 6F and reads back as 111 on the parent and 111 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 111. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 6 and 15. The parent standard decoder assigns the emitted symbols values 6 and 15. The configured inverse assigns 6 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 111.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u112

Input 112 spells 71 and reads back as 113 on the parent and 112 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 112. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 0. The parent standard decoder assigns the emitted symbols values 7 and 1. The configured inverse assigns 7 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 112.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u113

Input 113 spells 70 and reads back as 112 on the parent and 113 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 113. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 1. The parent standard decoder assigns the emitted symbols values 7 and 0. The configured inverse assigns 7 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 113.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u114

Input 114 spells 72 and reads back as 114 on the parent and 114 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 114. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 2. The parent standard decoder assigns the emitted symbols values 7 and 2. The configured inverse assigns 7 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 114.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u115

Input 115 spells 73 and reads back as 115 on the parent and 115 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 115. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 3. The parent standard decoder assigns the emitted symbols values 7 and 3. The configured inverse assigns 7 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 115.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u116

Input 116 spells 74 and reads back as 116 on the parent and 116 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 116. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 4. The parent standard decoder assigns the emitted symbols values 7 and 4. The configured inverse assigns 7 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 116.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u117

Input 117 spells 75 and reads back as 117 on the parent and 117 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 117. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 5. The parent standard decoder assigns the emitted symbols values 7 and 5. The configured inverse assigns 7 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 117.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u118

Input 118 spells 76 and reads back as 118 on the parent and 118 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 118. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 6. The parent standard decoder assigns the emitted symbols values 7 and 6. The configured inverse assigns 7 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 118.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u119

Input 119 spells 77 and reads back as 119 on the parent and 119 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 119. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 7. The parent standard decoder assigns the emitted symbols values 7 and 7. The configured inverse assigns 7 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 119.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u120

Input 120 spells 78 and reads back as 120 on the parent and 120 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 120. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 8. The parent standard decoder assigns the emitted symbols values 7 and 8. The configured inverse assigns 7 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 120.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u121

Input 121 spells 79 and reads back as 121 on the parent and 121 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 121. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 9. The parent standard decoder assigns the emitted symbols values 7 and 9. The configured inverse assigns 7 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 121.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u122

Input 122 spells 7A and reads back as 122 on the parent and 122 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 122. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 10. The parent standard decoder assigns the emitted symbols values 7 and 10. The configured inverse assigns 7 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 122.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u123

Input 123 spells 7B and reads back as 123 on the parent and 123 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 123. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 11. The parent standard decoder assigns the emitted symbols values 7 and 11. The configured inverse assigns 7 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 123.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u124

Input 124 spells 7C and reads back as 124 on the parent and 124 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 124. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 12. The parent standard decoder assigns the emitted symbols values 7 and 12. The configured inverse assigns 7 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 124.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u125

Input 125 spells 7D and reads back as 125 on the parent and 125 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 125. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 13. The parent standard decoder assigns the emitted symbols values 7 and 13. The configured inverse assigns 7 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 125.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u126

Input 126 spells 7E and reads back as 126 on the parent and 126 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 126. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 14. The parent standard decoder assigns the emitted symbols values 7 and 14. The configured inverse assigns 7 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 126.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u127

Input 127 spells 7F and reads back as 127 on the parent and 127 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 127. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 7 and 15. The parent standard decoder assigns the emitted symbols values 7 and 15. The configured inverse assigns 7 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 127.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u128

Input 128 spells 81 and reads back as 129 on the parent and 128 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 128. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 0. The parent standard decoder assigns the emitted symbols values 8 and 1. The configured inverse assigns 8 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 128.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u129

Input 129 spells 80 and reads back as 128 on the parent and 129 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 129. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 1. The parent standard decoder assigns the emitted symbols values 8 and 0. The configured inverse assigns 8 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 129.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u130

Input 130 spells 82 and reads back as 130 on the parent and 130 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 130. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 2. The parent standard decoder assigns the emitted symbols values 8 and 2. The configured inverse assigns 8 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 130.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u131

Input 131 spells 83 and reads back as 131 on the parent and 131 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 131. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 3. The parent standard decoder assigns the emitted symbols values 8 and 3. The configured inverse assigns 8 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 131.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u132

Input 132 spells 84 and reads back as 132 on the parent and 132 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 132. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 4. The parent standard decoder assigns the emitted symbols values 8 and 4. The configured inverse assigns 8 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 132.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u133

Input 133 spells 85 and reads back as 133 on the parent and 133 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 133. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 5. The parent standard decoder assigns the emitted symbols values 8 and 5. The configured inverse assigns 8 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 133.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u134

Input 134 spells 86 and reads back as 134 on the parent and 134 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 134. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 6. The parent standard decoder assigns the emitted symbols values 8 and 6. The configured inverse assigns 8 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 134.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u135

Input 135 spells 87 and reads back as 135 on the parent and 135 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 135. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 7. The parent standard decoder assigns the emitted symbols values 8 and 7. The configured inverse assigns 8 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 135.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u136

Input 136 spells 88 and reads back as 136 on the parent and 136 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 136. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 8. The parent standard decoder assigns the emitted symbols values 8 and 8. The configured inverse assigns 8 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 136.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u137

Input 137 spells 89 and reads back as 137 on the parent and 137 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 137. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 9. The parent standard decoder assigns the emitted symbols values 8 and 9. The configured inverse assigns 8 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 137.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u138

Input 138 spells 8A and reads back as 138 on the parent and 138 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 138. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 10. The parent standard decoder assigns the emitted symbols values 8 and 10. The configured inverse assigns 8 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 138.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u139

Input 139 spells 8B and reads back as 139 on the parent and 139 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 139. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 11. The parent standard decoder assigns the emitted symbols values 8 and 11. The configured inverse assigns 8 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 139.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u140

Input 140 spells 8C and reads back as 140 on the parent and 140 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 140. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 12. The parent standard decoder assigns the emitted symbols values 8 and 12. The configured inverse assigns 8 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 140.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u141

Input 141 spells 8D and reads back as 141 on the parent and 141 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 141. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 13. The parent standard decoder assigns the emitted symbols values 8 and 13. The configured inverse assigns 8 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 141.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u142

Input 142 spells 8E and reads back as 142 on the parent and 142 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 142. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 14. The parent standard decoder assigns the emitted symbols values 8 and 14. The configured inverse assigns 8 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 142.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u143

Input 143 spells 8F and reads back as 143 on the parent and 143 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 143. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 8 and 15. The parent standard decoder assigns the emitted symbols values 8 and 15. The configured inverse assigns 8 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 143.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u144

Input 144 spells 91 and reads back as 145 on the parent and 144 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 144. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 0. The parent standard decoder assigns the emitted symbols values 9 and 1. The configured inverse assigns 9 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 144.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u145

Input 145 spells 90 and reads back as 144 on the parent and 145 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 145. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 1. The parent standard decoder assigns the emitted symbols values 9 and 0. The configured inverse assigns 9 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 145.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u146

Input 146 spells 92 and reads back as 146 on the parent and 146 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 146. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 2. The parent standard decoder assigns the emitted symbols values 9 and 2. The configured inverse assigns 9 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 146.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u147

Input 147 spells 93 and reads back as 147 on the parent and 147 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 147. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 3. The parent standard decoder assigns the emitted symbols values 9 and 3. The configured inverse assigns 9 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 147.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u148

Input 148 spells 94 and reads back as 148 on the parent and 148 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 148. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 4. The parent standard decoder assigns the emitted symbols values 9 and 4. The configured inverse assigns 9 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 148.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u149

Input 149 spells 95 and reads back as 149 on the parent and 149 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 149. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 5. The parent standard decoder assigns the emitted symbols values 9 and 5. The configured inverse assigns 9 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 149.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u150

Input 150 spells 96 and reads back as 150 on the parent and 150 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 150. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 6. The parent standard decoder assigns the emitted symbols values 9 and 6. The configured inverse assigns 9 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 150.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u151

Input 151 spells 97 and reads back as 151 on the parent and 151 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 151. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 7. The parent standard decoder assigns the emitted symbols values 9 and 7. The configured inverse assigns 9 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 151.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u152

Input 152 spells 98 and reads back as 152 on the parent and 152 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 152. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 8. The parent standard decoder assigns the emitted symbols values 9 and 8. The configured inverse assigns 9 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 152.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u153

Input 153 spells 99 and reads back as 153 on the parent and 153 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 153. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 9. The parent standard decoder assigns the emitted symbols values 9 and 9. The configured inverse assigns 9 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 153.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u154

Input 154 spells 9A and reads back as 154 on the parent and 154 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 154. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 10. The parent standard decoder assigns the emitted symbols values 9 and 10. The configured inverse assigns 9 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 154.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u155

Input 155 spells 9B and reads back as 155 on the parent and 155 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 155. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 11. The parent standard decoder assigns the emitted symbols values 9 and 11. The configured inverse assigns 9 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 155.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u156

Input 156 spells 9C and reads back as 156 on the parent and 156 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 156. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 12. The parent standard decoder assigns the emitted symbols values 9 and 12. The configured inverse assigns 9 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 156.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u157

Input 157 spells 9D and reads back as 157 on the parent and 157 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 157. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 13. The parent standard decoder assigns the emitted symbols values 9 and 13. The configured inverse assigns 9 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 157.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u158

Input 158 spells 9E and reads back as 158 on the parent and 158 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 158. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 14. The parent standard decoder assigns the emitted symbols values 9 and 14. The configured inverse assigns 9 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 158.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u159

Input 159 spells 9F and reads back as 159 on the parent and 159 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 159. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 9 and 15. The parent standard decoder assigns the emitted symbols values 9 and 15. The configured inverse assigns 9 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 159.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u160

Input 160 spells A1 and reads back as 161 on the parent and 160 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 160. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 0. The parent standard decoder assigns the emitted symbols values 10 and 1. The configured inverse assigns 10 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 160.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u161

Input 161 spells A0 and reads back as 160 on the parent and 161 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 161. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 1. The parent standard decoder assigns the emitted symbols values 10 and 0. The configured inverse assigns 10 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 161.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u162

Input 162 spells A2 and reads back as 162 on the parent and 162 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 162. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 2. The parent standard decoder assigns the emitted symbols values 10 and 2. The configured inverse assigns 10 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 162.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u163

Input 163 spells A3 and reads back as 163 on the parent and 163 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 163. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 3. The parent standard decoder assigns the emitted symbols values 10 and 3. The configured inverse assigns 10 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 163.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u164

Input 164 spells A4 and reads back as 164 on the parent and 164 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 164. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 4. The parent standard decoder assigns the emitted symbols values 10 and 4. The configured inverse assigns 10 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 164.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u165

Input 165 spells A5 and reads back as 165 on the parent and 165 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 165. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 5. The parent standard decoder assigns the emitted symbols values 10 and 5. The configured inverse assigns 10 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 165.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u166

Input 166 spells A6 and reads back as 166 on the parent and 166 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 166. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 6. The parent standard decoder assigns the emitted symbols values 10 and 6. The configured inverse assigns 10 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 166.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u167

Input 167 spells A7 and reads back as 167 on the parent and 167 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 167. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 7. The parent standard decoder assigns the emitted symbols values 10 and 7. The configured inverse assigns 10 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 167.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u168

Input 168 spells A8 and reads back as 168 on the parent and 168 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 168. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 8. The parent standard decoder assigns the emitted symbols values 10 and 8. The configured inverse assigns 10 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 168.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u169

Input 169 spells A9 and reads back as 169 on the parent and 169 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 169. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 9. The parent standard decoder assigns the emitted symbols values 10 and 9. The configured inverse assigns 10 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 169.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u170

Input 170 spells AA and reads back as 170 on the parent and 170 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 170. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 10. The parent standard decoder assigns the emitted symbols values 10 and 10. The configured inverse assigns 10 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 170.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u171

Input 171 spells AB and reads back as 171 on the parent and 171 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 171. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 11. The parent standard decoder assigns the emitted symbols values 10 and 11. The configured inverse assigns 10 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 171.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u172

Input 172 spells AC and reads back as 172 on the parent and 172 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 172. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 12. The parent standard decoder assigns the emitted symbols values 10 and 12. The configured inverse assigns 10 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 172.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u173

Input 173 spells AD and reads back as 173 on the parent and 173 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 173. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 13. The parent standard decoder assigns the emitted symbols values 10 and 13. The configured inverse assigns 10 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 173.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u174

Input 174 spells AE and reads back as 174 on the parent and 174 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 174. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 14. The parent standard decoder assigns the emitted symbols values 10 and 14. The configured inverse assigns 10 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 174.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u175

Input 175 spells AF and reads back as 175 on the parent and 175 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 175. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 10 and 15. The parent standard decoder assigns the emitted symbols values 10 and 15. The configured inverse assigns 10 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 175.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u176

Input 176 spells B1 and reads back as 177 on the parent and 176 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 176. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 0. The parent standard decoder assigns the emitted symbols values 11 and 1. The configured inverse assigns 11 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 176.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u177

Input 177 spells B0 and reads back as 176 on the parent and 177 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 177. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 1. The parent standard decoder assigns the emitted symbols values 11 and 0. The configured inverse assigns 11 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 177.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u178

Input 178 spells B2 and reads back as 178 on the parent and 178 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 178. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 2. The parent standard decoder assigns the emitted symbols values 11 and 2. The configured inverse assigns 11 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 178.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u179

Input 179 spells B3 and reads back as 179 on the parent and 179 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 179. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 3. The parent standard decoder assigns the emitted symbols values 11 and 3. The configured inverse assigns 11 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 179.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u180

Input 180 spells B4 and reads back as 180 on the parent and 180 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 180. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 4. The parent standard decoder assigns the emitted symbols values 11 and 4. The configured inverse assigns 11 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 180.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u181

Input 181 spells B5 and reads back as 181 on the parent and 181 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 181. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 5. The parent standard decoder assigns the emitted symbols values 11 and 5. The configured inverse assigns 11 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 181.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u182

Input 182 spells B6 and reads back as 182 on the parent and 182 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 182. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 6. The parent standard decoder assigns the emitted symbols values 11 and 6. The configured inverse assigns 11 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 182.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u183

Input 183 spells B7 and reads back as 183 on the parent and 183 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 183. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 7. The parent standard decoder assigns the emitted symbols values 11 and 7. The configured inverse assigns 11 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 183.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u184

Input 184 spells B8 and reads back as 184 on the parent and 184 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 184. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 8. The parent standard decoder assigns the emitted symbols values 11 and 8. The configured inverse assigns 11 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 184.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u185

Input 185 spells B9 and reads back as 185 on the parent and 185 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 185. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 9. The parent standard decoder assigns the emitted symbols values 11 and 9. The configured inverse assigns 11 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 185.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u186

Input 186 spells BA and reads back as 186 on the parent and 186 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 186. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 10. The parent standard decoder assigns the emitted symbols values 11 and 10. The configured inverse assigns 11 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 186.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u187

Input 187 spells BB and reads back as 187 on the parent and 187 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 187. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 11. The parent standard decoder assigns the emitted symbols values 11 and 11. The configured inverse assigns 11 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 187.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u188

Input 188 spells BC and reads back as 188 on the parent and 188 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 188. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 12. The parent standard decoder assigns the emitted symbols values 11 and 12. The configured inverse assigns 11 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 188.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u189

Input 189 spells BD and reads back as 189 on the parent and 189 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 189. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 13. The parent standard decoder assigns the emitted symbols values 11 and 13. The configured inverse assigns 11 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 189.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u190

Input 190 spells BE and reads back as 190 on the parent and 190 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 190. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 14. The parent standard decoder assigns the emitted symbols values 11 and 14. The configured inverse assigns 11 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 190.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u191

Input 191 spells BF and reads back as 191 on the parent and 191 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 191. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 11 and 15. The parent standard decoder assigns the emitted symbols values 11 and 15. The configured inverse assigns 11 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 191.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u192

Input 192 spells C1 and reads back as 193 on the parent and 192 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 192. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 0. The parent standard decoder assigns the emitted symbols values 12 and 1. The configured inverse assigns 12 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 192.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u193

Input 193 spells C0 and reads back as 192 on the parent and 193 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 193. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 1. The parent standard decoder assigns the emitted symbols values 12 and 0. The configured inverse assigns 12 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 193.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u194

Input 194 spells C2 and reads back as 194 on the parent and 194 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 194. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 2. The parent standard decoder assigns the emitted symbols values 12 and 2. The configured inverse assigns 12 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 194.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u195

Input 195 spells C3 and reads back as 195 on the parent and 195 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 195. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 3. The parent standard decoder assigns the emitted symbols values 12 and 3. The configured inverse assigns 12 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 195.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u196

Input 196 spells C4 and reads back as 196 on the parent and 196 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 196. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 4. The parent standard decoder assigns the emitted symbols values 12 and 4. The configured inverse assigns 12 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 196.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u197

Input 197 spells C5 and reads back as 197 on the parent and 197 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 197. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 5. The parent standard decoder assigns the emitted symbols values 12 and 5. The configured inverse assigns 12 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 197.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u198

Input 198 spells C6 and reads back as 198 on the parent and 198 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 198. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 6. The parent standard decoder assigns the emitted symbols values 12 and 6. The configured inverse assigns 12 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 198.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u199

Input 199 spells C7 and reads back as 199 on the parent and 199 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 199. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 7. The parent standard decoder assigns the emitted symbols values 12 and 7. The configured inverse assigns 12 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 199.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u200

Input 200 spells C8 and reads back as 200 on the parent and 200 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 200. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 8. The parent standard decoder assigns the emitted symbols values 12 and 8. The configured inverse assigns 12 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 200.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u201

Input 201 spells C9 and reads back as 201 on the parent and 201 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 201. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 9. The parent standard decoder assigns the emitted symbols values 12 and 9. The configured inverse assigns 12 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 201.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u202

Input 202 spells CA and reads back as 202 on the parent and 202 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 202. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 10. The parent standard decoder assigns the emitted symbols values 12 and 10. The configured inverse assigns 12 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 202.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u203

Input 203 spells CB and reads back as 203 on the parent and 203 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 203. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 11. The parent standard decoder assigns the emitted symbols values 12 and 11. The configured inverse assigns 12 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 203.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u204

Input 204 spells CC and reads back as 204 on the parent and 204 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 204. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 12. The parent standard decoder assigns the emitted symbols values 12 and 12. The configured inverse assigns 12 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 204.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u205

Input 205 spells CD and reads back as 205 on the parent and 205 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 205. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 13. The parent standard decoder assigns the emitted symbols values 12 and 13. The configured inverse assigns 12 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 205.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u206

Input 206 spells CE and reads back as 206 on the parent and 206 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 206. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 14. The parent standard decoder assigns the emitted symbols values 12 and 14. The configured inverse assigns 12 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 206.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u207

Input 207 spells CF and reads back as 207 on the parent and 207 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 207. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 12 and 15. The parent standard decoder assigns the emitted symbols values 12 and 15. The configured inverse assigns 12 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 207.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u208

Input 208 spells D1 and reads back as 209 on the parent and 208 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 208. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 0. The parent standard decoder assigns the emitted symbols values 13 and 1. The configured inverse assigns 13 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 208.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u209

Input 209 spells D0 and reads back as 208 on the parent and 209 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 209. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 1. The parent standard decoder assigns the emitted symbols values 13 and 0. The configured inverse assigns 13 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 209.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u210

Input 210 spells D2 and reads back as 210 on the parent and 210 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 210. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 2. The parent standard decoder assigns the emitted symbols values 13 and 2. The configured inverse assigns 13 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 210.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u211

Input 211 spells D3 and reads back as 211 on the parent and 211 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 211. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 3. The parent standard decoder assigns the emitted symbols values 13 and 3. The configured inverse assigns 13 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 211.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u212

Input 212 spells D4 and reads back as 212 on the parent and 212 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 212. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 4. The parent standard decoder assigns the emitted symbols values 13 and 4. The configured inverse assigns 13 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 212.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u213

Input 213 spells D5 and reads back as 213 on the parent and 213 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 213. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 5. The parent standard decoder assigns the emitted symbols values 13 and 5. The configured inverse assigns 13 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 213.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u214

Input 214 spells D6 and reads back as 214 on the parent and 214 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 214. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 6. The parent standard decoder assigns the emitted symbols values 13 and 6. The configured inverse assigns 13 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 214.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u215

Input 215 spells D7 and reads back as 215 on the parent and 215 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 215. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 7. The parent standard decoder assigns the emitted symbols values 13 and 7. The configured inverse assigns 13 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 215.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u216

Input 216 spells D8 and reads back as 216 on the parent and 216 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 216. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 8. The parent standard decoder assigns the emitted symbols values 13 and 8. The configured inverse assigns 13 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 216.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u217

Input 217 spells D9 and reads back as 217 on the parent and 217 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 217. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 9. The parent standard decoder assigns the emitted symbols values 13 and 9. The configured inverse assigns 13 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 217.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u218

Input 218 spells DA and reads back as 218 on the parent and 218 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 218. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 10. The parent standard decoder assigns the emitted symbols values 13 and 10. The configured inverse assigns 13 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 218.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u219

Input 219 spells DB and reads back as 219 on the parent and 219 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 219. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 11. The parent standard decoder assigns the emitted symbols values 13 and 11. The configured inverse assigns 13 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 219.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u220

Input 220 spells DC and reads back as 220 on the parent and 220 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 220. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 12. The parent standard decoder assigns the emitted symbols values 13 and 12. The configured inverse assigns 13 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 220.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u221

Input 221 spells DD and reads back as 221 on the parent and 221 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 221. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 13. The parent standard decoder assigns the emitted symbols values 13 and 13. The configured inverse assigns 13 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 221.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u222

Input 222 spells DE and reads back as 222 on the parent and 222 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 222. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 14. The parent standard decoder assigns the emitted symbols values 13 and 14. The configured inverse assigns 13 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 222.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u223

Input 223 spells DF and reads back as 223 on the parent and 223 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 223. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 13 and 15. The parent standard decoder assigns the emitted symbols values 13 and 15. The configured inverse assigns 13 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 223.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u224

Input 224 spells E1 and reads back as 225 on the parent and 224 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 224. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 0. The parent standard decoder assigns the emitted symbols values 14 and 1. The configured inverse assigns 14 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 224.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u225

Input 225 spells E0 and reads back as 224 on the parent and 225 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 225. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 1. The parent standard decoder assigns the emitted symbols values 14 and 0. The configured inverse assigns 14 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 225.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u226

Input 226 spells E2 and reads back as 226 on the parent and 226 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 226. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 2. The parent standard decoder assigns the emitted symbols values 14 and 2. The configured inverse assigns 14 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 226.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u227

Input 227 spells E3 and reads back as 227 on the parent and 227 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 227. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 3. The parent standard decoder assigns the emitted symbols values 14 and 3. The configured inverse assigns 14 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 227.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u228

Input 228 spells E4 and reads back as 228 on the parent and 228 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 228. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 4. The parent standard decoder assigns the emitted symbols values 14 and 4. The configured inverse assigns 14 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 228.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u229

Input 229 spells E5 and reads back as 229 on the parent and 229 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 229. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 5. The parent standard decoder assigns the emitted symbols values 14 and 5. The configured inverse assigns 14 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 229.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u230

Input 230 spells E6 and reads back as 230 on the parent and 230 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 230. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 6. The parent standard decoder assigns the emitted symbols values 14 and 6. The configured inverse assigns 14 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 230.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u231

Input 231 spells E7 and reads back as 231 on the parent and 231 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 231. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 7. The parent standard decoder assigns the emitted symbols values 14 and 7. The configured inverse assigns 14 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 231.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u232

Input 232 spells E8 and reads back as 232 on the parent and 232 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 232. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 8. The parent standard decoder assigns the emitted symbols values 14 and 8. The configured inverse assigns 14 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 232.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u233

Input 233 spells E9 and reads back as 233 on the parent and 233 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 233. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 9. The parent standard decoder assigns the emitted symbols values 14 and 9. The configured inverse assigns 14 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 233.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u234

Input 234 spells EA and reads back as 234 on the parent and 234 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 234. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 10. The parent standard decoder assigns the emitted symbols values 14 and 10. The configured inverse assigns 14 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 234.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u235

Input 235 spells EB and reads back as 235 on the parent and 235 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 235. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 11. The parent standard decoder assigns the emitted symbols values 14 and 11. The configured inverse assigns 14 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 235.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u236

Input 236 spells EC and reads back as 236 on the parent and 236 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 236. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 12. The parent standard decoder assigns the emitted symbols values 14 and 12. The configured inverse assigns 14 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 236.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u237

Input 237 spells ED and reads back as 237 on the parent and 237 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 237. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 13. The parent standard decoder assigns the emitted symbols values 14 and 13. The configured inverse assigns 14 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 237.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u238

Input 238 spells EE and reads back as 238 on the parent and 238 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 238. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 14. The parent standard decoder assigns the emitted symbols values 14 and 14. The configured inverse assigns 14 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 238.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u239

Input 239 spells EF and reads back as 239 on the parent and 239 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 239. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 14 and 15. The parent standard decoder assigns the emitted symbols values 14 and 15. The configured inverse assigns 14 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 239.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u240

Input 240 spells F1 and reads back as 241 on the parent and 240 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 240. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 0. The parent standard decoder assigns the emitted symbols values 15 and 1. The configured inverse assigns 15 and 0.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 240.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u241

Input 241 spells F0 and reads back as 240 on the parent and 241 on the landing. Spelling and recovery together are false on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 241. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 1. The parent standard decoder assigns the emitted symbols values 15 and 0. The configured inverse assigns 15 and 1.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 241.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u242

Input 242 spells F2 and reads back as 242 on the parent and 242 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 242. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 2. The parent standard decoder assigns the emitted symbols values 15 and 2. The configured inverse assigns 15 and 2.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 242.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u243

Input 243 spells F3 and reads back as 243 on the parent and 243 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 243. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 3. The parent standard decoder assigns the emitted symbols values 15 and 3. The configured inverse assigns 15 and 3.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 243.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u244

Input 244 spells F4 and reads back as 244 on the parent and 244 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 244. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 4. The parent standard decoder assigns the emitted symbols values 15 and 4. The configured inverse assigns 15 and 4.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 244.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u245

Input 245 spells F5 and reads back as 245 on the parent and 245 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 245. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 5. The parent standard decoder assigns the emitted symbols values 15 and 5. The configured inverse assigns 15 and 5.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 245.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u246

Input 246 spells F6 and reads back as 246 on the parent and 246 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 246. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 6. The parent standard decoder assigns the emitted symbols values 15 and 6. The configured inverse assigns 15 and 6.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 246.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u247

Input 247 spells F7 and reads back as 247 on the parent and 247 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 247. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 7. The parent standard decoder assigns the emitted symbols values 15 and 7. The configured inverse assigns 15 and 7.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 247.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u248

Input 248 spells F8 and reads back as 248 on the parent and 248 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 248. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 8. The parent standard decoder assigns the emitted symbols values 15 and 8. The configured inverse assigns 15 and 8.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 248.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u249

Input 249 spells F9 and reads back as 249 on the parent and 249 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 249. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 9. The parent standard decoder assigns the emitted symbols values 15 and 9. The configured inverse assigns 15 and 9.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 249.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u250

Input 250 spells FA and reads back as 250 on the parent and 250 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 250. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 10. The parent standard decoder assigns the emitted symbols values 15 and 10. The configured inverse assigns 15 and 10.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 250.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u251

Input 251 spells FB and reads back as 251 on the parent and 251 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 251. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 11. The parent standard decoder assigns the emitted symbols values 15 and 11. The configured inverse assigns 15 and 11.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 251.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u252

Input 252 spells FC and reads back as 252 on the parent and 252 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 252. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 12. The parent standard decoder assigns the emitted symbols values 15 and 12. The configured inverse assigns 15 and 12.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 252.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u253

Input 253 spells FD and reads back as 253 on the parent and 253 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 253. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 13. The parent standard decoder assigns the emitted symbols values 15 and 13. The configured inverse assigns 15 and 13.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 253.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u254

Input 254 spells FE and reads back as 254 on the parent and 254 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 254. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 14. The parent standard decoder assigns the emitted symbols values 15 and 14. The configured inverse assigns 15 and 14.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 254.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

### Challenge · RT.u255

Input 255 spells FF and reads back as 255 on the parent and 255 on the landing. Spelling and recovery together are true on the parent and true on the landing.

One fresh Base16 with the ASCII table 1023456789ABCDEF and unsigned byte 255. Check both emitted positions and decode that same array on the same receiver.

The two digit positions are 15 and 15. The parent standard decoder assigns the emitted symbols values 15 and 15. The configured inverse assigns 15 and 15.

Falsifier — A different predicate result on either pin falsifies this prediction. RT.keys independently tests the exact tuple for 255.

Independent control — RT.3

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

## Preservation and coverage

Registered controls include RT.3, RT.6.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property RT.strict.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 2 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 39.3 minutes after submission.

[`20261210-064739-pr-commons-codec-434-review-61cef2c9` job specification](../../../../../../../jobs/2026/12/10/20261210-064739-pr-commons-codec-434-review-61cef2c9.json)

[Execution record and original classpath](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/execution.json)

lookup: llm-dlc/loops/pr-commons-codec-434-6273afdee9af-brief.earlier-work.json. predecessor: verification/projects/apache/commons-codec/434/143dd5228c02e8ea5db8414aedd9efdb4f9d19ee-f890da3cb5320745009160065ffe95aeb23b91a1/assessments/commission05-first/plan-revisions/1.plan.json. predecessorSha256: 2747ed802b0136a19d985f27ebe04fb52108c49cfab9f3a592cdcc09c1b3492a. previousReport: verification/projects/apache/commons-codec/434/143dd5228c02e8ea5db8414aedd9efdb4f9d19ee-f890da3cb5320745009160065ffe95aeb23b91a1/assessments/commission05-first/review.md. inputs: ['verification/experiments/first-attempt-evidence-hardening/codec-roundtrip.md', 'verification/experiments/first-attempt-evidence-hardening/inputs/codec-434.json']. basis: Assisted, evaluator-directed successor. The previous assessment measured a different binary alphabet and a decoder input constructed independently. Its score and evidence stand. The original runtime and readiness receipt apply on these same two pins.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
