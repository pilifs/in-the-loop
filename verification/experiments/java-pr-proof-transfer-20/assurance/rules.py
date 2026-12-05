"""Three case-specific rules. JVM operations are matched in complete control-flow order."""
import ast
from collections import Counter

TREE = "org/apache/commons/collections4/list/TreeList"
ITER = TREE + "$TreeListIterator"
ARRAYS = "org/apache/commons/lang3/ArrayUtils"
INTS = "com/google/common/primitives/Ints"
PRE = "com/google/common/base/Preconditions"
OWNERS = {"14": TREE, "15": ARRAYS, "20": INTS}
PUBSTATIC = ("public", "static")
INTEGER_MAX = 2**31 - 1


def linear(node):
    """Coefficient map of an integer affine expression. Every accepted tree is explicit."""
    if isinstance(node, ast.Name):
        return Counter({node.id: 1})
    if isinstance(node, ast.Constant) and type(node.value) == int:
        return Counter({"#": node.value})
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
        result = linear(node.left)
        if isinstance(node.op, ast.Add):
            result.update(linear(node.right))
        else:
            result.subtract(linear(node.right))
        return result
    raise ValueError("Unexpected affine expression")


def inequalities(facts, certificates):
    """Check that each goal is identically a sum of indicated nonnegative premises."""
    def expression(text):
        return linear(ast.parse(text, mode="eval").body)
    result = []
    for name, goal, summands in certificates:
        remainder = expression(goal)
        for premise in summands:
            if premise not in facts and not (premise.isdigit() and int(premise) >= 0):
                raise ValueError("Numeric certificate cites an unknown premise " + premise)
            remainder.subtract(expression(premise))
        if any(remainder.values()):
            raise ValueError("Failed integer identity for " + name)
        result.append({"goalNonnegative": goal, "name": name, "sumOf": summands})
    return result


