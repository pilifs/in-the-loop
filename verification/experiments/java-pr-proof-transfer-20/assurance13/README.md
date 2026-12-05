# StringUtils #1875 and all nonpositive offsets

The directed statement uses `StringUtils.abbreviate("abcdefghijklmnop", offset, 10)` and compares the returned string to `"abcdefg..."`. Its domain contains 2,147,483,649 signed Java ints, including zero. The study literal has 16 ASCII characters. The upstream test helper in the landed revision uses 15 characters, which changes the overflow cutpoint by one.

| Source side | Inclusive signed interval | Expected return from the independent analysis |
| --- | ---: | --- |
| Parent | −2,147,483,648 through −2,147,483,632 | `...jklmnop` |
| Parent | −2,147,483,631 through 0 | `abcdefg...` |
| Fix | −2,147,483,648 through 0 | `abcdefg...` |

The public overload supplies the three-dot marker. The common implementation compares the remaining input length to `10-3=7`. The parent computes `16-offset` in 32 bits. Its mathematical value first exceeds `Integer.MAX_VALUE` at offset −2,147,483,632, and wraps to a negative signed value at that offset and the 16 smaller ones. This selects the suffix beginning at index 9. The fix sign-extends both operands before subtracting in 64 bits. The result lies between 16 and 2,147,483,664 inclusive. It always exceeds 7, and every offset in the domain satisfies the following head-branch guard. The two candidate cut positions are inside this ASCII string and split no surrogate pair.

## Checked transfer

`assure13.py` binds the JAR to the original side’s readiness receipt. `class13.py` reads the methods, code arrays, exception tables, exact JVM descriptors, branches and resolved constant-pool references directly from the bound class bytes. It rejects cyclic or malformed branch destinations and unsupported opcodes in the selected methods. The JSON includes code and class digests, reached and unreachable instruction offsets, and every call site with its owner, name and descriptor.

`signed13.py` transfers the actual instructions of both `abbreviate` entry methods, `isEmpty`, and `splitsSurrogatePair`. It also binds the recursive delegate body whose call is unreachable here. Integer values are affine functions of the offset on disjoint inclusive intervals. For every 32- or 64-bit arithmetic instruction the checker divides its mathematical range at signed wrap boundaries. For each comparison it intersects the intervals with the integer less-than, equality and greater-than conditions. Every split and method return must cover the incoming interval, with neither a gap nor an overlap. The normal-return partition must equal the independently calculated table above.

The JDK boundary consists of the reached operations recorded in the JSON. The evaluator models UTF-16 length, indexed character access and slicing on concrete ASCII strings, Java’s surrogate ranges, and a fresh mutable StringBuilder with its append and string-conversion semantics. Its result is conditional on those operations, successful allocations, and ordinary initialized JVM classes. The upstream code is interpreted on its recorded bytecode. The checker makes no claim about arbitrary text, markers, positive offsets, exceptional resource conditions or JDK implementation internals.

The three falsifiers ask different questions. An otherwise identical source literal ending in `q` fails the input binding. A same-length but wrong expected result fails equality on a reachable normal return. On the fixed class, an additional counterfactual truncates the unique long subtraction to a signed int before widening its result again. The modified transfer must recover the parent's 17-offset error partition. That control is explicitly recorded as a synthetic alternative.

## Queued execution

```sh
javac --release 8 -proc:none -cp "$BOUND_CLASSPATH" -d "$CALLER" P13SignedCaller.java
python3 assure13.py --side "$SIDE" --jar "$ORIGINAL_JAR" --caller-class "$CALLER/P13SignedCaller.class" --out "$RESULT"
java -cp "$CALLER:$BOUND_CLASSPATH" P13SignedCaller witness "$SIDE" -2147483648
java -cp "$CALLER:$BOUND_CLASSPATH" P13SignedCaller witness "$SIDE" -2147483632
java -cp "$CALLER:$BOUND_CLASSPATH" P13SignedCaller witness "$SIDE" -2147483631
java -cp "$CALLER:$BOUND_CLASSPATH" P13SignedCaller control "$SIDE" 0
```

`SIDE` is `parent` or `fix`. The optional caller-class argument checks the complete bytecode of `observe(int)`, including its input literal, width, descriptor and return. The independent JVM witness records the returned value and loaded class digest. The separate control evaluates the deliberately negated equality *after* that call at offset zero. It must be false on both sides. A parent counterexample and rejection of the negated control therefore have separate records and interpretations.