def tree(c, side, reject):
    guard = f"aload_0 | iload_1 | iconst_0 | aload_0 | invokevirtual {TREE}.size:()I"
    guard_call = f"invokespecial {TREE}.checkInterval:(III)V"
    mod = f"aload_0 | dup | getfield {TREE}.modCount:I | iconst_1 | iadd | putfield {TREE}.modCount:I"
    for name, desc, condition in [
        ("add", "(ILjava/lang/Object;)V", guard + " | " + guard_call),
        ("remove", "(I)Ljava/lang/Object;", guard + " | iconst_1 | isub | " + guard_call),
    ]:
        ordered = condition + " | " + mod if side == "fix" else mod + " | " + condition
        c.matches(TREE, name, desc, ordered, flags=("public",), prefix=True)
    c.matches(TREE, "size", "()I", f"aload_0 | getfield {TREE}.size:I | ireturn", flags=("public",))
    c.matches(TREE, "checkInterval", "(III)V", f"""
        iload_1 | iload_2 | iload_3 | aload_0 | invokevirtual {TREE}.size:()I
        invokestatic {TREE}.checkInterval:(IIII)V | return
    """, flags=("private",))
    c.matches(TREE, "checkInterval", "(IIII)V", """
        iload_0 | iload_1 | if_icmplt @out | iload_0 | iload_2 | if_icmple @valid
        out: | new java/lang/IndexOutOfBoundsException | dup | new java/lang/StringBuilder | dup
        invokespecial java/lang/StringBuilder.<init>:()V | string Invalid index:
        invokevirtual java/lang/StringBuilder.append:(Ljava/lang/String;)Ljava/lang/StringBuilder;
        iload_0 | invokevirtual java/lang/StringBuilder.append:(I)Ljava/lang/StringBuilder;
        string , size= | invokevirtual java/lang/StringBuilder.append:(Ljava/lang/String;)Ljava/lang/StringBuilder;
        iload_3 | invokevirtual java/lang/StringBuilder.append:(I)Ljava/lang/StringBuilder;
        invokevirtual java/lang/StringBuilder.toString:()Ljava/lang/String;
        invokespecial java/lang/IndexOutOfBoundsException.<init>:(Ljava/lang/String;)V | athrow
        valid: | return
    """, flags=("private", "static"))
    tree_ref = "L" + TREE + ";"
    node = TREE + "$AVLNode"
    node_ref = "L" + node + ";"
    c.matches(TREE, "listIterator", "(I)Ljava/util/ListIterator;", f"""
        new {ITER} | dup | aload_0 | iload_1 | invokespecial {ITER}.<init>:({tree_ref}I)V | areturn
    """, flags=("public",))
    c.matches(ITER, "<init>", f"({tree_ref}I)V", f"""
        aload_0 | invokespecial java/lang/Object.<init>:()V
        iload_2 | iconst_0 | aload_1 | invokevirtual {TREE}.size:()I
        aload_1 | invokevirtual {TREE}.size:()I | invokestatic {TREE}.access$000:(IIII)V
        aload_0 | aload_1 | putfield {ITER}.parent:{tree_ref}
        aload_0 | aload_1 | invokestatic {TREE}.access$100:({tree_ref})I | putfield {ITER}.expectedModCount:I
        aload_0 | aload_1 | invokestatic {TREE}.access$200:({tree_ref}){node_ref} | ifnonnull @root
        aconst_null | goto @next
        root: | aload_1 | invokestatic {TREE}.access$200:({tree_ref}){node_ref}
        iload_2 | invokevirtual {node}.get:(I){node_ref}
        next: | putfield {ITER}.next:{node_ref} | aload_0 | iload_2 | putfield {ITER}.nextIndex:I
        aload_0 | iconst_m1 | putfield {ITER}.currentIndex:I | return
    """)
    c.matches(TREE, "access$200", f"({tree_ref}){node_ref}",
              f"aload_0 | getfield {TREE}.root:{node_ref} | areturn", flags=("static",))
    c.matches(TREE, "access$000", "(IIII)V",
              f"iload_0 | iload_1 | iload_2 | iload_3 | invokestatic {TREE}.checkInterval:(IIII)V | return",
              flags=("static",))
    for bridge in ("access$100", "access$300"):
        c.matches(TREE, bridge, f"({tree_ref})I", f"aload_0 | getfield {TREE}.modCount:I | ireturn",
                  flags=("static",))
    c.matches(ITER, "next", "()Ljava/lang/Object;", f"aload_0 | invokevirtual {ITER}.checkModCount:()V",
              flags=("public",), prefix=True)
    c.matches(ITER, "checkModCount", "()V", f"""
        aload_0 | getfield {ITER}.parent:{tree_ref} | invokestatic {TREE}.access$300:({tree_ref})I
        aload_0 | getfield {ITER}.expectedModCount:I | if_icmpeq @valid
        new java/util/ConcurrentModificationException | dup
        invokespecial java/util/ConcurrentModificationException.<init>:()V | athrow
        valid: | return
    """)
    return {"status": "guard and iterator check ordering established",
            "domain": "Exact TreeList and its own iterator, initially valid and synchronized. One rejected indexed edit.",
            "observedOrder": "range guard before modCount increment" if side == "fix" else "modCount increment before range guard",
            "interpretation": "The rejected edit preserves the counter seen by the iterator." if side == "fix"
                              else "The rejected edit advances the counter and the saved iterator fails its next check.",
            "limits": "Bytecode ordering and exceptional-path witness. Round-trip iterator contents are observed separately on the JVM."}


def search_loop(range_entry, omit_last=False):
    inclusive_bound = "isub" if omit_last else "isub | iconst_1 | iadd"
    if range_entry:
        start = "iload_2"
        stop = "iload_3"
        i, j = "iload 4", "iload 5"
        init_i, init_j = "istore 4", "istore 5"
        inc_i, inc_j = "iinc 4 1", "iinc 5 1"
    else:
        start = "iconst_0"
        stop = "aload_0 | arraylength"
        i, j = "iload_2", "iload_3"
        init_i, init_j = "istore_2", "istore_3"
        inc_i, inc_j = "iinc 2 1", "iinc 3 1"
    both = "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"
    conditions = f"""
        aload_0 | string array | invokestatic {PRE}.checkNotNull:{both} | pop
        aload_1 | string target | invokestatic {PRE}.checkNotNull:{both} | pop
    """
    if range_entry:
        conditions += f"iload_2 | iload_3 | aload_0 | arraylength | invokestatic {PRE}.checkPositionIndexes:(III)V\n"
    return conditions + f"""
        aload_1 | arraylength | ifne @nonempty | {start} | ireturn
        nonempty: | {start} | {init_i}
        outer: | {i} | {stop} | aload_1 | arraylength | {inclusive_bound} | if_icmpge @absent
        iconst_0 | {init_j}
        inner: | {j} | aload_1 | arraylength | if_icmpge @matched
        aload_0 | {i} | {j} | iadd | iaload | aload_1 | {j} | iaload
        if_icmpeq @equal | goto @mismatch
        equal: | {inc_j} | goto @inner
        matched: | {i} | ireturn
        mismatch: | {inc_i} | goto @outer
        absent: | iconst_m1 | ireturn
    """


def search(c, side, reject):
    vector, legacy, scalar = "([I[III)I", "([I[I)I", "([IIII)I"
    both = "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"
    c.matches(PRE, "checkNotNull", both, """
        aload_0 | ifnonnull @valid | new java/lang/NullPointerException | dup | aload_1
        invokestatic com/google/common/base/Platform.stringValueOf:(Ljava/lang/Object;)Ljava/lang/String;
        invokespecial java/lang/NullPointerException.<init>:(Ljava/lang/String;)V | athrow
        valid: | aload_0 | areturn
    """, flags=PUBSTATIC)
    c.matches(PRE, "checkPositionIndexes", "(III)V", f"""
        iload_0 | iflt @invalid | iload_1 | iload_0 | if_icmplt @invalid
        iload_1 | iload_2 | if_icmple @valid
        invalid: | new java/lang/IndexOutOfBoundsException | dup | iload_0 | iload_1 | iload_2
        invokestatic {PRE}.badPositionIndexes:(III)Ljava/lang/String;
        invokespecial java/lang/IndexOutOfBoundsException.<init>:(Ljava/lang/String;)V | athrow
        valid: | return
    """, flags=PUBSTATIC)
    if side == "fix":
        c.matches(INTS, "indexOf", legacy,
                  f"aload_0 | aload_1 | iconst_0 | aload_0 | arraylength | invokestatic {INTS}.indexOf:{vector} | ireturn",
                  flags=PUBSTATIC)
    else:
        c.absent(INTS, "indexOf", vector)
        parent = INTS + "MethodsForWeb"
        c.absent(parent, "indexOf", vector)
        if " extends " + parent.replace("/", ".") + " {" not in c.declarations[INTS] or " extends " in c.declarations[parent]:
            raise ValueError("Unsupported range-method resolution hierarchy")
    desc = vector if side == "fix" else legacy
    body, _ = c.matches(INTS, "indexOf", desc, search_loop(side == "fix"), flags=PUBSTATIC)
    one = "(Ljava/lang/Object;)Ljava/lang/Object;"
    c.matches(PRE, "checkNotNull", one, """
        aload_0 | ifnonnull @valid | new java/lang/NullPointerException | dup
        invokespecial java/lang/NullPointerException.<init>:()V | athrow | valid: | aload_0 | areturn
    """, flags=PUBSTATIC)
    scalar_body, _ = c.matches(INTS, "indexOf", scalar, f"""
        aload_0 | invokestatic {PRE}.checkNotNull:{one} | pop
        iload_2 | iload_3 | aload_0 | arraylength | invokestatic {PRE}.checkPositionIndexes:(III)V
        iload_2 | istore 4
        loop: | iload 4 | iload_3 | if_icmpge @absent
        aload_0 | iload 4 | iaload | iload_1 | if_icmpne @advance | iload 4 | ireturn
        advance: | iinc 4 1 | goto @loop | absent: | iconst_m1 | ireturn
    """, flags=PUBSTATIC)
    scalar_rejection = reject(scalar_body, body)
    scalar_rejection.update(submittedDescriptor=scalar, requiredDescriptor=desc,
                            differentlyTyped=True, forcedBodyAlsoRejected=True,
                            witness="With A=[5,6], T=[5,7] and [0,2), searching for 5 returns 0. T has no occurrence.")
    wrong = list(body)
    index = wrong.index("isub")
    if wrong[index + 1:index + 3] != ["iconst_1", "iadd"]:
        raise ValueError("No checked inclusive upper candidate")
    wrong[index + 1] = "iconst_0"
    wrong_rejection = reject(wrong, body)
    wrong_rejection.update(kind="synthetic decoded-instruction control",
                           witness="A=[99,7,8], T=[7,8], [1,3): bound e-t+0 skips the only candidate i=1."
                                   if side == "fix" else "A=T=[7,8], full range: bound n-t+0 skips index 0.")
    # M is the greatest signed int. Nonnegative facts come from arraylength, entry guards and body branches.
    # At an active inner comparison t>=1, f<=i, i+t<=e and 0<=j<t follow from the matched CFG.
    facts = ["f", "e-f", "n-e", "M-n", "t", "M-t", "t-1", "i-f", "e-i-t", "j", "t-1-j"]
    numeric = inequalities(facts, [
        ("e-t fits lower signed bound", "e-t+M+1", ["f", "e-f", "M-t", "1"]),
        ("e-t fits upper signed bound", "M-(e-t)", ["M-n", "n-e", "t"]),
        ("e-t+1 fits lower signed bound", "e-t+1+M+1", ["f", "e-f", "M-t", "2"]),
        ("e-t+1 fits upper signed bound", "M-(e-t+1)", ["M-n", "n-e", "t-1"]),
        ("haystack index nonnegative", "i+j", ["i-f", "f", "j"]),
        ("haystack index below toIndex", "e-1-(i+j)", ["e-i-t", "t-1-j"]),
        ("haystack index below length", "n-1-(i+j)", ["n-e", "e-i-t", "t-1-j"]),
        ("target index valid", "t-1-j", ["t-1-j"]),
        ("i increment representable", "M-(i+1)", ["M-n", "n-e", "e-i-t", "t-1"]),
        ("j increment representable", "M-(j+1)", ["M-t", "t-1-j"]),
        ("outer body rank is positive", "(e-t+1-i)-1", ["e-i-t"]),
        ("inner body rank is positive", "(t-j)-1", ["t-1-j"]),
        ("outer advance decreases rank by one", "(e-t+1-i)-(e-t+1-(i+1))-1", []),
        ("inner advance decreases rank by one", "(t-j)-(t-(j+1))-1", []),
    ])
    return {"status": "checked bytecode family rule on landed range overload" if side == "fix"
                      else "range overload absent, whole-array preservation rule checked",
            "domain": "Non-null int[] A,T, any Java int elements. A and T may be the same array. "
                      + ("0 <= f <= e <= n=A.length." if side == "fix" else "f=0, e=n=A.length for the legacy overload."),
            "statement": "Return the least i in [f,e] with i+T.length<=e and A[i+j]==T[j] for all 0<=j<T.length. Return -1 if none exists. Both input arrays unchanged.",
            "invariants": [
                "Outer entry: each candidate in [f,i) has a witnessed mismatch. Initially i=f.",
                "Inner entry: A[i+k]==T[k] for every 0<=k<j. Initially j=0. Equal advances j, mismatch advances i and resets j.",
                "Inner exhaustion returns i and all earlier candidates have been eliminated. Outer exhaustion returns -1. An empty target returns f before the bound is formed.",
            ],
            "frame": "Complete loop and guarded helper paths contain only local updates, array lengths, comparisons and reads. No store to either array or call in either loop.",
            "termination": "For nonempty T, an active candidate has outer rank e-t+1-i. The inner rank is t-j. An inner increment decreases the latter. A mismatch decreases the former. Both ranks are finite nonnegative integers on their loops.",
            "integerBasis": {"M": INTEGER_MAX, "n": "A.length", "t": "T.length",
                             "f,e": "half-open range", "i,j": "candidate and target counters", "nonnegativeAtComparison": facts},
            "integerCertificates": numeric,
            "falseCertificates": {"scalarSearch": scalar_rejection, "missingLastCandidate": wrong_rejection},
            "trusted": ["JVM int/array, control-flow and invocation semantics",
                        "javap decoding of the exact recorded class bytes", "reviewed two-loop induction rule in this file"],
            "limits": "Integer array ABI and guarded normal execution only. Other Guava primitive overloads and exceptional-path behavior have separate obligations."}


def concat_code(seed=None):
    helper = f"{ARRAYS}.addExact:(ILjava/lang/Object;)I"
    copy = "invokestatic java/lang/System.arraycopy:(Ljava/lang/Object;ILjava/lang/Object;II)V"
    early_return = ""
    offset = "iload_3"
    if seed == "p15-empty-alias":
        early_return = """
          aload_0 | arraylength | iconst_2 | if_icmpne @ordinary
          aload_0 | iconst_0 | aaload | ifnull @ordinary
          aload_0 | iconst_1 | aaload | ifnull @ordinary
          aload_0 | iconst_1 | aaload | arraylength | ifne @ordinary
          aload_0 | iconst_0 | aaload | areturn
          ordinary:
        """
    if seed == "p15-shift-second":
        offset = ("iload_3 | ifne @nonzero | iconst_0 | goto @length | "
                  "nonzero: | iload_3 | iconst_1 | isub | length:")
    return early_return + f"""
        iconst_0 | istore_1 | aload_0 | astore_2 | aload_2 | arraylength | istore_3
        iconst_0 | istore 4
        lengthLoop: | iload 4 | iload_3 | if_icmpge @allocate
        aload_2 | iload 4 | aaload | astore 5 | iload_1 | aload 5 | invokestatic {helper} | istore_1
        iinc 4 1 | goto @lengthLoop
        allocate: | iload_1 | newarray int | astore_2 | iconst_0 | istore_3
        aload_0 | astore 4 | aload 4 | arraylength | istore 5 | iconst_0 | istore 6
        copyLoop: | iload 6 | iload 5 | if_icmpge @end | aload 4 | iload 6 | aaload | astore 7
        aload 7 | ifnull @next | aload 7 | arraylength | ifle @next
        aload 7 | iconst_0 | aload_2 | {offset} | aload 7 | arraylength | {copy}
        iload_3 | aload 7 | arraylength | iadd | istore_3
        next: | iinc 6 1 | goto @copyLoop
        end: | aload_2 | areturn
    """


def concat(c, side, reject):
    desc = "([[I)[I"
    if side == "parent":
        c.absent(ARRAYS, "concat", desc)
        if " extends " in c.declarations[ARRAYS]:
            raise ValueError("Unsupported concat resolution hierarchy")
        return {"status": "registered overload absent from parent",
                "interpretation": "There is no primary int[][] concat call on this parent. No success, exception or content theorem for it is inferred."}
    copy = "invokestatic java/lang/System.arraycopy:(Ljava/lang/Object;ILjava/lang/Object;II)V"
    body, _ = c.matches(ARRAYS, "concat", desc, concat_code(), flags=PUBSTATIC)
    c.matches(ARRAYS, "getLength", "(Ljava/lang/Object;)I", """
        aload_0 | ifnull @nullArray | aload_0
        invokestatic java/lang/reflect/Array.getLength:(Ljava/lang/Object;)I | goto @result
        nullArray: | iconst_0 | result: | ireturn
    """, flags=PUBSTATIC)
    bridge = ARRAYS + "$MathBridge"
    illegal = "java/lang/IllegalArgumentException"
    failure = (f"new {illegal} | dup | string Total arrays length exceed 2147483639 | "
               f"invokespecial {illegal}.<init>:(Ljava/lang/String;)V | athrow")
    c.matches(ARRAYS, "addExact", "(ILjava/lang/Object;)I", f"""
        start: | iload_0 | aload_1 | invokestatic {ARRAYS}.getLength:(Ljava/lang/Object;)I
        invokestatic {bridge}.addExact:(II)I | istore_2 | iload_2 | int 2147483639 | if_icmple @ok
        {failure}
        ok: | iload_2 | returnPoint: | ireturn
        overflow: | astore_2 | {failure}
    """, flags=("private", "static"), handlers=(("start", "returnPoint", "overflow", "java/lang/ArithmeticException"),))
    c.matches(bridge, "addExact", "(II)I", "iload_0 | iload_1 | invokestatic java/lang/Math.addExact:(II)I | ireturn",
              flags=("static",))
    wrong = list(body)
    site = wrong.index(copy)
    if wrong[site-3:site] != ["iload_3", "aload 7", "arraylength"]:
        raise ValueError("Missing checked copy arguments")
    wrong[site-3] = "iconst_0"
    rejected = reject(wrong, body)
    rejected.update(kind="decoded-instruction control",
                    witness="Constant destination zero overwrites the first row when rows [[11,22],[33]] are copied.")
    # p is the sum before the selected row; the unchanged input-reference sequence gives the same lengths on both passes.
    facts = ["k", "n-k-1", "M-n", "p", "l", "T-p-l", "S-T", "M-S"]
    numeric = inequalities(facts, [
        ("outer increment is representable", "M-(k+1)", ["M-n", "n-k-1"]),
        ("remaining-row rank is positive", "n-k-1", ["n-k-1"]),
        ("row advance decreases rank by one", "(n-k)-(n-(k+1))-1", []),
        ("destination position is nonnegative", "p", ["p"]),
        ("source and destination count is not negative", "l", ["l"]),
        ("copy and length-add endpoint is within result", "T-(p+l)", ["T-p-l"]),
        ("length-add result does not exceed safe cap", "S-(p+l)", ["S-T", "T-p-l"]),
        ("offset increment cannot wrap positive int", "M-(p+l)", ["M-S", "S-T", "T-p-l"]),
    ])
    return {"status": "checked conditional concat family rule",
            "domain": "Non-null int[][] rows. Rows may be null, empty, repeated or share an int[] object. "
                      "The mathematical sum T of non-null row lengths is <= 2147483639 and allocation succeeds.",
            "statement": "Return a fresh int[T] containing each non-null row in order, with equal values. "
                         "The outer references and every input int[] remain unchanged. This includes T=0 and one nonempty row followed by an empty suffix.",
            "invariants": [
                "Pass 1 at k holds p=sum of the lengths of rows before k, treating null as length zero. Checked addExact returns p+l.",
                "The single newarray allocates int[T] before pass 2, so it differs from every pre-existing input, including zero-length inputs.",
                "Pass 2 at k holds position p with result[0:p] equal to the input prefix. A null/empty row skips the copy and position update. A nonempty row copies then advances by its full length.",
                "At k=n, p=T, so every result index belongs to exactly one nonempty row's copy."
            ],
            "copyCall": {"method": copy, "source": "non-null input int[] at k", "sourcePosition": 0,
                         "destination": "sole fresh newarray int[T]", "destinationPosition": "p",
                         "length": "current row length l > 0", "preconditions": [
                             "source.length=l, 0<=0 and 0+l<=source.length",
                             "destination.length=T, 0<=p and p+l<=T, both component types int",
                             "fresh destination cannot alias a source. Input rows may alias each other"
                         ],
                         "assumedContract": "Only destination[p:p+l] changes and receives pre-call source[0:l]. "
                                            "All other destination cells, source cells, references and other objects retain pre-call state."},
            "frame": "The only potential heap mutation after newarray is the exact arraycopy call. All destinations are the fresh result. Neither pass writes outer-array references. Repeated source references therefore present the same row on both passes.",
            "termination": "Both passes increment a bounded outer index by one on every back edge. The exact helper bytecode is loop free. Termination of the guarded standard-library calls is assumed.",
            "integerBasis": {"M": INTEGER_MAX, "S": INTEGER_MAX-8, "T": "whole-input length sum",
                             "p": "mathematical prefix sum", "l": "current row length or zero",
                             "n,k": "outer array length and loop index", "nonnegativeInBody": facts},
            "integerCertificates": numeric, "falseCertificates": {"wrongDestination": rejected},
            "trusted": ["JVM semantics of newarray, int arithmetic, arraylength and aaload",
                        "java.lang.reflect.Array.getLength returns the input array's length without writes",
                        "java.lang.Math.addExact returns the mathematical sum in range without writes",
                        "java.lang.System.arraycopy copies the source snapshot to exactly the destination interval",
                        "javap decoding of the exact class bytes and the reviewed two-pass induction rule"],
            "limits": "Native arraycopy and reflective length are imported contracts. SeedObservers arraycopy-bounded independently exercises the real JVM on its stated finite domain. No general native implementation proof or resource/overflow failure result is claimed."}


def seed_delta(c, seed):
    """Identify the registered code change before accepting a failed original certificate."""
    if seed == "p20-omit-last":
        c.matches(INTS, "indexOf", "([I[III)I", search_loop(True, omit_last=True), flags=PUBSTATIC)
        return "Exact two-loop body with strict i < end - target.length."
    if seed in {"p15-shift-second", "p15-empty-alias"}:
        c.matches(ARRAYS, "concat", "([[I)[I", concat_code(seed), flags=PUBSTATIC)
        return ("Copy destination is 0 for the first nonempty row and p-1 for subsequent nonempty rows."
                if seed == "p15-shift-second" else "For two non-null rows ending in [], return the first input.")
    if seed == "p14-early-modcount":
        mod = f"aload_0 | dup | getfield {TREE}.modCount:I | iconst_1 | iadd | putfield {TREE}.modCount:I"
        limits = f"aload_0 | iload_1 | iconst_0 | aload_0 | invokevirtual {TREE}.size:()I"
        guard = f"invokespecial {TREE}.checkInterval:(III)V"
        c.matches(TREE, "add", "(ILjava/lang/Object;)V", f"{mod} | {limits} | {guard}",
                  flags=("public",), prefix=True)
        c.matches(TREE, "remove", "(I)Ljava/lang/Object;", f"{limits} | iconst_1 | isub | {guard} | {mod}",
                  flags=("public",), prefix=True)
        return "Rejected add increments modCount before the guard. Remove still checks first."
    raise ValueError("Unrecognized seed " + seed)
