//! Bounded model checking of a harness in the tool itself, without JBMC: the harness bytecode is executed
//! symbolically over bit-vectors ([`bits`]), one path at a time, and a bundled SAT solver (CaDiCaL) decides at
//! every branch which sides are feasible and, when a path reaches the harness's `AssertionError`, what input takes
//! it there. Each path carries a model of its condition (the solver's answer when it was split off), so the side
//! of a branch that model takes is known feasible and the solver is asked once per branch, about the other side,
//! and not at all about a condition the path has taken before. That one question is given as much work as the
//! solver's calls so far did together, in conflicts and not seconds so that it is the same on every machine, and a
//! side undecided by then waits until the decided paths are done, so a violation is not held up by an infeasible side
//! that is hard to refute. A division or multiplication is left to the solver
//! under what holds of every one and built as a circuit only where a model got it wrong
//! ([`bits::Blaster::sdivrem_lazy`], [`bits::Blaster::mul_lazy`]); a quotient times its divisor is the dividend
//! less the remainder, with no product. Whether a product overflows is read from the leading bits of its factors and
//! the product itself (`bits::products`). Two words that are one sum of the same words are one word (`sums`), the
//! multiples of a constant in a sum are divided by it without a divider (`quotients`), and a word read back from the
//! cells of a constant table is the table's index where every cell says so (`lookups`). A loop of remainders ends at the
//! greatest common divisor, one of the divisors of the number that is known (`divisors`).
//! Where the harness's guard leaves few inputs, every one of them is tried, and the solver is not asked (`bits::trials`).
//! A day that a calendar takes apart is written as cycles and a position in one, which has few values again (`cycles`).
//! Loops are unwound up to a bound, as JBMC's are, and a path that needs more is no verdict. Once more paths have
//! been explored than a small search has ([`Options::merge_after`]), paths are merged where they meet: one that
//! reaches an instruction with more than one way in (after an `if`, a loop header, a handler) waits there, and the
//! paths waiting at the earliest such point are made one path when nothing else can run, every value they differ
//! in a choice by the condition of each and its models all of theirs ([`Engine::merge`]), so that independent
//! branches add paths rather than multiply them and a branch each of whose sides some model takes costs no solver
//! call. A reference they differ in becomes a symbolic one, one of their objects or null under the condition of
//! each ([`Choice`]); a reference every path agrees on stays a known object, the fast path. A small search stays unmerged, each solver call being about one concrete path, which is cheaper.
//! Two paths whose heaps are not of one shape (one made objects the other did not) stay two while the paths are few,
//! and once they are many ([`Options::merge_heaps_after`]) are merged into one heap of both's objects ([`align`]). A path waits where a loop is left as at any join, and the group resumed is the
//! earliest in the program, a path that has gone round a loop less before one that has gone round it more
//! ([`JoinKey`]).
//!
//! The fragment this engine handles is the one the proofs are mostly about: static methods over `int`, `long`,
//! `short`, `byte`, `char` and `boolean`, straight-line and branching arithmetic, calls into the application's own
//! static methods (inlined), the `Math`/`StrictMath` exact and floor operations with their overflow exceptions,
//! `Integer`/`Long` comparisons, exceptions thrown and caught by class, and bounded Strings: a String is an object
//! with its content, UTF-16 code units of a symbolic length (any units at all, a surrogate alone or a NUL), whose
//! `length`, `isEmpty`, `charAt`, `equals` and `startsWith` are modelled; a String parameter has every content up to
//! [`Parameters::max_string_length`], and its witness is its code units. A String whose content the engine doesn't
//! compute (a number's digits) is an opaque object, which a message built for an exception may still be. An array of those primitives is an object with a symbolic length and a cell
//! per index it may have ([`Array`]): an array parameter has every length up to [`Options::max_array_length`],
//! as JBMC's nondeterministic arrays do (and is never null nor another parameter's array, unless
//! [`Options::parameters`] lets it be, a symbolic reference then), a read is a choice among the cells by the index and a write a
//! conditional update of each, and an index out of bounds or a negative size is a branch to the exception, as a
//! division by zero is. An array of references holds an object or null per cell, and an index into one that is not
//! a constant splits the path per cell. A direct array of a flat final application class admits null
//! cells, every partition of the other cells into shared objects, and arbitrary writable int fields.
//! A direct int[][] or long[][] root admits independently sized nullable rows with the same alias choices
//! and unrestricted primitive cells (`reference_inputs`). An application class's static fields are path state, and its initializer
//! runs where the JVM runs it (JVMS §5.5); an enum's is one, its constants made through `java.lang.Enum`'s model
//! and its `$VALUES` an array of references. IEEE 754 comparisons and signed zero use raw bit-vectors.
//! Arithmetic over bounded floating-point operands uses their complete reachable tuples. Unmodeled static state and the rest of the
//! JDK are refused with a reason, so that a caller can fall back to JBMC. A verdict it gives is on the same statement JBMC would
//! check, the generated harness class, so a counterexample is replayed and shrunk like JBMC's.
//!
//! Every instruction, and every call it can make, is implemented as the JVM does it, modelled (by a model whose
//! contract is written down), a named gap ([`gaps`]), or refused:
//!
//! | Instructions | Treatment |
//! |---|---|
//! | `nop`, `aconst_null`, `iconst`, `lconst`, `bipush`/`sipush`, `ldc` of an int or a long, `iload`/`lload`/`aload`, `istore`/`lstore`/`astore`, `pop`, `pop2`, `dup`, `dup_x1`, `dup_x2`, `dup2`, `dup2_x1`, `dup2_x2`, `swap`, `iinc` | implemented |
//! | `iadd` … `lxor` (arithmetic, shifts, bitwise), `i2l`, `l2i`, `i2b`, `i2c`, `i2s`, `lcmp` | implemented bit for bit; `idiv`, `irem`, `ldiv`, `lrem` throw `ArithmeticException` on zero |
//! | `ifeq` …, `if_icmpeq` …, `if_acmpeq`/`if_acmpne`, `ifnull`, `ifnonnull`, `goto`, `tableswitch`, `lookupswitch`, `ireturn` … `return` | implemented; a loop's back edge counts against the unwinding bound, per entry of the loop (an outer loop's back edge or a new call starts an inner loop's count again), and a path that needs another iteration goes on from an invariant of the loop where the engine finds one ([`loops`], [`Options::invariants`]); `if_acmp`, `ifnull` and `ifnonnull` on a symbolic reference are formulas over its guards |
//! | `newarray`, `arraylength`, `iaload` … `saload`, `iastore` … `sastore` on arrays of primitives | implemented, up to [`Options::max_array_length`] cells, and past it as the length and what was done to the array ([`fills`]); `ArrayIndexOutOfBoundsException`, `NegativeArraySizeException`, and `NullPointerException` on null |
//! | `multianewarray` | implemented for bounded shapes with primitive or reference cells. Each allocated row has a fresh identity, trailing unspecified dimensions stay null, and any negative dimension throws before allocation. |
//! | `anewarray`, `aaload`/`aastore` on arrays of references, and an array's `clone()` | implemented as for primitives, a cell holding an object or null; an `aaload` at an index that is not a constant gives a symbolic reference, the reference of each cell under `index == i` ([`Choice`]), and splits no path; an `aastore` at such an index splits the path per cell ([`Engine::concrete_index`]); a cell may hold a symbolic reference, which an `aastore` stores as it is when every object it may be is of the element type (as `List.of`'s varargs array holds a harness's picks), and splits per object otherwise; `clone()` a new array of the same class and elements; a null array or invalid index throws before the component check, and an incompatible in-bounds store throws `ArrayStoreException` without changing a cell |
//! | `new`, `getfield`, `putfield`, `invokestatic`, `invokespecial`, `invokevirtual`, `invokeinterface` of the application's own methods | implemented: objects with fields, calls inlined, a virtual call dispatched on its receiver's class, `NullPointerException` on a null receiver; a field resolved as the JVM resolves it (JVMS §5.4.3.2), so a field a subclass declares again is a second one. Through a symbolic reference, `getfield` chooses among its objects' fields by the guards and `putfield` writes each under its guard, `NullPointerException` where it is null; a call on one, or any other instruction that needs its object (`checkcast`, `athrow`, a monitor, an array instruction, a JDK call's argument), splits the path per object first ([`Engine::concrete_ref`]) |
//! | `athrow`, exception handlers, `checkcast`, `instanceof` | implemented, a handler matched by subclass; `instanceof` on a symbolic reference a formula over its guards |
//! | `monitorenter`, `monitorexit` | implemented: `NullPointerException` on null, and otherwise nothing, which is all a monitor does in a run of one thread |
//! | `getstatic`, `putstatic` of an application class's field; `getstatic` of a JDK compile-time constant (`Integer`/`Long` `MAX_VALUE`/`MIN_VALUE`, or a field with a `ConstantValue`) | implemented: a field is resolved as the JVM resolves it, and holds what the path wrote, else its `ConstantValue`, else zero or null |
//! | class initialization (JVMS §5.5), at the first `new`, `getstatic`, `putstatic` or `invokestatic` of an application class | implemented ([`Engine::initialise`]): the class's superclass, then the superinterfaces that declare a default method ([`gaps::initialization_supers`]), then its `<clinit>`, run as bytecode; a use from inside its own initialization goes on; an exception that leaves a `<clinit>` is thrown as an `ExceptionInInitializerError` (an `Error` as it is), and a later use of the class, or of one that waited on it, throws `NoClassDefFoundError`. A JDK class is taken to be initialized already |
//! | a `<clinit>` outside the fragment ([`gaps::runs_initializer`]: one that reaches what the engine refuses, or reads or writes a static of a class whose `<clinit>` is outside; a gap inside one it runs is met there) | gap: `class-initializer`, met where the JVM would run it; under assume, or closed by a contract that it throws nothing, taken to have run, its static fields then known only as constants |
//! | the `<clinit>` of a class named by `--observed-initializer` ([`Options::observed`], [`crate::observed`]) | not run and no gap: the path takes the static state the initializer left on a JVM, as far as the observation holds it (a field it holds no value of is refused where it is read), and the run states what that rests on ([`Outcome::assumed`]) |
//! | `invokestatic` of `Math`/`StrictMath`/`Integer`/`Long`/`Boolean` operations ([`models_jdk_static`]) | modelled in [`Engine::call_jdk_static`] by the circuits of [`integers`], exceptions included |
//! | `invokestatic` of any other JDK method that takes numbers and gives one or a `String`, when nothing its bytecode reaches is a gap or refused, and with a floating-point one when HotSpot puts no instructions of its own in its place ([`gaps::runs_from_image`]) | runs the selected image's bytecode |
//! | `invokestatic` of `Objects.requireNonNull(Object)` and `(Object, String)`, and of `Pattern.compile(String)` ([`models_jdk_reference_static`]) | modelled in [`Engine::call_jdk_static`]: `requireNonNull` returns its argument or throws `NullPointerException`; `compile` throws it for null, returns a new `Pattern` with no content (its methods the JDK calls they name) for a constant regular expression of the plain form ([`crate::jdk_facts::plain_regex`]), which the JDK compiles whatever it is, and is the gap `jdk-static-method` for any other |
//! | `invokestatic` of `String.valueOf(Object)` | the argument itself for a String, the interned `"null"` for null; for any other object the gap `jdk-static-method` (the object's `toString()`), which the scan names wherever the call is |
//! | `invokestatic` of `String.format`, with or without a Locale | a new String whose text is a named limit, where the pattern is constant and each of its conversions is a plain one with an argument it takes ([`formats`]); the gap `jdk-static-method` otherwise |
//! | `Math.hypot(double, double)` and `StrictMath.hypot` on a JDK image | runs the selected image's bytecode, including the FdLibm scaling and high-word helpers. Its synthetic assertion flags cover both settings. Floor and ceiling use bounded operand coverage. `atan2` is exact on nonzero axes, preserving signed zero and quadrant. |
//! | `Math.sin/cos` and `StrictMath.sin/cos` on finite operand sets | Signed zero follows the specified special cases. For nonzero angles up to eight radians in magnitude, exact rational Taylor bounds certify adjacent binary64 endpoints. Every call covers both permitted roundings independently; the counterexample qualifier requires failure for every choice. A missing bracket leaves the claim open. |
//! | Calendar factories after an observed UTC Gregorian startup | The JVM qualifies its default and explicit UTC calendars, cutover, era, leniency and zone rules. The checker converts complete canonical civil fields to epoch milliseconds and returns a fresh Date on each getTime. A receipt states the startup assumption. |
//! | `java.time`'s dates, times, instants, periods, fields, units and fixed offsets | The selected image's bytecode, initializers included. `ZoneOffset.ofTotalSeconds` of seconds that are no constant is one object for equal multiples of a quarter hour, as the cache of Temurin 21.0.13 makes it, and its text is not computed ([`Engine::zone_offset`]). `now()` stays the gap `jdk-static-method`. |
//! | A heap `ByteBuffer` and its views as shorts, chars, ints, longs, floats and doubles | The selected image's bytecode down to `ScopedMemoryAccess`, whose word accesses run on the backing array, on the bound Temurin 21.0.13 and 25.0.5 images. A place not known to be in the array is refused, and so are bulk copies of a view. No claim depends on the size of an array's header or on the machine's byte order ([`byte_views`]). |
//! | `invokestatic` of `BigInteger.valueOf(long)` with a JDK image | runs the selected JDK's factory and allocation bytecode, including the constructors and the magnitude array. A path reading an initialized JDK cache field stops at that field. Without the image the factory is a `jdk-static-method` gap |
//! | Decimal text at `Float.valueOf`, `Double.valueOf` and `BigDecimal(String)` | Decimal floating-point literals round directly to the destination width. Formatting, including shortest digits and special-value string identity, runs the selected JDK formatters and their tables. BigDecimal runs the selected parser, magnitude construction and scale comparison. Five arithmetic tables in BigInteger and BigDecimal are read from their fingerprinted Temurin 21 initializers. A symbolic floating-point input string or an unsupported spelling stays open. |
//! | `invokestatic` of any other JDK method over integers, booleans, arrays and objects ([`gaps::jdk_static_call`]) | gap: `jdk-static-method`, with no assume form |
//! | `invokestatic` of a class the tool's models (`lib/models`) provide | modelled: the model's bytecode runs, as in the interpreter |
//! | `java.lang.Enum` construction, accessors and ordering ([`ClassPath::checker_method`]) | The Enum model sets and reads the name and ordinal. The native checker runs the selected JDK image's `compareTo` and `getDeclaringClass` bytecode, including type checks for constants with their own class bodies. For hashCode the JDK cache reads one universally quantified int per object. A counterexample that uses a JVM-chosen value needs a scalar input for which the failing paths cover every platform choice. |
//! | `invokestatic` of `List.of` (its fixed and caller-array forms) and `List.copyOf`, and `invokevirtual`/`invokeinterface` of the immutable lists' methods an evidence record of `values::OPERATIONS` samples (`size`, `isEmpty`, `get`, `iterator`, the iterator's `hasNext` and `next`, and the changes `add`, `set`, `remove(int)`, `clear` and the iterator's `remove`) ([`ClassPath::checker_runs`]); a call from outside the models of any other method they implement (`equals`, `hashCode`, `toArray`, `addAll` and `sort`, for example) is the JDK call it names, a gap or a refusal as any JDK call is ([`gaps::outside_the_list_records`]) | modelled: the models' bytecode (`lib/models/java/util/`, which JBMC runs too: `List12` for one or two elements, `ListN` over an array of its own otherwise, one empty list), `ImmutableCollections`' initializer run as an application class's ([`ClassPath::checker_class`]); order, duplicates and aliases between elements are the elements' references, null rejected, every change `UnsupportedOperationException`, `get` out of range an `IndexOutOfBoundsException` from a `List12` and an `ArrayIndexOutOfBoundsException` from a `ListN`. The interpreter's natives do the same. `copyOf` of another implementation meets its methods as JDK calls |
//! | Exact, freshly constructed `new HashMap()` and its key and entry views with a JDK image | Runs the runtime's table, collision chains, entry nodes, iterators and removal on one heap ([`map_views`]). Model-backed and observed maps keep the portable HashMap and its own fields. |
//! | `invokespecial` of `Object.<init>()`, `Record.<init>()`, and a JDK exception's `()`, `(String)` or `(String, Throwable)` constructor that only passes its arguments up to `Throwable`'s ([`gaps::exact_jdk_call`]) | modelled exactly: the first two change nothing a proof observes, and an exception's keeps its message and cause ([`throwables`]), refused on a class whose application override of `fillInStackTrace()` the constructor would run |
//! | `getMessage()`, `getCause()`, `getLocalizedMessage()` and `toString()` of `Throwable` on an exception whose message and cause the engine kept, `getClass()` of an exception of a JDK class no JDK call returned ([`throwables`]) | modelled as `Throwable`'s, where the method the JVM runs is `Throwable`'s own; `getLocalizedMessage()` calls an application's `getMessage()`; the JDK call (a gap) elsewhere |
//! | `invokespecial` of any other JDK constructor, `invokevirtual`/`invokeinterface` of a JDK method returning `void` or an object | gap: `jdk-constructor`, `jdk-void-method`, `jdk-reference-method` |
//! | `invokevirtual`/`invokeinterface` of `String.length()`, `isEmpty()`, `charAt(int)`, `equals(Object)`, `startsWith(String)` and `hashCode()` on a String whose content the engine holds, whatever class the call names (`Object.equals`, `CharSequence.length`: the receiver's class picks the method) ([`Engine::string_method`]) | modelled, as their Javadoc specifies: `StringIndexOutOfBoundsException` from `charAt` out of range, `NullPointerException` from `startsWith(null)`, `equals` true of the same object, false of null and of another class, else the lengths and every code unit compared, `hashCode` the sum `s[0]*31^(n-1) + … + s[n-1]` in `int` arithmetic; on an opaque String they are the JDK calls below; on one past the content cap, a named limit with no verdict |
//! | `invokevirtual`/`invokeinterface` of a JDK method returning an integer, a `char` or a `boolean` | gap: `jdk-primitive-method`, with no assume form |
//! | `invokedynamic` string concatenation | implemented over strings and primitives: Strings (`null` as "null"), `char`s, `int`s, `short`s and `byte`s (their decimal digits) and the recipe's constants give a String of their content in order, up to [`MAX_STRING_CONTENT`] code units, past which its content is a named limit; a `long`, a floating-point number or a boolean converted gives an opaque String (their formatting is outside the model); an object argument it would convert is a gap, `string-conversion` |
//! | `invokevirtual` of the String methods of [`strings`], of `split(String, int)` and `matches(String)` ([`regex`]) and of `getBytes(Charset)` ([`bytes`]) on a String whose content the engine holds, and a `StringBuilder`'s constructors and methods of [`strings`] | modelled as formulas over the content, each exception thrown where the JDK throws it; `toLowerCase()` and `toLowerCase(Locale)` lower an ASCII String under the default locale the path set or the Locale given, Turkish and Azeri among them ([`locale`]); either of a String with a unit outside ASCII or under a Locale the engine knows nothing of, and splits outside the symbolic single-character negative-limit or concrete zero-limit forms stay the JDK call (a gap, or refused) |
//! | `invokedynamic` of `LambdaMetafactory.metafactory` | an object of the interface that holds what the site captured ([`Lambda`]); a call of the interface's method on it runs the lambda's method or the method a method reference names, with casts, unboxing and primitive invocation conversions ([`Engine::lambda_call`]) |
//! | `invokespecial`, `invokevirtual` and `invokeinterface` of the constructors and methods of `java.util.ArrayList`, `java.util.ArrayDeque`, `java.util.HashSet`, `java.util.LinkedHashSet` (with the `HashSet` model), `java.util.StringJoiner` or `java.beans.PropertyChangeEvent` (with `java.util.EventObject`), in a check that asks for the class's model (`--model java.util.ArrayList`, [`crate::models::ON_REQUEST`]) | enter the model ([`ClassPath::runs_model`]) for what it keeps, and the run states it ([`Outcome::assumed`]); a method it does not keep, and every call in a check that did not ask, is the JDK call it was |
//! | `invokestatic` of `Arrays.stream(Object[])`, `Arrays.stream(int[])` and `IntStream.range(int, int)`, and `invokevirtual` of `String.chars()` | enter the stream models only the checker runs ([`crate::models::entry`]) |
//! | `Arrays.asList(T...)` and its fixed-size view | Strict checking on an image executes the JDK's array-backed list and iterator. The portable model supplies size, get and toArray when the image is unavailable. |
//! | Integer lookup tables initialized by application bytecode | Strict checking can enter a looping initializer whose static fields are final primitive arrays. Whole-array integer fill and the Latin-1 path of `Character.isJavaIdentifierPart` execute the selected JDK's bytecode. The enclosing claim retains its loop bound. |
//! | `new HashSet(Collection)` on an exact receiver | Strict checking executes the selected JDK constructor and its backing map, including the source iterator, key callbacks and their exceptions. The image must initialize its shared membership sentinel with a single fresh object. An explicitly requested HashSet model keeps its own layout. |
//! | `new LinkedHashMap()`, and `values()` on the map with the collection's `size()` and `iterator()` and the iterator's `hasNext()` and `next()` | modelled, for the checker alone: the model's bytecode (`lib/models/java/util/LinkedHashMap.java`) over the `HashMap` model's chain of entries, which is in insertion order; the iterator fails fast as the JDK's. Any other method is the JDK call it names |
//! | `Pattern.quote`, `String.join`, `Pattern.compile(String, int)`, `Pattern.matcher`, `Matcher.matches()` as far as [`regex`] says; `Character.isLetter(char)` and `Character.isLetterOrDigit(char)` and `Character.isWhitespace(char)` of ASCII units ([`strings`]); `Integer.parseInt(String)`, `MessageDigest.isEqual`, `Arrays.equals` and `Arrays.hashCode` of arrays of a primitive type, `Arrays.copyOf` of an array of numbers or of references and `getstatic` of `StandardCharsets.UTF_8` as far as [`bytes`] says; `getstatic` of `Locale`'s constants, `Locale.forLanguageTag(String)` and `Locale.setDefault(Locale)` as far as [`locale`] says; `Class.getName()`, `Class.getTypeName()`, `Class.getCanonicalName()`, `Class.getClassLoader()`, `Object.getClass()` of a String, `Proxy.isProxyClass(Class)`, `Class.forName(String, boolean, ClassLoader)`, `Class.forName(String)` with its initialization, `Class.isAssignableFrom(Class)`, `Thread.currentThread()` and its `getContextClassLoader()`, `Collections.emptyMap()`, `Logger.getLogger(String)`, `getstatic` of a `java.util.logging.Level` other than `OFF`, `getstatic` of `Boolean.TRUE` and `Boolean.FALSE`, `Logger.isLoggable(Level)`, `Logger.log(LogRecord)` and what a library calls to make the record, `new ArrayList()`, `new ConcurrentHashMap()` and `new ConcurrentHashMap(int)` as far as [`runtime`] says | modelled where their arguments let them be, under the assumptions the run states ([`Outcome::assumed`]); the JDK call (a gap) elsewhere |
//! | `ldc` of a string or a class | implemented: one object per distinct literal on a path, as the JVM interns strings and has one `Class` object per class, a String with its content, its code units as the class file holds them, an isolated surrogate included (`BootstrapArg::Units`) |
//! | `fconst`, `dconst`, floating-point loads, stores, returns, array cells and `ldc` constants, `fcmpl` / `fcmpg` and their double variants | exact IEEE 754 words and JVM comparison bias. Float and Double bit conversions and NaN tests, plus Math/StrictMath extrema, `abs`, `signum` and `copySign`, are circuits as described in [`floating`] |
//! | floating point arithmetic (`fadd` …) and numeric conversions (`f2i` …) | exact `i2d` for every int and sign-bit negation. Other operations evaluate up to 64 reachable operand tuples and check that their complement is unsatisfiable. A wider domain has a named refusal. A NaN result has any encoding the platform may choose, so a claim that one encoding decides stays open |
//! | `jsr`/`ret`, `putstatic` of a JDK field, any other `getstatic` of one, a static field of a class taken to be initialized other than a constant, any other `invokedynamic`, a JDK method with an array result, or with a floating-point parameter or result that neither a model nor the image's bytecode stands for, a native method | refused: no verdict, so that `--engine auto` can ask JBMC |
//! | under JBMC, not this engine ([`crate::jbmc_gaps`]): a method with no bytecode on JBMC's class path, or an `invokedynamic` JBMC does not link, or a monitor instruction, which JBMC drops | JBMC's gaps: its stub of a JDK method is one of the JDK kinds above, any other is `missing-body`, an unlinked call site is `invokedynamic`, and a method that synchronizes is `monitor`; this engine refuses the first two and implements monitors |
//!
//! A gap is refused by name under [`gaps::GapMode::Strict`], the default: the path ends there, and a run that met
//! one has no verdict unless another path is a violation, which stands. Under [`gaps::GapMode::Assume`] the engine
//! goes on with the approximation [`gaps::GapKind::approximation`] states, and the outcome names every gap it
//! assumed ([`Outcome::gaps`]); a gap with no assume form ([`gaps::GapKind::assumable`]) is refused there too, and so
//! is one whose object (the one a constructor constructs, or the new one a method is taken to return) is of a class
//! whose model the check runs ([`ClassPath::checker_runs`]), whose methods would read fields no constructor of it
//! wrote (`tests/model_countermodels.rs`). The new object a method is taken to return is of the class its descriptor
//! declares only where that class is final; otherwise its class is one at or below it that the engine does not know
//! (`HashSet.clone()`, declared `Object`, returns a `HashSet`), and a virtual call on it, a throw of it, and a cast or
//! `instanceof` the declared class does not settle are refused by name ([`Obj::assumed`];
//! `tests/rule_countermodels.rs`). Under [`gaps::GapMode::Advised`] it refuses a gap as under strict: the proof
//! drivers stop before the engine runs when the gap scan finds one with no contract ([`crate::advice`]), so the
//! engine meets one only where the scan did not see it. A gap a contract closes (`--contracts`,
//! [`crate::gap_contracts`], [`Options::contracts`]) is no gap: at a JDK call the engine runs the contract's method
//! of the generated class [`crate::gap_contracts::CLASS`] in place of the call, whose intrinsics open the gap again
//! on an input outside the contract's `assume:` (met at the call), give an array it modifies fresh elements, give
//! a primitive result a fresh value, and end a path the contract's assertion excludes; an initializer whose contract throws nothing is taken to have run.
//! The outcome names every gap a contract closed, with the contract (treatment `contract`).

pub mod bitwuzla;
mod arraycopy;
mod bulk;
pub mod boundary;
mod decode;
mod fills;
mod array_list;
mod calendar;
mod class_tables;
mod default_charset;
mod jar_resources;
mod reference_queues;
pub(crate) mod reference_inputs;
pub(crate) mod row_jbmc;
mod generic_interfaces;
mod integers;
mod map_views;
mod enum_universe;
pub mod bits;
mod finite_words;
mod floating;
pub mod formats;
mod trig;
pub mod gaps;
mod byte_views;
mod reference_handles;
mod field_handles;
pub mod bytes;
pub mod linear;
pub mod locale;
mod cycles;
mod lookups;
mod loops;
mod divisors;
mod one_by_one;
pub use loops::{covering_unwind, exhausted_text, Exhausted};
mod observed;
pub(crate) mod regex;
pub(crate) use regex::compiles_constant;
mod quotients;
mod rounds;
mod reciprocal;
mod reflection;
mod thread_locals;
pub mod runtime;
mod ties;
pub mod sat;
mod string_buffer;
pub mod strings;
mod sums;
pub(crate) mod throwables;
pub mod transcript;
pub mod lrat;

use std::collections::{BTreeMap, HashMap};
use std::rc::Rc;
use std::time::{Duration, Instant};

use crate::classfile::{ArithOp, ArrayKind, BootstrapArg, ClassFile, Cond, ExceptionHandler, Insn, Kind, MethodDescriptor, Narrow, Type};
use crate::classpath::ClassPath;
use crate::{Error, Verdict};
use bits::{Bits, Blaster, Lit, Model, FALSE, TRUE};
use gaps::{Closing, Closure, Gap, GapKind, GapMode, GapRecord, GapSetting, GapTreatment, JdkCall, Site};

/// What the engine is allowed.
#[derive(Debug, Clone)]
pub struct Options {
    pub scope: boundary::Scope,
    /// How many times a loop's back edge may be taken on one path.
    pub unwind: u32,
    pub timeout: Duration,
    /// How many paths may be explored before the engine gives up.
    pub max_paths: u64,
    /// The longest an array parameter may be, as JBMC's `--max-nondet-array-length`. Above [`MOST_CELLS`] a parameter has no
    /// cells, and what is read of it is ([`fills`]): the bound a JVM has then costs no more than any other.
    pub max_array_length: u32,
    /// How many paths are explored each on its own before the paths that meet are merged ([`Engine::merge`]): a
    /// small search is cheaper unmerged, every solver call being about one concrete path, and merging pays once
    /// the paths multiply. 0 merges from the start.
    pub merge_after: u64,
    /// How many paths are explored before they are merged eagerly ([`Engine::eager`]): paths whose heaps are not of
    /// one shape made one ([`align`]), each first rid of the locals nothing reads again and of the objects it no
    /// longer reaches, and a loop's exit a join. While the paths are few, two that made different objects stay two:
    /// a reference is then a known object on each, and what both compute of it is one formula by the gate hashing,
    /// which a merged heap's choices among objects would hide from it. Where a method makes objects in a loop (the
    /// parts of a String, a builder per element) such paths multiply without end, and past this count they are
    /// made one. The count is a measured compromise, twice [`Options::merge_after`]'s. The values sweep's totals
    /// over lists of up to 10 lines (908 paths merged from the start, `lib/tests/values.rs`) stay under it, and
    /// take what they took before: with heaps merged from the first path their two sums are no longer one formula
    /// and 6 lines take over a minute, and with 512 here 10 lines do. Example 286's decision, whose paths multiply
    /// by the Strings it makes, takes 1.7 times as long at 5 code units as with 512 (51 s for 30 s, unoptimized).
    pub merge_heaps_after: u64,
    /// Whether a loop that goes round more often than `unwind` is covered by an invariant the engine looks for
    /// ([`loops`]). Off, a path that needs another iteration ends the run with no verdict, whatever the loop.
    pub invariants: bool,
    /// What becomes of a path that needs another iteration, where one is looked for.
    pub past: Past,
    /// What a gap does to the path that reaches it ([`gaps::GapMode`]): ends it (strict) or is assumed.
    pub gaps: GapMode,
    /// Under advised, the contracts that close gaps (`--contracts`, [`crate::gap_contracts`]): the engine applies
    /// each at its gap in place of refusing it.
    pub contracts: std::sync::Arc<BTreeMap<Gap, Closure>>,
    /// The file to write the run's solver calls to ([`transcript`]); when `None`, the directory the environment
    /// variable [`transcript::ENV`] names, if it is set.
    pub transcript: Option<std::path::PathBuf>,
    /// Makes the SAT solver the check is run on, empty ([`sat`]): by default the one the environment variable
    /// [`sat::ENV`] chooses, CaDiCaL unless it names another, and otherwise what a test puts behind the same
    /// interface. Results name the solver by [`solver_signature`], the default's.
    pub solver: fn() -> Box<dyn sat::Sat>,
    /// Which array parameters may be null and which may be one array ([`Parameters`]); by default each is an
    /// array of its own, never null.
    pub parameters: Parameters,
    /// The calls a checked summary stands in for ([`Summary`]).
    pub summaries: std::sync::Arc<Vec<Summary>>,
    /// The method the check proves a summary of (its class, name and descriptor): the run then also shows that it
    /// leaves the state as it was, and refuses one it can't show it of ([`Engine::in_summary`]).
    pub pure: Option<(String, String, String)>,
    /// Whether the method of [`Options::pure`] is proved by induction alone (`prove --decreases`), with no summary
    /// made of it: its calls of itself are then the only calls a statement of its result stands in for, and they
    /// are made in the state of the call under proof, which nothing it runs may write. So what it reads is not
    /// refused, where a summary's method may read nothing a caller can change ([`Engine::reads`]).
    pub own_induction: bool,
    /// The method whose call by the harness a stated write set frames (its class, name and descriptor;
    /// `prove --writes`, [`crate::property`]): the harness checks after the call that each field of its receiver
    /// and object parameters outside the write set is what it was, and inside the call the engine refuses a write
    /// to anything else that was there before it, a static field or another object, which the harness does not
    /// read ([`Engine::in_frame`]).
    pub frame: Option<(String, String, String)>,
    /// Whether the framed method is proved as an effect contract, which stands in for its calls ([`Effect`]): its
    /// writes must then be a function of its arguments alone, so it reads nothing that was there before the call (a
    /// field or a cell of such an object, its receiver's included, a final field too, which its constructor made of
    /// the state a caller made the object in, or a static field that is not a constant), and
    /// compares no such object by identity ([`Engine::in_closed_frame`]).
    pub closed_frame: bool,
    /// The calls a checked effect contract stands in for ([`Effect`]).
    pub effects: std::sync::Arc<Vec<Effect>>,
    /// The library methods a stand-in sampled on a JVM replaces ([`StandIn`], `--stand-in`).
    pub stand_ins: std::sync::Arc<Vec<StandIn>>,
    /// The classes whose initializer the engine does not run, by internal name, each with the static state the
    /// initializer left on a JVM ([`crate::observed`], `--observed-initializer`): a use that initializes one gives
    /// the path that state, and the run states what that rests on ([`Outcome::assumed`]).
    pub observed: std::sync::Arc<crate::observed::Observations>,
    /// The models on request the engine runs for their classes ([`crate::models::ON_REQUEST`], `--model`), by
    /// internal name; the run states each as what it rests on ([`Outcome::assumed`]).
    pub models: std::sync::Arc<std::collections::BTreeSet<String>>,
    /// The previous version of a pair of versions the check holds in one program ([`crate::pairing`]): what its
    /// code asks by a name it computes is answered as on its own class path ([`runtime`]).
    pub previous: Option<std::sync::Arc<crate::relocate::Previous>>,
    /// In a pair of versions, whether a call of a static method both versions share may be taken as one function
    /// of both ([`ties`]). A check it leaves undecided runs again without ([`check`]).
    pub calls_as_one_function: bool,
    /// The ints and longs among the parameters that are written as cycles and a position in one ([`cycles`]). [`check`] adds
    /// them as it finds that a check needs them.
    pub cycles: Vec<cycles::Input>,
    /// Whether a parameter may be written so where the solver has no answer soon.
    pub repeats: cycles::Repeats,
    /// The inputs that the check is about, by the values of a few parameters, or all of them ([`one_by_one`]). [`check`] takes
    /// one part after the other where all of them together have no answer soon.
    pub part: one_by_one::Part,
}

/// What becomes of a path that goes round a loop more often than the bound.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub enum Past {
    /// The loop is given an invariant of its further iterations, from the state the path is in there ([`loops`]).
    #[default]
    Covered,
    /// The same, but each of these loops, by class, method and head, is given one of all its iterations where it is
    /// entered, and is not unwound at all.
    FromEntry(std::sync::Arc<std::collections::BTreeSet<LoopAt>>),
    /// The path is given up and the others go on: what is found is found within the bound, and finding nothing is no answer. Once
    /// one was given up the run has no longer than this, from its start.
    GivenUp(Duration),
}

/// A loop: its class by internal name, its method and the pc of its head.
pub type LoopAt = (String, String, u32);

/// A static method whose calls run a method of the claim's class ([`crate::harness::expr::CLAIM_CLASS`]) of the same
/// descriptor instead: a checked summary of it, or the induction hypothesis of the proof of one ([`crate::summary`]).
/// The calls the harness and the claim's class make themselves run the method as it is.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Summary {
    pub owner: String,
    pub name: String,
    pub descriptor: String,
    pub stub: String,
}

/// An instance method whose calls, made by anything but the harness and the claim's class on a receiver of exactly
/// its class, run a method of the claim's class instead: a checked effect contract of it ([`crate::summary`]). The
/// stub (`stub`, of descriptor `stub_descriptor`: the receiver first, then the method's parameters) calls the method
/// as written where the arguments are outside the bounds the contract was proved at, and elsewhere the intrinsic
/// `effect`, which makes the writes the contract states ([`EffectWrite`]) and nothing else.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Effect {
    pub owner: String,
    pub name: String,
    pub descriptor: String,
    pub stub: String,
    pub stub_descriptor: String,
    pub writes: Vec<EffectWrite>,
}

/// A library method whose calls on a receiver of exactly the class `receiver` run a static method of a stand-in class
/// instead (`prove --stand-in CLASS`, [`crate::stand_in`]): `method` of `class`, of descriptor `method_descriptor`
/// (the receiver first, then the method's parameters). The stand-in's own calls run the method as written, so a
/// stand-in hands a case it does not cover back to it. A stand-in is no proof: it was sampled against the method on
/// a JVM on the check's class path before the run, and a run that makes such a call states that it rests on that
/// (`assumption`).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StandIn {
    /// The class that declares the method the call resolves to, its name and descriptor.
    pub owner: String,
    pub name: String,
    pub descriptor: String,
    /// The exact class of the receivers it stands in for.
    pub receiver: String,
    pub class: String,
    pub method: String,
    pub method_descriptor: String,
    /// What a run that uses it states it rests on.
    pub assumption: String,
}

/// A field an effect contract writes: of the object in the stub's local `object` (the receiver at 0, or an object
/// parameter), the field `field` of type `descriptor`, which the call leaves holding the stub's local `value` (a
/// parameter the contract's assertion says it equals) or, with none, any value of its primitive type.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct EffectWrite {
    pub object: usize,
    pub owner: String,
    pub field: String,
    pub descriptor: String,
    pub value: Option<usize>,
}

impl Default for Options {
    fn default() -> Self {
        Options { scope: Default::default(), unwind: 16, timeout: Duration::from_secs(600), max_paths: 200_000, max_array_length: 8, merge_after: 512, merge_heaps_after: 1024, invariants: true, gaps: GapMode::Strict, contracts: Default::default(), transcript: None, solver: sat::configured, parameters: Parameters::default(), summaries: Default::default(), pure: None, own_induction: false, frame: None, closed_frame: false, effects: Default::default(), stand_ins: Default::default(), observed: Default::default(), models: Default::default(), previous: None, calls_as_one_function: true, cycles: Vec::new(), repeats: Default::default(), part: Default::default(), past: Past::Covered }
    }
}

/// The harness's array parameters beyond the default domain, by local-variable slot. Each array parameter has an
/// array of its own, of a fresh length up to the bound with fresh cells; a parameter that may be null, or may be
/// one array with another, is a symbolic reference ([`Choice`]) among null and the arrays it may be: its own, and
/// the own array of each parameter before it in its group. Any partition of a group into arrays is so reachable,
/// each array named by the first parameter holding it, and a witness says which parameters hold one array
/// ([`Outcome::raw_same`]).
///
/// A `String` parameter is taken only under an explicit bound, [`Parameters::max_string_length`]: it is then a
/// String of its own of every content up to the bound, any code units at all ([`Obj::content`]), and is nullable or
/// one String with another as an array parameter is (`==` then tells them apart, `equals` doesn't).
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Parameters {
    pub nullable: Vec<u32>,
    /// Necessary signed-int intervals from the harness's own precondition, indexed by local slot.
    /// Word solvers can omit high bits shared by both endpoints. The full guard still runs.
    pub int_intervals: BTreeMap<u32, (i32, i32)>,
    /// Groups of parameters any two of which may be one array, each group in slot order.
    pub may_alias: Vec<Vec<u32>>,
    /// The most code units a `String` parameter has: an input-domain bound, part of the claim. `None` refuses a
    /// `String` parameter, so that no check takes one under a bound it didn't state.
    pub max_string_length: Option<u32>,
}

impl Parameters {
    pub fn is_default(&self) -> bool {
        self.nullable.is_empty() && self.may_alias.is_empty() && self.max_string_length.is_none() && self.int_intervals.is_empty()
    }
}

/// The ranges a violating input is looked for in, smallest first, so that a counterexample is small enough to
/// read: the same stages as JBMC is run through (`[0:20]`, then `[-100000:100000]`, then everything). The engine
/// explores every path once; on a path that violates the property it asks the solver for an input in the first
/// stage that has one, and goes on to the next path only while no path has given one in the first stage.
pub const STAGES: &[(i64, i64)] = &[(0, 20), (-100_000, 100_000)];

/// The most cells that the engine holds of one array, each on its own. A caller's array that may be longer is held as what
/// is read of it ([`fills`]).
const MOST_CELLS: u32 = 1 << 16;

/// Beside such an array, the most elements for which an array of a computed length gets cells.
const FEW_CELLS: u32 = 8;

/// The most elements of such an array that a counterexample is written down with.
const MOST_SHOWN: usize = 1 << 16;

/// What the reason for no verdict begins with where a violation was found and every input of it is too long to be written down
/// ([`crate::attempts`]).
pub const TOO_LONG: &str = "a counterexample was found, and none whose arrays have";

/// How much of the solver's work it is worth, in conflicts, to see whether an array too long to be written down could be shorter by
/// one bit of its length ([`Engine::too_long`]).
const SHORTER: u64 = 500;

/// The most questions to the solver in making a witness the least input ([`Engine::least`]).
const LEAST_QUESTIONS: usize = 2048;

/// The engine's answer about one harness.
#[derive(Debug, Clone)]
pub struct Outcome {
    pub verdict: Verdict,
    /// Whether the input is a candidate that a JVM has to decide about ([`Engine::await_jvm`]). There is no verdict then: a
    /// run without one has no input otherwise.
    pub needs_jvm: bool,
    /// The violating input by parameter slot, as decimal numbers (a boolean as 0 or 1, a char by its code).
    pub raw_inputs: BTreeMap<u32, String>,
    /// The violating input's array parameters by slot, their elements as `raw_inputs` spells values, or `None`
    /// for a null one ([`Parameters::nullable`]).
    pub raw_arrays: BTreeMap<u32, Option<Vec<String>>>,
    /// The violating input's array parameters that are the same array as an earlier one, by slot: the slot of the
    /// first parameter holding it ([`Parameters::may_alias`]).
    pub raw_same: BTreeMap<u32, u32>,
    /// The stage the violating input was found in, as JBMC's `--java-assume-inputs-interval` would spell it;
    /// `None` when only the whole range has one.
    pub stage: Option<String>,
    /// Why there is no verdict: something outside the fragment, a loop beyond the bound, or the budget.
    pub problem: Option<String>,
    pub paths: u64,
    /// How many paths were absorbed into another at a join point ([`Engine::merge`]).
    pub merges: u64,
    pub solves: u64,
    /// See [`Stats::conflicts`].
    pub conflicts: u64,
    /// See [`Stats::inputs_tried`].
    pub inputs_tried: u64,
    pub calls_tried: u64,
    /// See [`Stats::calls_drawn`].
    pub calls_drawn: u64,
    /// See [`Stats::calls_mended`].
    pub calls_mended: u64,
    /// See [`Stats::cycles`].
    pub cycles: Vec<i64>,
    /// See [`Stats::parts`].
    pub parts: u64,
    /// See [`Stats::step_checks`].
    pub step_checks: u64,
    /// Answers from linear arithmetic during search, including implications between loop candidates.
    pub arithmetic_answers: u64,
    pub solving: f64,
    pub evaluated: u64,
    pub evaluating: f64,
    pub clauses: u64,
    pub variables: i32,
    /// How many divisions and multiplications were left to the solver under the cheap facts, and how many of each
    /// had their circuit built because the solver got one wrong ([`bits::Blaster::sdivrem_lazy`],
    /// [`bits::Blaster::mul_lazy`]).
    pub divisions: u64,
    pub refined: u64,
    pub multiplications: u64,
    pub refined_multiplications: u64,
    /// How many right shifts were of a product by a reciprocal, and how many of those the path proved within its
    /// limit, so that they were taken for the division ([`reciprocal`]).
    pub reciprocals: u64,
    pub reciprocals_proved: u64,
    /// How many divisions by a constant were of a sum with a multiple of it, so that part of the quotient was known
    /// ([`quotients`]).
    pub quotients: u64,
    /// How many loops that find a common divisor were done at once ([`divisors`], [`rounds`]), and how many that take the twos out
    /// of a number.
    pub common_divisors: u64,
    pub odd_parts: u64,
    /// How many words computed from what a constant table holds were the table's index at the index's value in the
    /// path's model, and how many of those the path proved to be it ([`lookups`]).
    pub read_backs: u64,
    pub read_backs_proved: u64,
    /// How many word-level operations the solver was given as terms, when it takes terms ([`sat::Terms`]); zero
    /// when it is given clauses.
    pub word_operations: u64,
    pub finite_queries: Option<sat::FiniteQueries>,
    pub seconds: f64,
    /// The phases the solving and evaluating above are not: reading and parsing class files, decoding methods,
    /// building circuits (the encoding, as the paths are explored), and reading a witness out of a model; the
    /// rest of `seconds` is the symbolic execution ([`Outcome::profile`]).
    pub loading: f64,
    pub decoding: f64,
    pub encoding: f64,
    pub witness: f64,
    /// The solver, for the report.
    pub solver: String,
    /// The gaps the run met, each refused (strict: a path ended there) or assumed, with where.
    pub gaps: Vec<GapRecord>,
    pub gap_mode: GapMode,
    /// What the models the run used take for granted about the JVM it stands for ([`strings::LOCALE_ASSUMPTION`],
    /// [`runtime::CLASS_PATH_ASSUMPTION`]): a verdict holds under them, and a statement lists them.
    pub assumed: Vec<String>,
    /// Stable identities for the runtime assumptions that came from selected model or initializer bytes.
    pub assumption_ids: BTreeMap<String, String>,
    /// The loops that go round more often than the bound and that an invariant covers ([`loops`]), each as
    /// `p.C.m at pc N`: a proof holds of all their iterations, and a witness past one is run before it is believed.
    pub loops: Vec<String>,
    /// What those invariants say of two numbers together, each as `p.C.m at pc N: Bounded.count = Source.at`: two
    /// cursors that every further iteration moves alike, or a counter and what it runs up to.
    pub relations: Vec<String>,
    /// Methods that allocated an array without individual cells ([`Engine::new_large_array`]).
    /// The length and any recorded writes remain available. A witness still needs replay.
    pub large_arrays: Vec<String>,
    /// The loops whose unwinding ran out at the bound, covered by an invariant or not ([`loops::Exhausted`]): each
    /// with how often it goes round and the bound that covers it, where its code says so.
    pub exhausted: Vec<Exhausted>,
    /// In a pair of versions, how many places and reads past a summarized loop took the bits the other side's
    /// were given, and how many summaries were one made before from a state of the same key ([`ties`]).
    pub tied: u64,
    pub summaries_reused: u64,
    /// In a pair of versions, the calls taken as one function of both, and how many of them were related to an
    /// earlier call by their inputs ([`ties`]).
    pub calls_as_one_function: u64,
    pub calls_related: u64,
    /// Whether the check ran again with every call as written, after one with calls taken as one function was
    /// undecided ([`check`]).
    pub calls_as_written: bool,
    /// Where the run's solver calls were written, when they were ([`Options::transcript`]).
    pub transcript: Option<std::path::PathBuf>,
    /// The decisions at the call boundary for this particular run. S/U/? are solver answers;
    /// F is a false assumption folded before the call. The empty string records zero attempts.
    pub call_boundary: Option<String>,
    /// How the check has to start again to go on ([`cycles`]).
    pub(crate) wanted: Option<cycles::Again>,
    /// The parameters that have a few values, where this was a part of the time for all of them together ([`one_by_one`]).
    pub(crate) small: Vec<one_by_one::Small>,
}

impl Outcome {
    /// The outcome in the shape of a JBMC result, so that the proof drivers treat it as one.
    pub fn into_jbmc_result(self, log: std::path::PathBuf) -> crate::jbmc::JbmcResult {
        let stats = self.stats();
        let profile = self.profile();
        let ending = crate::jbmc::Ending::of_native(self.verdict, self.problem.as_deref());
        crate::jbmc::JbmcResult {
            verdict: self.verdict,
            version: format!("jvmcontract's own checker ({})", self.solver),
            properties: 1,
            raw_inputs: self.raw_inputs,
            raw_arrays: self.raw_arrays,
            raw_same: self.raw_same,
            stage: self.stage,
            problem: self.problem,
            log,
            seconds: self.seconds,
            native: Some(stats),
            gaps: self.gaps,
            gap_mode: Some(self.gap_mode),
            ending,
            profile,
            congruence: None,
        }
    }

    /// The run's phases as [`crate::phases`] names them for both checkers: the symbolic execution is what the
    /// other phases leave of the run, gates evaluated in path models included, and nothing is `other`.
    pub fn profile(&self) -> crate::phases::Profile {
        let symbolic = (self.seconds - self.loading - self.decoding - self.encoding - self.solving - self.witness).max(0.0);
        let phases = crate::phases::Phases { loading: self.loading, lowering: self.decoding, symbolic, encoding: self.encoding, solving: self.solving, trace: self.witness, other: 0.0 }.completed(self.seconds);
        crate::phases::Profile { phases: Some(phases), formula: crate::phases::Formula { steps: None, conditions: None, variables: Some(self.variables.max(0) as u64), clauses: Some(self.clauses) } }
    }

    /// The numbers of [`Outcome::summary`], for a structured report.
    pub fn stats(&self) -> Stats {
        Stats {
            pass: None,
            paths: self.paths,
            merges: self.merges,
            solver_calls: self.solves,
            conflicts: self.conflicts,
            inputs_tried: self.inputs_tried,
            calls_tried: self.calls_tried,
            calls_drawn: self.calls_drawn,
            calls_mended: self.calls_mended,
            cycles: self.cycles.clone(),
            parts: self.parts,
            step_checks: self.step_checks,
            arithmetic_answers: self.arithmetic_answers,
            solving_seconds: self.solving,
            gates_evaluated: self.evaluated,
            evaluating_seconds: self.evaluating,
            divisions: self.divisions,
            divisions_built: self.refined,
            multiplications: self.multiplications,
            multiplications_built: self.refined_multiplications,
            reciprocals: self.reciprocals,
            reciprocals_proved: self.reciprocals_proved,
            quotients: self.quotients,
            common_divisors: self.common_divisors,
            odd_parts: self.odd_parts,
            read_backs: self.read_backs,
            read_backs_proved: self.read_backs_proved,
            word_operations: self.word_operations,
            finite_queries: self.finite_queries,
            variables: self.variables,
            clauses: self.clauses,
            seconds: self.seconds,
            loading_seconds: self.loading,
            decoding_seconds: self.decoding,
            encoding_seconds: self.encoding,
            witness_seconds: self.witness,
            assumed: self.assumed.clone(),
            assumption_ids: self.assumption_ids.clone(),
            loops: self.loops.clone(),
            relations: self.relations.clone(),
            large_arrays: self.large_arrays.clone(),
            exhausted_unwinding: self.exhausted.clone(),
            tied: self.tied,
            summaries_reused: self.summaries_reused,
            calls_as_one_function: self.calls_as_one_function,
            calls_related: self.calls_related,
            calls_as_written: self.calls_as_written,
            needs_jvm: self.needs_jvm,
        }
    }

    /// One line on what the run did, for the log.
    pub fn summary(&self) -> String {
        let gaps = match self.gaps.len() {
            0 => String::new(),
            n => {
                let refused = self.gaps.iter().filter(|g| g.treatment == Some(GapTreatment::Refused)).count();
                let what = match (refused, n - refused) {
                    (_, 0) => "refused".to_string(),
                    (0, _) => "assumed".to_string(),
                    (r, a) => format!("({r} refused, {a} assumed)"),
                };
                format!(", {n} gap{} {what} (--gaps {})", if n == 1 { "" } else { "s" }, self.gap_mode.name())
            }
        };
        format!("{:?}: {} paths, {} merged at joins, {} solver calls ({:.2} s), {} gates evaluated in path models ({:.2} s), {} of {} divisions and {} of {} multiplications built in full, {}{} variables, {} clauses, {:.2} s{gaps}{}", self.verdict, self.paths, self.merges, self.solves, self.solving, self.evaluated, self.evaluating, self.refined, self.divisions, self.refined_multiplications, self.multiplications, if self.word_operations > 0 { format!("{} word-level operations given as terms, ", self.word_operations) } else { String::new() }, self.variables, self.clauses, self.seconds, self.problem.as_deref().map(|p| format!("; {p}")).unwrap_or_default())
            + &arithmetic_summary(self.arithmetic_answers)
            + &self.call_boundary.as_ref().map(|calls| format!("; solver boundary [{calls}]")).unwrap_or_default()
            + &self.transcript.as_ref().map(|t| format!("; solver calls written to {}", t.display())).unwrap_or_default()
    }
}

/// What the engine's search took, as [`Outcome::summary`] prints it: the paths it explored and merged, the solver's
/// calls and time, the gates evaluated in path models instead, the divisions and multiplications left to the solver
/// and those whose circuit had to be built, and the size of the last formula.
fn is_zero(n: &u64) -> bool {
    *n == 0
}

#[derive(Debug, Clone, PartialEq, serde::Serialize)]
pub struct Stats {
    /// Bound to the bytes completed by this pass, only when recording a transcript.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pass: Option<lrat::Pass>,
    pub paths: u64,
    pub merges: u64,
    pub solver_calls: u64,
    /// The solver's conflicts in all its calls, which unlike the seconds are the same on every machine and under any
    /// load. Absent for a solver that does not count them.
    #[serde(skip_serializing_if = "is_zero")]
    pub conflicts: u64,
    /// How many inputs the guard leaves, where they were few enough to try them all, and how many questions that answered
    /// without a call of the solver. Absent where they were not.
    #[serde(skip_serializing_if = "is_zero")]
    pub inputs_tried: u64,
    #[serde(skip_serializing_if = "is_zero")]
    pub calls_tried: u64,
    /// How many questions one of some inputs drawn from the guard's ranges answered with yes, without a call of the solver.
    /// Absent where none did.
    #[serde(skip_serializing_if = "is_zero")]
    pub calls_drawn: u64,
    /// How often the solver's answer was yes with remainders that do not go with the number it chose, and another number does
    /// for all that was asked. Absent where none did.
    #[serde(skip_serializing_if = "is_zero")]
    pub calls_mended: u64,
    /// How many values a cycle has, for each input written as cycles and a position in one. Absent where none is.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub cycles: Vec<i64>,
    /// In how many parts the inputs were taken one after the other, by the values of those that have a few, because all of them
    /// together had no answer in a third of the time. Absent where they were not.
    #[serde(skip_serializing_if = "is_zero")]
    pub parts: u64,
    /// How often a step of the run was compared with real arithmetic at an input, where steps are checked ([`STEPS_ENV`]). Absent
    /// where they are not, or where no input was tried.
    #[serde(skip_serializing_if = "is_zero")]
    pub step_checks: u64,
    /// Arithmetic answers during search, separate from SAT calls.
    #[serde(skip_serializing_if = "is_zero")]
    pub arithmetic_answers: u64,
    pub solving_seconds: f64,
    pub gates_evaluated: u64,
    pub evaluating_seconds: f64,
    pub divisions: u64,
    pub divisions_built: u64,
    pub multiplications: u64,
    pub multiplications_built: u64,
    /// Shifts of a product by a reciprocal, and those taken for a division. Absent where there is none.
    #[serde(skip_serializing_if = "is_zero")]
    pub reciprocals: u64,
    #[serde(skip_serializing_if = "is_zero")]
    pub reciprocals_proved: u64,
    /// Divisions by a constant of a sum with a multiple of it. Absent where there is none.
    #[serde(skip_serializing_if = "is_zero")]
    pub quotients: u64,
    /// Loops that find the common divisor of two numbers and were done at once, since one of the two has a few values at most.
    /// Absent where there is none.
    #[serde(skip_serializing_if = "is_zero")]
    pub common_divisors: u64,
    /// Loops that halve a number while it is even and were done at once. Absent where there is none.
    #[serde(skip_serializing_if = "is_zero")]
    pub odd_parts: u64,
    /// Words read back through a constant table, and those taken for its index. Absent where there is none.
    #[serde(skip_serializing_if = "is_zero")]
    pub read_backs: u64,
    #[serde(skip_serializing_if = "is_zero")]
    pub read_backs_proved: u64,
    /// Absent for a solver given clauses.
    #[serde(skip_serializing_if = "is_zero")]
    pub word_operations: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub finite_queries: Option<sat::FiniteQueries>,
    pub variables: i32,
    pub clauses: u64,
    pub seconds: f64,
    /// Reading and parsing class files, decoding methods, building circuits, and reading a witness out of a
    /// model: with the solving and evaluating above, the phases of [`crate::phases`].
    pub loading_seconds: f64,
    pub decoding_seconds: f64,
    pub encoding_seconds: f64,
    pub witness_seconds: f64,
    /// What the models the run used take for granted ([`Outcome::assumed`]); absent when they take nothing.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub assumed: Vec<String>,
    /// Attached to the corresponding assumptions in the public Statement.
    #[serde(skip)]
    pub assumption_ids: BTreeMap<String, String>,
    /// The loops beyond the bound that an invariant covers ([`Outcome::loops`]); absent when there is none.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub loops: Vec<String>,
    /// What those invariants say of two numbers together ([`Outcome::relations`]); absent when they say nothing.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub relations: Vec<String>,
    /// Methods that allocated arrays without individual cells ([`Outcome::large_arrays`]).
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub large_arrays: Vec<String>,
    /// The loops whose unwinding ran out at the bound ([`Outcome::exhausted`]), each with its class, method, line,
    /// trip count and the `--unwind` that covers it where the checker reads one; absent when there is none.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub exhausted_unwinding: Vec<Exhausted>,
    /// In a pair of versions, the places and reads that took bits the other side's were given, and the loops'
    /// summaries that were one made before ([`Outcome::tied`]); absent when none.
    #[serde(skip_serializing_if = "is_zero")]
    pub tied: u64,
    #[serde(skip_serializing_if = "is_zero")]
    pub summaries_reused: u64,
    /// In a pair of versions, the calls taken as one function of both and the ones related to an earlier call
    /// ([`Outcome::calls_as_one_function`]); absent when none.
    #[serde(skip_serializing_if = "is_zero")]
    pub calls_as_one_function: u64,
    #[serde(skip_serializing_if = "is_zero")]
    pub calls_related: u64,
    /// Whether the check ran again with every call as written ([`Outcome::calls_as_written`]).
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub calls_as_written: bool,
    /// Whether the run left an input for a JVM to decide about ([`Outcome::needs_jvm`]).
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub needs_jvm: bool,
}

fn arithmetic_summary(answers: u64) -> String {
    match answers {
        0 => String::new(),
        1 => "; linear arithmetic gave one answer during search".into(),
        n => format!("; linear arithmetic gave {n} answers during search"),
    }
}

impl Stats {
    /// Whether a large allocation required a memory assumption ([`Engine::new_large_array`]).
    pub(crate) fn assumes_memory(&self) -> bool {
        !self.large_arrays.is_empty()
    }

    /// The words of a verdict for the loops an invariant covers: `; 2 loops beyond the bound covered by invariants
    /// the checker found and proved (p.C.m at pc 4, p.C.n at pc 9)`, or nothing; then, in a pair of versions, for the
    /// calls taken as one function of both ([`ties`]), or for a check run again with every call as written.
    pub fn covered_loops(&self) -> String {
        let mut out = match self.loops.len() {
            0 => String::new(),
            1 => format!("; 1 loop beyond the bound covered by an invariant the checker found and proved ({})", self.loops[0]),
            n => format!("; {n} loops beyond the bound covered by invariants the checker found and proved ({})", self.loops.join(", ")),
        };
        out.push_str(&arithmetic_summary(self.arithmetic_answers));
        if self.calls_as_one_function > 0 {
            out.push_str(&format!("; {} calls of methods both versions share taken as one function of both, {} of them related to an earlier call by their inputs", self.calls_as_one_function, self.calls_related));
        }
        if self.calls_as_written {
            out.push_str("; run again with every call as written, after calls taken as one function left it undecided");
        }
        out
    }
}

/// The type filter at entry. Strings also require a length bound, and an application array's
/// component and accompanying parameters must pass the classpath check in `reference_inputs::shape`.
pub fn unsupported_parameter(t: &Type) -> Option<String> {
    match t {
        t if t.is_primitive() => None,
        Type::Array(element) if matches!(**element, Type::Boolean | Type::Byte | Type::Char | Type::Short | Type::Int | Type::Long) => None,
        Type::Array(element) if is_string(element) => None,
        t if reference_inputs::heap_array(t) => None,
        t if is_string(t) => None,
        other => Some(format!("a {} parameter", other.java_name())),
    }
}

const STRING: &str = "java/lang/String";

fn is_string(t: &Type) -> bool {
    matches!(t, Type::Object(name) if name == STRING)
}

/// The most code units the engine computes a String's content to: a concatenation that could make more gives a
/// String whose content is a named limit ([`Obj::limit`]), never a truncated one. An input's length is its own
/// bound ([`Parameters::max_string_length`]), and a literal has the units it has. It was 64 until a library's
/// error message needed more: Spring's `TypeMismatchException` names the value's type, the required type and the
/// property, some 150 units for a binding of a short name.
pub const MAX_STRING_CONTENT: usize = 256;

/// A cell of a `String[]` parameter in a witness ([`Outcome::raw_arrays`]): `null`, or `s:` and the String's code
/// units in decimal, comma-separated (`s:65,71,69`; `s:` for the empty String).
pub fn string_element(units: Option<&[u16]>) -> String {
    match units {
        None => "null".to_string(),
        Some(units) => format!("s:{}", units.iter().map(u16::to_string).collect::<Vec<_>>().join(",")),
    }
}

/// [`string_element`] read back: `Err` for a cell that is neither.
pub fn read_string_element(raw: &str) -> Result<Option<Vec<u16>>, String> {
    if raw == "null" {
        return Ok(None);
    }
    let units = raw.strip_prefix("s:").ok_or_else(|| format!("{raw:?} is not a String[] cell"))?;
    if units.is_empty() {
        return Ok(Some(Vec::new()));
    }
    units.split(',').map(|u| u.parse::<u16>().map_err(|_| format!("{u:?} is not a code unit"))).collect::<Result<Vec<u16>, String>>().map(Some)
}

/// The width of a cell of an array of `element`s: what a store keeps of the value, which a load extends to an
/// int (a boolean and a char without sign, a byte and a short with it) or leaves a long.
fn cell_width(element: &Type) -> usize {
    match element {
        Type::Boolean => 1,
        Type::Byte => 8,
        Type::Char | Type::Short => 16,
        Type::Long | Type::Double => 64,
        _ => 32,
    }
}

/// A value on the operand stack or in a local: a 32-bit word (including float), a 64-bit word
/// (long or double), a reference to an object of the path's (one this run made, an exception, a string) or `null`, or a
/// symbolic reference ([`Choice`]).
///
/// A reference whose target is known is `R`, the fast path every reference took before symbolic ones: nothing
/// about it is a formula. A `C` is made only where paths that differ in a reference merge ([`Engine::absorb`]),
/// where a read through a `C` gives references ([`Engine::get_field`]), or where an `aaload` reads a cell at a
/// computed index; a field or an array's cell may then hold one.
#[derive(Debug, Clone)]
enum Val {
    I(Bits),
    J(Bits),
    R(Option<usize>),
    C(Rc<Choice>),
    /// An opaque reference, such as an omitted startup field. Only the engine's
    /// own charset and encoder tags qualify for [`default_charset`] operations.
    Unobserved(Rc<str>),
    /// A bound factory product. Only its admitted access modes can observe it.
    Handle(ArrayHandle),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum ArrayHandle {
    ByteView(byte_views::ByteView),
    ObjectElements,
    /// An instance field of a class of the image, by its place in [`Engine::field_handles`].
    Field(usize),
}

impl Val {
    fn category(&self) -> usize {
        match self {
            Val::J(_) => 2,
            _ => 1,
        }
    }

    /// The reference as a choice: a known one is the only option, under `TRUE`. `None` for a primitive.
    fn options(&self) -> Option<Vec<(Lit, Option<usize>)>> {
        match self {
            Val::R(r) => Some(vec![(TRUE, *r)]),
            Val::C(c) => Some(c.0.clone()),
            _ => None,
        }
    }
}

/// A symbolic reference: one of a finite set of the path's objects, or null, each under a guard. The guards are
/// pairwise exclusive, and under the path's condition one of them holds, so the reference is the target of the
/// guard that holds. Options are sorted by target, each target once, at least two of them ([`choice`]), so that two
/// choices of the same guards and targets are equal.
///
/// `if_acmp`, `ifnull`, `ifnonnull` and `instanceof` on one are formulas over the guards (but for two Locales,
/// whose identity the JDK's cache decides: [`locale`]), `getfield` reads each
/// candidate's field and chooses among the values by the guards, and `putfield` writes each candidate's field
/// under its guard ([`Engine::put_field`]); an `aastore` stores one into a cell as it is when every candidate is of
/// the element type, and an `aaload` gives the one a cell holds. Every other instruction that needs to know the
/// object (a call on it, an array instruction on it, `checkcast`, `athrow`, a monitor) splits the path per option
/// first ([`Engine::concrete_ref`]), the reference then known on each.
#[derive(Debug, Clone, PartialEq, Eq)]
struct Choice(Vec<(Lit, Option<usize>)>);

/// The reference that is each target under its guard: options under `FALSE` dropped, the guards of one target
/// joined, sorted by target; a known reference when one target is left.
fn choice(b: &mut Blaster, options: Vec<(Lit, Option<usize>)>) -> Val {
    let mut by_target: BTreeMap<Option<usize>, Lit> = BTreeMap::new();
    for (g, t) in options {
        if g == FALSE {
            continue;
        }
        let joined = match by_target.get(&t) {
            Some(&h) => b.or(h, g),
            None => g,
        };
        by_target.insert(t, joined);
    }
    if let Some((&t, _)) = by_target.iter().find(|(_, &g)| g == TRUE) {
        return Val::R(t);
    }
    if by_target.len() <= 1 {
        return Val::R(by_target.into_keys().next().flatten());
    }
    Val::C(Rc::new(Choice(by_target.into_iter().map(|(t, g)| (g, t)).collect())))
}

/// An object made during the run: its class, and the fields written so far (an application exception's, say), or
/// the array it is.
///
/// A `java.lang.String` whose content the engine knows holds it in `array`: an [`Array`] of `char` cells, its
/// length the String's (symbolic, for an input), each cell a UTF-16 code unit, any of the 65,536, so that a
/// surrogate alone or a NUL is a content like any other ([`Obj::content`]). A String with no `array` is opaque:
/// what a conversion the engine doesn't model made (a number's digits), or a concatenation beyond
/// [`MAX_STRING_CONTENT`], whose `limit` says so. Its identity is its index, apart from its content: two Strings of
/// one content are two objects, as on the JVM.
#[derive(Debug, Clone)]
struct Obj {
    class: String,
    /// A JVM `new` instruction named this exact class. A modeled factory can supply only a declared type.
    bytecode_new: bool,
    fields: BTreeMap<String, Val>,
    array: Option<Array>,
    /// Why an opaque String has no content, where that is a named limit rather than a gap.
    limit: Option<String>,
    /// The objects this one is, each under its guard, the guards exclusive: a String a JDK method returned that is
    /// the very String it was called on where nothing changed (`substring` of the whole range, `toLowerCase` of a
    /// String with no upper case), or the literal `""` where the result is empty. The content is this object's
    /// either way; only a comparison of references ([`Engine::same_lit`]) reads it.
    same: Vec<(Lit, usize)>,
    /// What a lambda or a method reference's object stands for ([`Lambda`]); the values it captured are its fields.
    lambda: Option<Rc<Lambda>>,
    /// What the object means as a regular expression, where the engine holds it as one ([`regex`]).
    regex: Option<Rc<regex::Regex>>,
    /// Metadata of a copy returned by a qualified reflective lookup on this path.
    member: Option<Rc<reflection::Member>>,
    /// Which allocation made the object: the copies of it on the paths that split after it was made share the
    /// number. Within a heap the number is unique: loop summaries use it to name fields and array cells.
    made: u64,
    /// Whether the object was there when the method a summary is proved of was entered ([`Engine::in_summary`]).
    given: bool,
    /// Whether the object was there when the framed method was entered ([`Options::frame`]): an input or not. In
    /// the proof of an effect contract ([`Options::closed_frame`]) the method reads none of it.
    before: bool,
    /// Of an array of numbers past a summarized loop ([`loops`]): its cells hold any values, and `array.cells` is
    /// what they were once, which nothing reads. A read of a cell is then any value, a write changes nothing, and
    /// what would read the cells in bulk does not take it for an array ([`Obj::as_array`]) and is refused. A table
    /// of a thousand words a loop writes at an index it computes is this and no fresh word for each cell. An array
    /// larger than the engine holds cells for is this from the first, with no cells ([`Obj::is_large`]).
    unknown: bool,
    /// Of such an array, in a pair of versions: the name of what its cells hold, the summary that made them any
    /// values and each write since ([`ties`]), so that two reads of one content at one index are one value. `None`
    /// where it is not kept: a read is then a value of its own.
    content: Option<u64>,
    /// Of an array the engine has no cells of ([`Obj::is_large`]): what is known of what it holds ([`fills`]). `None` in a pair
    /// of versions, and where a read is any value.
    fill: Option<fills::Fill>,
    /// Made by a JDK call under `--gaps assume` that declares a class that is not final ([`Engine::assumed`]): the
    /// JDK's object is of that class or of any below it (`HashSet.clone()`, declared `Object`, returns a `HashSet`),
    /// and `class` is only the declared one. What the object's class would decide beyond what the declared class
    /// settles is refused by name ([`Engine::of_unknown_class`]): a cast or `instanceof` to a class the declared one is
    /// not below, a virtual call (an override may run), a throw (which handler takes it), and the exact class an
    /// effect contract's use or `sameClass` reads.
    assumed: bool,
}

/// An object `invokedynamic` made through `LambdaMetafactory.metafactory`: the interface it implements, the name
/// of that interface's one abstract method, and the method the call of it runs (a lambda's body, which javac
/// compiled to a method of the class it is written in, or the method a method reference names), with as many
/// captured values before the call's own arguments as the site passed. The values are the object's fields, by
/// position ([`captured_key`]).
#[derive(Debug, Clone, PartialEq)]
struct Lambda {
    interface: String,
    serializable: bool,
    name: String,
    handle: crate::classfile::MethodHandle,
    sam_descriptor: String,
    instantiated: MethodDescriptor,
    captured: usize,
}

/// The field of a lambda's object that holds its `i`th captured value.
fn captured_key(i: usize) -> String {
    format!("\u{3bb}{i:03}")
}

/// The number of the next object made ([`Obj::made`]).
static MADE: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);

impl Obj {
    fn initialized_big_number(&self) -> bool {
        !self.assumed && !self.given && !self.unknown &&
            ((self.class == "java/math/BigInteger" && self.fields.contains_key("mag"))
                || (self.class == "java/math/BigDecimal" && self.fields.contains_key("intVal")))
    }

    fn is_instance(&self, cp: &ClassPath, target: &str) -> bool {
        cp.is_subtype(&self.class, target)
            || (target == "java/io/Serializable" && self.lambda.as_ref().is_some_and(|l| l.serializable))
    }

    fn new(class: &str) -> Obj {
        Obj { class: class.to_string(), bytecode_new: false, fields: BTreeMap::new(), array: None, limit: None, same: Vec::new(), lambda: None, regex: None, member: None, made: MADE.fetch_add(1, std::sync::atomic::Ordering::Relaxed), given: false, before: false, unknown: false, content: None, fill: None, assumed: false }
    }

    /// Whether the object is an array that the engine holds no cell of ([`Engine::new_large_array`]): its length is known, and
    /// of what it holds as much as [`Obj::fill`] says.
    fn is_large(&self) -> bool {
        self.unknown && self.array.as_ref().is_some_and(|a| a.cells.is_empty() && a.refs.is_empty())
    }

    /// The array the object is, where its cells are known: not a String's content.
    fn as_array(&self) -> Option<&Array> {
        self.array.as_ref().filter(|_| self.class.starts_with('[') && !self.unknown)
    }

    /// Whether the object is an array, its cells known or not ([`Obj::unknown`]).
    fn is_array(&self) -> bool {
        self.array.is_some() && self.class.starts_with('[')
    }

    /// A String's content: its length and code units.
    fn content(&self) -> Option<&Array> {
        self.array.as_ref().filter(|_| self.class == STRING)
    }
}

/// An array: its length, and a cell for every index it may have (as many as its length can be). An array of
/// primitives has `cells`, each as wide as [`cell_width`] says: a read at a symbolic index is a choice among them,
/// and a write updates each under the condition that the index is its own. An array of references has `refs`,
/// a reference in each cell (an object or null, or a symbolic reference, [`Choice`], as a field may hold), and no
/// `cells`: a reference is not a choice among bits, so an index into one is made a constant first, the path split
/// per cell ([`Engine::concrete_index`]). An index at or beyond the length is out of bounds whatever its cell
/// holds.
#[derive(Debug, Clone)]
struct Array {
    element: Type,
    length: Bits,
    cells: Vec<Bits>,
    refs: Vec<Val>,
}

/// Whether an array of `element`s holds references.
fn holds_references(element: &Type) -> bool {
    matches!(element, Type::Object(_) | Type::Array(_))
}

/// The class an object of type `t` has, as [`ClassPath::is_subtype`] names classes: an internal name, or an
/// array's descriptor (`[I`, `[Lcom/example/Color;`).
fn class_of(t: &Type) -> String {
    match t {
        Type::Object(name) => name.clone(),
        other => other.descriptor(),
    }
}

/// A violating input: the scalar parameters' values and the array parameters' elements, by slot.
#[derive(Debug, Clone, Default)]
struct Input {
    scalars: BTreeMap<u32, String>,
    arrays: BTreeMap<u32, Option<Vec<String>>>,
    same: BTreeMap<u32, u32>,
}

/// A method's decoded code, shared by every frame that runs it.
struct Decoded {
    insns: Vec<Insn>,
    pcs: Vec<u32>,
    index: HashMap<u32, usize>,
    handlers: Vec<ExceptionHandler>,
    max_locals: usize,
    /// Per instruction, its source line, when the class has line numbers: where a gap is met.
    lines: Vec<Option<u16>>,
    /// Per instruction, whether control can reach it from more than one place (the instruction after an `if`'s
    /// scope, a loop header, a handler): where the paths that reach it are merged ([`Engine::merge`]).
    joins: Vec<bool>,
    /// Whether an instruction is where a loop is left: a join once paths are merged eagerly ([`Engine::eager`]).
    exits: Vec<bool>,
    /// By instruction, the locals that are live before it: read on some way from there before they are written
    /// (an exception's handler is a way from every instruction its range covers). A local that is not live holds
    /// nothing the method will read, so a path waiting at a join forgets it ([`Frame::forget_dead`]), and two
    /// paths that differ only in such a local are of one shape.
    live: Vec<Vec<bool>>,
    /// The loops: each head a branch goes back to (its pc), with the pc of the last instruction that does.
    loops: Vec<(u32, u32)>,
    /// The method's descriptor.
    descriptor: String,
}

/// Adapt the normal result after control returns to the functional interface call.
#[derive(Clone, Default, PartialEq, Eq)]
enum LambdaReturn {
    #[default]
    Pass,
    Discard,
    BoxInt,
    IntegerValueOf,
    Adapt(Type, Type),
    AdaptResult(Type, Type),
}

#[derive(Clone)]
struct Frame {
    class: Rc<ClassFile>,
    method: String,
    code: Rc<Decoded>,
    /// The index (into `code.insns`) of the instruction being executed.
    at: usize,
    locals: Vec<Option<Val>>,
    stack: Vec<Val>,
    /// Adapt the implementation result before advancing the caller's interface instruction.
    lambda_return: LambdaReturn,
    /// A fresh ThreadLocal.get installs an overriding initialValue's result only on normal return.
    thread_local_key: Option<usize>,
    /// The class whose `<clinit>` the frame runs: when it returns the class is initialized, and when an exception
    /// leaves it the class is erroneous (JVMS §5.5, steps 10 and 11).
    initializes: Option<String>,
    /// The classes the instruction being executed began to initialize and that wait for their superclasses' and
    /// superinterfaces' initializers to finish (JVMS §5.5, step 7), outermost first: the instruction runs again
    /// each time one of those returns, and an exception that leaves it makes them erroneous.
    entered: Vec<String>,
    /// How often the back edges to each loop head (by its pc) were taken since the loop was last entered afresh:
    /// a new frame enters every loop afresh, and a back edge enters afresh each loop whose head is in its body
    /// (see [`Engine::jump`]).
    back_edges: BTreeMap<u32, u32>,
    /// How many conditions the path had when it took the last of these.
    conditions: BTreeMap<u32, usize>,
    /// Dynamic extent of an actual class initialization, including callees.
    in_initializer: bool,
    /// Enclosing loops which consumed a symbolic operand or tested a symbolic guard.
    symbolic_heads: std::collections::BTreeSet<u32>,
    /// Enclosing initializer loops that actually took a back edge past `--unwind` under the concrete allowance.
    extended_heads: std::collections::BTreeSet<u32>,
    /// The loops, by head, that the frame is in past the bound, in the state an invariant gives ([`loops`]), each with whether
    /// that state stands for every one an iteration leads to: a back edge to such a loop ends the path. They are forgotten
    /// as the counts are.
    summarized: BTreeMap<u32, bool>,
    /// By loop head, the states an invariant was shown of where an iteration may lead to one of another structure, since the
    /// loop was last entered afresh: a path back at the head ends where one of them stands for it ([`Engine::back_at`]).
    stood: BTreeMap<u32, Rc<Vec<Rc<loops::Stands>>>>,
    /// How many structures the state at each loop's head has had past the bound, counted and forgotten as the back edges are.
    structures: BTreeMap<u32, u32>,
}

impl Frame {
    fn new(class: Rc<ClassFile>, method: String, code: Rc<Decoded>, locals: Vec<Option<Val>>) -> Frame {
        Frame { class, method, code, at: 0, locals, stack: Vec::new(), lambda_return: LambdaReturn::Pass, thread_local_key: None, initializes: None, entered: Vec::new(), back_edges: BTreeMap::new(), conditions: BTreeMap::new(), in_initializer: false, symbolic_heads: Default::default(), extended_heads: Default::default(), summarized: Default::default(), stood: Default::default(), structures: Default::default() }
    }

    fn pc(&self) -> u32 {
        self.code.pcs[self.at]
    }

    /// Forgets the locals that are not live before the frame's instruction ([`Decoded::live`]), and holds a slot
    /// for every local the method has.
    fn forget_dead(&mut self) {
        let live = &self.code.live[self.at];
        self.locals.resize(self.locals.len().max(live.len()), None);
        for (s, local) in self.locals.iter_mut().enumerate() {
            if !live.get(s).copied().unwrap_or(true) {
                *local = None;
            }
        }
        // A slot past the method's locals that holds nothing (the second half of a wide store's last slot) is no
        // part of the frame.
        while self.locals.len() > live.len() && self.locals.last().is_some_and(Option::is_none) {
            self.locals.pop();
        }
    }
}

/// One path through the harness: its frames (each with how often its loops' back edges were taken), the condition
/// that selects it (a conjunction of literals), models of that condition, and its objects.
#[derive(Clone)]
struct Path {
    frames: Vec<Frame>,
    cond: Vec<Lit>,
    /// Inputs that take the path, at least one: the solver's answer when the path was split off, or every input
    /// zero for the first, and after a merge the models of every path merged into it (up to [`MOST_MODELS`]). A
    /// side of a branch one of them takes is feasible without asking the solver, so a branch whose two sides are
    /// each taken by a model costs no solver call, and each side keeps the models that take it.
    models: Vec<Model>,
    /// Whether the path is known feasible: a twin split off at a branch the solver did not decide within its
    /// probe's budget keeps its parent's model, which takes the other side, and waits in `Engine::deferred`
    /// until every decided path is done, when the solver is asked about it with all the time left.
    undecided: bool,
    /// Whether the path was just taken from a join point, where it waited for the other paths to arrive, and is
    /// to run the join's instruction rather than wait there again.
    resumed: bool,
    objects: Vec<Obj>,
    /// The object each string or class literal loaded so far is, so that every load of one literal is the same
    /// reference, as the JVM's interned strings and `Class` objects are.
    literals: BTreeMap<Literal, usize>,
    /// The state of initialization of each application class the path has used (JVMS §5.5); a class absent is not
    /// initialized yet.
    classes: BTreeMap<String, ClassState>,
    /// Static values an initializer snapshot on this path could not represent.
    unheld_statics: Rc<BTreeMap<(String, String), String>>,
    /// The static fields of application classes the path has written, by declaring class and name; one it has not
    /// is its `ConstantValue`, or zero or null.
    statics: BTreeMap<(String, String), Val>,
    /// The loop an iteration of which the path runs to find the loop's invariant ([`loops`]).
    probing: Option<loops::Probe>,
    /// What the path has next before any instruction: mostly an invariant of the loop whose bound it went past, once the other
    /// paths that get to its head have joined it ([`loops::Due`]).
    due: Option<Box<loops::Due>>,
    /// Whether the path is past a loop an invariant covers: its state then stands for more than the states a run
    /// reaches, and a computed index into a large array is not followed ([`loops`]).
    loose: bool,
    /// A platform value was universally quantified. A witness must remain valid across its choices.
    unbound_platform_value: Option<&'static str>,
    /// In a pair of versions, the loops (by class, a previous version's copy by its own name, method and head) an
    /// invariant covered on this path since the version it runs began ([`loops`]): one entered again is given its
    /// invariant at once ([`Engine::summarize_at_entry`]). A run's own history, and not the check's, so that two
    /// versions running the same code summarize the same loops at the same points and their states tie ([`ties`]).
    summarized: Rc<std::collections::BTreeSet<(String, String, u32)>>,
    /// In a pair of versions, the calls taken as one function on this path ([`ties`]), on either side: a later
    /// call of the same code takes their outcomes where its inputs are theirs. Facts about the code, so a version's
    /// fresh start keeps them; two paths that join keep the ones both made.
    calls: Rc<Vec<ties::Call>>,
    /// The conditions that followed from those before them, in a check that merges for a position's sake ([`cycles`]): they
    /// have no part in what sets the path apart from another it is merged with.
    decided: Vec<Lit>,
    /// Whether the path has just come back from a call, where such a check merges too: the call may have been one on each of
    /// several objects.
    returned: bool,
}

/// Where a class is in its initialization (JVMS §5.5).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum ClassState {
    /// Begun and not finished: a use of the class from its own initialization goes on as if it were initialized.
    InProgress,
    /// Its `<clinit>` ran and returned, or it has none.
    Done,
    /// Taken to be initialized, its `<clinit>` not run: a `class-initializer` gap assumed, or closed by a contract.
    /// Only its constants are known.
    Assumed,
    /// Its initialization threw: a later use throws `NoClassDefFoundError`.
    Erroneous,
}

/// A string or class literal, the identity of what an `ldc` of it loads: a string by its code units, an isolated
/// surrogate included, so that two literals are one object exactly when the JVM interns them as one.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
enum Literal {
    Str(Vec<u16>),
    Class(String),
    /// A primitive mirror belongs to a different namespace from reference classes.
    PrimitiveClass(String),
    /// The current or previous original application's loader. A retained loader keeps its own deployment.
    Loader { previous: bool },
    /// The `java.util.logging.Logger` of a name ([`runtime`]).
    Logger(Vec<u16>),
    /// A charset of `java.nio.charset.StandardCharsets`, by its field's name ([`bytes`]).
    Charset(&'static str),
    /// A constant of `java.util.Locale`, by its field's name ([`locale`]).
    Locale(String),
    /// A level of `java.util.logging.Level` the engine has, by its field's name ([`runtime`]).
    Level(&'static str),
    /// The one thread of the run ([`runtime`]).
    Thread,
    /// The one map `Collections.emptyMap()` returns ([`runtime`]).
    EmptyMap,
    CollectionsEmptyList,
    CollectionsEmptySet,
    HashSetPresent,
    JavaLangAccess(String),
    /// `Buffer.SCOPED_MEMORY_ACCESS`, which the accessors of a buffer read and write words with ([`byte_views`]).
    RawMemory,
    BasicBase64Decoder,
    BasicBase64Encoder,
    EmptySuppressedArray,
    ListEmptyStorage(bool),
    /// The private Character cache as read by valueOf on its ASCII branch.
    AsciiBoxes,
    LineSeparator,
    /// `String.CASE_INSENSITIVE_ORDER` ([`strings::IGNORING_CASE`]).
    IgnoringCase,
    /// `Boolean.TRUE` or `Boolean.FALSE` ([`runtime::truth_constant`]).
    Truth(bool),
    /// A wrapper's mandated cache entry, distinct for each class and small value.
    CachedIntegral(&'static str, i32),
    /// The `BigInteger` its class keeps for a small value, the one magnitude array the two of a sign apart share, and
    /// its table of the positive or of the negative ones ([`ClassPath::small_integers`]).
    SmallInteger(i32),
    SmallMagnitude(u32),
    SmallIntegers(bool),
    /// The `Unsafe` and the lookup of the class named that an admitted class of the image asks for ([`field_handles`]).
    Unsafe,
    LookupOf(String),
    /// What `Runtime.getRuntime()` returns ([`Engine::platform_memory`]).
    Runtime,
}

/// Where a path waits at a join point: for each frame, outermost first, where it is in the method, then the class
/// and the method. Where it is: each loop around its instruction, outermost first, as the loop's head and how
/// often the frame has gone round it, then the instruction itself (its pc). The paths of one group are at the same
/// instruction of the same calls in the same iteration of every loop around it, and the group earliest in the
/// harness (the smallest key) is resumed first, since what is still running can only arrive at a later one: of two
/// frames in one loop, the one that has gone round it less is the earlier, whichever instruction of the loop each
/// is at, and a frame in a loop is later than one before the loop's head and earlier than one past its end.
type JoinKey = Vec<(Vec<(u32, u32)>, String, String)>;

fn join_key(path: &Path, loops: bool) -> JoinKey {
    path.frames
        .iter()
        .map(|f| {
            let pc = f.pc();
            // The loops the frame has left say nothing of where it is; the ones around it do, gone round or not.
            let mut place: Vec<(u32, u32)> = if loops { f.code.loops.iter().filter(|(head, last)| *head <= pc && pc <= *last).map(|(head, _)| (*head, f.back_edges.get(head).copied().unwrap_or(0))).collect() } else { Vec::new() };
            place.push((pc, 0));
            (place, f.class.name.clone(), f.method.clone())
        })
        .collect()
}

/// The value that is `x` where `g` holds and `y` where it doesn't: bits chosen bit by bit, references a
/// [`Choice`] of both's options. `None` when the two are not of one kind ([`mergeable`]).
fn choose(b: &mut Blaster, g: Lit, x: &Val, y: &Val) -> Option<Val> {
    if matches!((x, y), (Val::Unobserved(a), Val::Unobserved(c)) if a == c) { return Some(x.clone()); }
    match (x, y) {
        (Val::Handle(a), Val::Handle(c)) if a == c => Some(x.clone()),
        (Val::I(p), Val::I(q)) if p != q && b.has_positions() && b.same_where(&[g], p, q).is_some() => Some(y.clone()),
        (Val::I(p), Val::I(q)) => Some(Val::I(if p == q { p.clone() } else { b.ite_bits(g, p, q) })),
        (Val::J(p), Val::J(q)) => Some(Val::J(if p == q { p.clone() } else { b.ite_bits(g, p, q) })),
        (Val::R(p), Val::R(q)) if p == q => Some(x.clone()),
        (Val::C(p), Val::C(q)) if p == q => Some(x.clone()),
        _ => {
            let (xs, ys) = (x.options()?, y.options()?);
            let mut options = Vec::with_capacity(xs.len() + ys.len());
            for (h, t) in xs {
                options.push((b.and(g, h), t));
            }
            for (h, t) in ys {
                options.push((b.and(-g, h), t));
            }
            Some(choice(b, options))
        }
    }
}

/// Makes every copy of `choice` in the path's state (locals, stacks, static fields, objects' fields) the known
/// reference `target`, once the path has taken the option of `target`.
fn substitute(path: &mut Path, choice: &Rc<Choice>, target: Option<usize>) {
    exchange(path, choice, &Val::R(target));
}

/// Makes every copy of `choice` in the path's state `value`.
fn exchange(path: &mut Path, choice: &Rc<Choice>, value: &Val) {
    let fix = |v: &mut Val| {
        if matches!(v, Val::C(c) if Rc::ptr_eq(c, choice) || **c == **choice) {
            *v = value.clone();
        }
    };
    for frame in &mut path.frames {
        frame.locals.iter_mut().flatten().for_each(fix);
        frame.stack.iter_mut().for_each(fix);
    }
    path.statics.values_mut().for_each(fix);
    for o in &mut path.objects {
        o.fields.values_mut().for_each(fix);
        if let Some(array) = &mut o.array {
            array.refs.iter_mut().for_each(fix);
        }
    }
}

/// Whether two values can be one value under a condition: both ints, both longs, or both references, which
/// are a [`Choice`] by the condition where they differ.
fn mergeable(a: &Val, b: &Val) -> bool {
    matches!((a, b), (Val::I(_), Val::I(_)) | (Val::J(_), Val::J(_)) | (Val::R(_) | Val::C(_), Val::R(_) | Val::C(_)))
        || matches!((a, b), (Val::Unobserved(x), Val::Unobserved(y)) if x == y)
        || matches!((a, b), (Val::Handle(x), Val::Handle(y)) if x == y)
}

/// Whether two paths at the same join point have states of one shape, so that they can be merged slot by slot and
/// object by object: the same slots and objects, each object of the same class with the same fields (the paths
/// differ only in bits and in which objects references denote), an array's cells of references among them.
fn same_shape(a: &Path, b: &Path) -> bool {
    frames_alike(a, b) && a.objects.len() == b.objects.len() && a.literals == b.literals && a.objects.iter().zip(&b.objects).all(|(o, q)| alike(o, q))
}

/// Whether two paths at the same join point have frames, static fields and initialized classes that can be made
/// one: all of [`same_shape`] but the objects.
fn frames_alike(a: &Path, b: &Path) -> bool {
    let slots = |x: &Option<Val>, y: &Option<Val>| match (x, y) {
        (None, None) => true,
        (Some(x), Some(y)) => mergeable(x, y),
        _ => false,
    };
    a.frames.len() == b.frames.len()
        && a.frames.iter().zip(&b.frames).all(|(f, g)| f.locals.len() == g.locals.len() && f.locals.iter().zip(&g.locals).all(|(x, y)| slots(x, y)) && f.stack.len() == g.stack.len() && f.stack.iter().zip(&g.stack).all(|(x, y)| mergeable(x, y)))
        && a.frames.iter().zip(&b.frames).all(|(f, g)| Rc::ptr_eq(&f.code, &g.code) && f.lambda_return == g.lambda_return && f.thread_local_key == g.thread_local_key && f.initializes == g.initializes && f.entered == g.entered && f.summarized == g.summarized)
        && a.classes == b.classes
        && a.unheld_statics == b.unheld_statics
        && a.statics.len() == b.statics.len()
        && a.statics.iter().zip(&b.statics).all(|((k, x), (l, y))| k == l && mergeable(x, y))
}

/// Whether two objects, one of each of two paths, can be one object that is the first on its path and the second
/// on the other: the same class, known or assumed on both, the same fields of the same kinds, the same kind of content.
fn alike(o: &Obj, q: &Obj) -> bool {
    o.class == q.class
        && o.assumed == q.assumed
        && o.limit == q.limit
        && o.lambda == q.lambda
        && o.regex == q.regex
        && o.member == q.member
        && o.given == q.given
        && o.before == q.before
        && o.fields.len() == q.fields.len()
        && o.fields.iter().zip(&q.fields).all(|((k, x), (l, y))| k == l && mergeable(x, y))
        && match (&o.array, &q.array) {
            (None, None) => true,
            // A String's or a builder's content of fewer cells is padded when the two are made one: a cell
            // at or past the length is never read.
            (Some(x), Some(y)) => x.element == y.element && (x.cells.len() == y.cells.len() || holds_text(&o.class)) && x.refs.len() == y.refs.len(),
            _ => false,
        }
}

/// Where each object of `other` is in the heap that holds both paths' objects, for two paths at a join point whose
/// heaps are not of one shape (one made objects the other did not: a loop that makes one per element, left after
/// different counts): an object of `into` it is made one with, or a place after `into`'s objects. `None` when the
/// frames cannot be made one.
///
/// Any pairing is sound that pairs an object with at most one other, since an object of the merged heap is
/// `into`'s where `into`'s path is taken and `other`'s elsewhere, and a reference is renumbered with its object. The
/// one chosen keeps the merged heap small: a literal with the same literal; an object with its own copy on the
/// other path ([`Obj::made`]); then the objects the two paths hold in the same place (a local, a field of two
/// paired objects, a cell of two paired arrays).
fn align(into: &Path, other: &Path) -> Option<Vec<usize>> {
    if !frames_alike(into, other) || !into.literals.keys().eq(other.literals.keys()) {
        return None;
    }
    let mut map: Vec<Option<usize>> = vec![None; other.objects.len()];
    let mut taken = vec![false; into.objects.len()];
    let mut paired: std::collections::VecDeque<(usize, usize)> = std::collections::VecDeque::new();
    for (literal, &j) in &other.literals {
        let i = into.literals[literal];
        if taken[i] || map[j].is_some() || !alike(&into.objects[i], &other.objects[j]) {
            return None;
        }
        (map[j], taken[i]) = (Some(i), true);
        paired.push_back((i, j));
    }
    let made: HashMap<u64, usize> = into.objects.iter().enumerate().map(|(i, o)| (o.made, i)).collect();
    for (j, q) in other.objects.iter().enumerate() {
        if map[j].is_some() {
            continue;
        }
        if let Some(&i) = made.get(&q.made).filter(|&&i| !taken[i] && alike(&into.objects[i], q)) {
            (map[j], taken[i]) = (Some(i), true);
            paired.push_back((i, j));
        }
    }
    // The objects two values hold in the same place, to try as a pair.
    fn held(x: &Val, y: &Val, out: &mut std::collections::VecDeque<(usize, usize)>) {
        if let (Val::R(Some(i)), Val::R(Some(j))) = (x, y) {
            out.push_back((*i, *j));
        }
    }
    let mut candidates = std::collections::VecDeque::new();
    for (f, g) in into.frames.iter().zip(&other.frames) {
        f.locals.iter().zip(&g.locals).for_each(|(x, y)| {
            if let (Some(x), Some(y)) = (x, y) {
                held(x, y, &mut candidates);
            }
        });
        f.stack.iter().zip(&g.stack).for_each(|(x, y)| held(x, y, &mut candidates));
    }
    into.statics.values().zip(other.statics.values()).for_each(|(x, y)| held(x, y, &mut candidates));
    loop {
        // What two paired objects hold in the same place comes before the next candidate.
        while let Some((i, j)) = paired.pop_front() {
            let (o, q) = (&into.objects[i], &other.objects[j]);
            o.fields.values().zip(q.fields.values()).for_each(|(x, y)| held(x, y, &mut candidates));
            if let (Some(x), Some(y)) = (&o.array, &q.array) {
                x.refs.iter().zip(&y.refs).for_each(|(x, y)| held(x, y, &mut candidates));
            }
            o.same.iter().zip(&q.same).for_each(|((_, t), (_, u))| candidates.push_back((*t, *u)));
        }
        let Some((i, j)) = candidates.pop_front() else { break };
        if map[j].is_none() && !taken[i] && alike(&into.objects[i], &other.objects[j]) {
            (map[j], taken[i]) = (Some(i), true);
            paired.push_back((i, j));
        }
    }
    for (left, right) in into.frames.iter().zip(&other.frames) {
        if let Some(key) = right.thread_local_key {
            if map[key] != left.thread_local_key { return None; }
        }
    }
    // Appending a second copy under the same allocation number would make by_allocation
    // forget one of them. Keep the paths separate if the copies could not be paired.
    if map.iter().zip(&other.objects).any(|(place, object)| place.is_none() && made.contains_key(&object.made)) {
        return None;
    }
    let mut next = into.objects.len();
    Some(
        map.into_iter()
            .map(|place| {
                place.unwrap_or_else(|| {
                    next += 1;
                    next - 1
                })
            })
            .collect(),
    )
}

/// Renumbers every reference the path's state holds (its frames, static fields, literals, and its objects' fields,
/// cells and identities): the object `o` becomes `number(o)`. The objects themselves stay where they are.
fn renumber(path: &mut Path, number: &dyn Fn(usize) -> usize) {
    let value = |v: &mut Val| match v {
        Val::R(Some(o)) => *o = number(*o),
        Val::C(c) => {
            let mut options: Vec<(Lit, Option<usize>)> = c.0.iter().map(|(g, t)| (*g, t.map(number))).collect();
            options.sort_by_key(|(_, t)| *t);
            *v = Val::C(Rc::new(Choice(options)));
        }
        _ => {}
    };
    for obj in &mut path.objects {
        obj.fields.values_mut().for_each(value);
        if let Some(array) = &mut obj.array {
            array.refs.iter_mut().for_each(value);
        }
        for (_, t) in &mut obj.same {
            *t = number(*t);
        }
    }
    for frame in &mut path.frames {
        frame.thread_local_key = frame.thread_local_key.map(number);
        frame.locals.iter_mut().flatten().for_each(value);
        frame.stack.iter_mut().for_each(value);
    }
    path.statics.values_mut().for_each(value);
    for o in path.literals.values_mut() {
        *o = number(*o);
    }
    // The results of the calls the path recorded ([`ties::Call`]): a later call related to one takes its result
    // by the object's number.
    if path.calls.iter().any(|c| matches!(c.result, Some(Val::R(Some(_)) | Val::C(_)))) {
        for call in Rc::make_mut(&mut path.calls) {
            if let Some(v) = &mut call.result {
                value(v);
            }
        }
    }
}

/// Whether an object of `class` holds text in its array: a String's content or a StringBuilder's, whose cells at
/// or past the length nothing reads.
fn holds_text(class: &str) -> bool {
    class == STRING || class == strings::BUILDER
}

/// Drops the objects the path's state no longer reaches and numbers the rest in the order it reaches them: the
/// literals in their order, then each frame's locals and stack from the outermost, then the static fields, each
/// object followed through its fields, its array's references and the objects it is ([`Obj::same`]). What a
/// path computed and let go of (the Strings a call made on the way to its result) is then no part of its shape,
/// and two paths that reach the same join by different work are one shape again ([`same_shape`]).
fn collect(path: &mut Path) {
    fn targets(v: &Val, out: &mut Vec<usize>) {
        match v {
            Val::R(Some(o)) => out.push(*o),
            Val::C(c) => out.extend(c.0.iter().filter_map(|(_, t)| *t)),
            _ => {}
        }
    }
    let mut roots = Vec::new();
    roots.extend(path.literals.values().copied());
    for frame in &path.frames {
        roots.extend(frame.thread_local_key);
        frame.locals.iter().flatten().for_each(|v| targets(v, &mut roots));
        frame.stack.iter().for_each(|v| targets(v, &mut roots));
    }
    path.statics.values().for_each(|v| targets(v, &mut roots));
    // Depth first, each object numbered when first reached.
    let mut number: Vec<Option<usize>> = vec![None; path.objects.len()];
    let mut order = Vec::new();
    let mut stack: Vec<usize> = roots.into_iter().rev().collect();
    while let Some(o) = stack.pop() {
        if number[o].is_some() {
            continue;
        }
        number[o] = Some(order.len());
        order.push(o);
        let obj = &path.objects[o];
        let mut next = Vec::new();
        obj.fields.values().for_each(|v| targets(v, &mut next));
        if let Some(array) = &obj.array {
            array.refs.iter().for_each(|v| targets(v, &mut next));
        }
        next.extend(obj.same.iter().map(|(_, t)| *t));
        stack.extend(next.into_iter().rev());
    }
    if order.len() == path.objects.len() && order.iter().enumerate().all(|(i, o)| i == *o) {
        return;
    }
    // A call's result the state no longer reaches goes with it: that record relates no later call by its result.
    let gone = |v: &Val| match v {
        Val::R(Some(o)) => number[*o].is_none(),
        Val::C(c) => c.0.iter().any(|(_, t)| t.is_some_and(|t| number[t].is_none())),
        _ => false,
    };
    if path.calls.iter().any(|c| c.result.as_ref().is_some_and(gone)) {
        for call in Rc::make_mut(&mut path.calls) {
            if call.result.as_ref().is_some_and(gone) {
                call.result = None;
            }
        }
    }
    path.objects = order.iter().map(|&o| path.objects[o].clone()).collect();
    renumber(path, &|o| number[o].expect("a reached object"));
}

/// How a path ended.
enum End {
    /// The harness returned: the property holds on this path.
    Returned,
    /// The path condition cannot be satisfied.
    Infeasible,
    /// The harness's assertion failed on a path of this condition, which the solver found satisfiable.
    Violation(Vec<Lit>, Option<&'static str>),
    /// A loop needed more iterations than the bound.
    Unwound(String),
    /// The path reached a gap under `--gaps strict`, which refuses it: what lies beyond it is not known.
    Gap,
    /// The path reached a join point and waits there for the paths that arrive after it.
    Parked,
    /// The path is back at the head (a pc) of a loop an invariant covers ([`loops`]), in a state the head's state
    /// stands for: with the path, where it is that loop's invariant that is still being found.
    Back(u32, Option<Box<Path>>),
    /// The path left the loop an iteration of which is run to find its invariant ([`loops::Probe`]).
    Left,
}

/// Why the engine stops without a verdict.
#[derive(Debug)]
enum Stop {
    Unsupported(String),
    Budget(String),
    /// The check is to start again with its inputs written in another way.
    Again(cycles::Again),
}

type Step = Result<Option<End>, Stop>;

/// Where a use of a class leaves its initialization ([`Engine::initialise_class`]).
enum Initialising {
    /// Initialized, or being initialized by an enclosing use: the instruction goes on.
    Ready,
    /// A `<clinit>` was pushed to run first.
    Running,
    /// The class, or one it needs first, is erroneous: `NoClassDefFoundError`.
    Erroneous,
    /// A gap ended the path.
    End(End),
}

/// Which sides of a branch are feasible under the path condition.
enum Sides {
    /// Both, with the path's models that take each side (the solver's answer where none of its own did).
    Both { then_models: Vec<Model>, else_models: Vec<Model> },
    Then,
    Else,
    /// The side the path's models take, the other undecided: the solver did not answer within the probe's budget.
    Undecided { model_takes_then: bool },
}

/// How many models a path keeps after a merge: the first ones, since every path has at least one.
const MOST_MODELS: usize = 16;

/// The least work a branch probe is given, in the solver's conflicts ([`Engine::probe`]): about two seconds of
/// CaDiCaL on a formula of a few hundred thousand clauses, and less on a smaller one. `Pricing#total`'s regression
/// proof (VF-010) has a feasible side that takes 5,167, about a second, which the old floor of a second of time
/// decided on some runs and not others.
const PROBE_CONFLICTS: u64 = 10_000;

/// The work a question is given before its numbers are looked at ([`linear`]), in the solver's conflicts. Most questions are answered
/// sooner, in a millisecond or two, which looking takes as well.
const BEFORE_NUMBERS: u64 = 200;

/// The work the solver has on a question that its numbers did not answer in a few steps, before they are given many.
const FIRST_CONFLICTS: u64 = 10_000;

/// The fewest paths the search for a smaller witness runs past the first violation, when fewer ran before it
/// ([`Engine::witness_budget`]).
const WITNESS_PATHS: u64 = 64;

struct Engine<'a> {
    scope: boundary::Scope,
    cp: &'a ClassPath,
    summaries: std::sync::Arc<Vec<Summary>>,
    pure: Option<(String, String, String)>,
    own_induction: bool,
    /// The method a stated write set frames ([`Options::frame`]).
    frame: Option<(String, String, String)>,
    /// Whether it is proved as an effect contract ([`Options::closed_frame`]).
    closed_frame: bool,
    effects: std::sync::Arc<Vec<Effect>>,
    stand_ins: std::sync::Arc<Vec<StandIn>>,
    b: Blaster,
    codes: HashMap<(String, String, String, bool), Rc<Decoded>>,
    pending: Vec<Path>,
    /// The paths the solver did not decide in time, taken up when `pending` is empty.
    deferred: Vec<Path>,
    /// The paths waiting at join points, by where they wait; a group is merged and resumed when `pending` is
    /// empty, the earliest first.
    waiting: BTreeMap<JoinKey, Vec<Path>>,
    merges: u64,
    merge_after: u64,
    merge_heaps_after: u64,
    /// How many of the paths do not count for that: those of a loop's iterations, outside of it ([`Engine::iterate`]).
    aside: u64,
    /// Whether a loop beyond the bound is given an invariant ([`Options::invariants`]). Not in an attempt that gives a path up at
    /// the bound ([`Past::GivenUp`]).
    invariants: bool,
    /// Whether a loop is done at once where the code is one of those whose outcome is known exactly ([`divisors`], [`rounds`]):
    /// [`Options::invariants`] as it was asked for. Such an outcome is no invariant, it is the state the loop leaves, so an attempt
    /// within the bound has it too, as every check had before there were attempts.
    loops_at_once: bool,
    /// [`Options::past`].
    past: Past,
    unwind: u32,
    started: Instant,
    deadline: Instant,
    /// Set at the first violation: the paths and the solver's work (conflicts, [`Blaster::work`]) at which the search
    /// for a smaller witness stops, as many again as the first violation took, at least [`WITNESS_PATHS`] paths and
    /// [`PROBE_CONFLICTS`] conflicts. Counted in work, not time, so that the witness reported is the same on every
    /// machine and every run, as the probes are (VF-010).
    witness_budget: Option<(u64, u64)>,
    /// Whether each class met so far runs with assertions, as a JVM was told: one bit a class ([`runtime::ASSERTIONS`]).
    assertions: Vec<Lit>,
    /// An input that breaks the claim if a JVM shows it to ([`Engine::await_jvm`]).
    awaiting: Option<Input>,
    /// The classes that may not as well be initialized before a loop that is the first to use them
    /// ([`Engine::initialise_early`]).
    late: std::collections::HashSet<String>,
    max_paths: u64,
    paths: u64,
    /// The harness's scalar parameters: slot, type and bits, for reading the input off a model.
    params: Vec<(u32, Type, Bits)>,
    /// The harness's array parameters: slot, element type, length and cells, for reading the input off a model
    /// (the cells as made; a path writes into its own copy of the object).
    arrays: Vec<(u32, Type, Bits, Vec<Bits>)>,
    /// The array parameters of any length: slot, element type, length and what the caller's array holds ([`fills`]).
    texts: Vec<(u32, Type, Bits, fills::Fill)>,
    /// The buffers a loop was seen to fill from a text ([`Engine::buffered`]), by allocation: the text, and the allocation of the array
    /// it was taken from.
    pieces: HashMap<u64, (fills::Fill, u64)>,
    /// What [`fills::front`] said of a content, by its name, the text's and how long the array is.
    fronts: HashMap<(u64, u64, Bits), (Bits, Bits)>,
    /// The arrays in which the loop whose invariant is looked for lays down a piece of a text, by allocation ([`Engine::lay`]).
    lays: HashMap<u64, loops::Lays>,
    /// How many searches kept such a piece.
    searches: u64,
    /// What [`fills::laid`] said of a content, by its name and the search's.
    laid: HashMap<(u64, u64), Option<fills::Laid>>,
    /// What the models the run used take for granted beyond the bytecode (the default locale, under
    /// [`strings::LOCALE_ASSUMPTION`]), for the statement.
    assumed: std::collections::BTreeSet<String>,
    /// Mathematical brackets are reusable. Each invocation still gets its own rounding choice.
    trig_brackets: HashMap<(trig::Function, u64), (u64, u64)>,
    /// See [`Outcome::reciprocals`].
    reciprocals: u64,
    reciprocals_proved: u64,
    /// See [`Outcome::quotients`].
    quotients: u64,
    /// See [`Outcome::common_divisors`].
    common_divisors: u64,
    odd_parts: u64,
    /// The quotients by a divisor of few values, by the quotient and the divisor.
    by_few: HashMap<(Bits, Bits), quotients::ByFew>,
    /// The numbers that a word was built as one of ([`divisors`]).
    one_of: HashMap<Bits, quotients::Picked>,
    /// The loops known by one round, and what came of halving ([`rounds`]).
    rounds: rounds::Rounds,
    /// See [`Outcome::read_backs`].
    read_backs: u64,
    read_backs_proved: u64,
    assumption_ids: BTreeMap<String, String>,
    /// The loops an invariant covered past the bound ([`loops`]), for the outcome.
    loops: std::collections::BTreeSet<String>,
    /// What the invariants of those loops say of two numbers together, each with its loop ([`Engine::related`]).
    relations: std::collections::BTreeSet<String>,
    /// Methods that allocated arrays without individual cells ([`Engine::new_large_array`]).
    large_arrays: std::collections::BTreeSet<String>,
    /// The loops whose unwinding ran out at the bound, by class, method and head ([`loops::Exhausted`]).
    exhausted: BTreeMap<(String, String, u32), Exhausted>,
    /// The gaps met on a path that is past no loop's invariant: a gap that is not among them was met only where
    /// what a loop writes is any value, and the exhausted unwinding is then the first stop, not the gap.
    met_exactly: std::collections::BTreeSet<Gap>,
    /// Whether the path that ended last was past a loop's invariant ([`Path::loose`]), for a stop the search reads
    /// off how a path ended (a candidate counterexample nothing qualified).
    ended_past: bool,
    /// While an iteration is run to find a loop's invariant: the arrays read or written at an index that is no
    /// constant, by allocation, each with the index ([`loops`]).
    indexed: Option<Vec<loops::Indexed>>,
    /// The input whose way is taken at each branch while a loop is followed under it ([`loops`]), with no question to the solver.
    guided: Option<Model>,
    /// The states in which the paths of an iteration leave its loop, while one is run to find the loop's invariant ([`loops`]).
    leaving: Option<Vec<Path>>,
    /// The differences computed in that iteration, each by what was taken from what ([`Engine::subtracted`]).
    differed: Vec<loops::Differed>,
    /// The numbers it compares, two at a time.
    compared: Vec<(Bits, Bits)>,
    /// The same loops by class, method and head, for [`Engine::summarize_at_entry`].
    known_loops: HashMap<(String, String, u32), loops::Known>,
    /// Of each loop whose head has had states of several structures, the locals that every iteration run so far leaves greater
    /// or less ([`Engine::ends_throughout`]).
    measured: HashMap<(String, String, u32), std::collections::BTreeSet<(usize, bool)>>,
    /// The instance fields a class of the image has asked for a handle of ([`field_handles`]).
    field_handles: Vec<field_handles::FieldHandle>,
    /// The values a pair of versions' two runs share where they run the same code from the same state ([`ties`]).
    ties: ties::Ties,
    /// Each `String[]` parameter's own array, by slot: its length, and for each cell whether it is null, and the
    /// length and code units of the String it holds otherwise.
    string_arrays: Vec<(u32, Bits, Vec<(Lit, Bits, Vec<Bits>)>)>,
    object_arrays: Vec<reference_inputs::InputArray>,
    /// The array parameters that are a choice ([`Parameters`]): slot, and each option's guard with the slot whose
    /// own array it is, or null.
    choices: Vec<(u32, Vec<(Lit, Option<u32>)>)>,
    max_array_length: u32,
    /// Whether the caller's arrays may have any length, so that they have no cells ([`fills`]).
    any_length: bool,
    /// One literal per entry of [`STAGES`], true when every parameter is in the range; built at the first
    /// violation, so that a proof pays nothing for them.
    stage_lits: Vec<Option<Lit>>,
    gap_mode: GapMode,
    /// The gaps met so far, with where.
    met: BTreeMap<Gap, std::collections::BTreeSet<Site>>,
    /// The contracts that close gaps, and the gaps they closed so far, with where.
    contracts: std::sync::Arc<BTreeMap<Gap, Closure>>,
    applied: BTreeMap<Gap, std::collections::BTreeSet<Site>>,
    /// Whether an object of a class has a field that a subclass along its chain declares again, by class: only
    /// then does an access need the field's resolution to find its key ([`ClassPath::field_key`]).
    hides: HashMap<String, bool>,
    /// What the JVM initializes before a class, by class ([`gaps::initialization_supers`]).
    supers: HashMap<String, Rc<Vec<String>>>,
    /// Whether the engine runs a class's `<clinit>`, by class ([`gaps::runs_initializer`]).
    runs: HashMap<String, bool>,
    /// The observed initializers ([`Options::observed`]).
    observed: std::sync::Arc<crate::observed::Observations>,
    /// What stands for the JVM's default charset once the code asked for it ([`Engine::default_charset`]).
    default_charset: Option<Rc<str>>,
    /// Tags opaque encoder results, never used as their Java identity.
    default_encoder: Option<Rc<str>>,
    previous: Option<std::sync::Arc<crate::relocate::Previous>>,
    /// [`Options::calls_as_one_function`].
    calls_as_one_function: bool,
    /// [`Options::cycles`], [`Options::repeats`], and the numbers that the program divides by constants, in their order.
    cycles: Vec<cycles::Input>,
    repeats: cycles::Repeats,
    dividends: Vec<(Bits, i64)>,
    /// Which numbers are divided already ([`quotients`]).
    divided: quotients::Divided,
    /// The inputs that the check is about, and the parameters that have a few values, where it has a part of the time for all of
    /// them together ([`one_by_one`]).
    part: one_by_one::Part,
    small: Vec<one_by_one::Small>,
    /// The greatest number whose `Integer` the JVM caches, which its settings can raise: any, once a box depends on it.
    integer_cache: Option<Bits>,
    /// The time spent decoding methods, and reading witnesses out of models (their solving and encoding apart).
    decoding: Duration,
    witness: Duration,
}

fn unsupported<T>(what: impl Into<String>) -> Result<T, Stop> {
    Err(Stop::Unsupported(what.into()))
}

/// Whether a load or store instruction of `kind` fits an array of `element`s, as the verifier requires.
fn check_kind(kind: ArrayKind, element: &Type) -> Result<(), Stop> {
    let fits = match kind {
        ArrayKind::Int => *element == Type::Int,
        ArrayKind::Long => *element == Type::Long,
        ArrayKind::Byte => matches!(element, Type::Byte | Type::Boolean),
        ArrayKind::Boolean => *element == Type::Boolean,
        ArrayKind::Char => *element == Type::Char,
        ArrayKind::Short => *element == Type::Short,
        ArrayKind::Float => *element == Type::Float,
        ArrayKind::Double => *element == Type::Double,
        ArrayKind::Ref => return unsupported("arrays of references"),
    };
    if fits {
        Ok(())
    } else {
        unsupported(format!("a {kind:?} array instruction on a {}[]", element.java_name()))
    }
}

/// Checks `class.method` of the harness: every path either returns or is infeasible (verified), or one throws the
/// `AssertionError` on an input the solver names (violation).
///
/// In a pair of versions a call both versions share may be taken as one function of both ([`ties`]): a proof with
/// such calls is a proof, and a counterexample is run on a JVM before it is believed. A check they leave undecided
/// (an opaque result a String method asks the content of, a limit, the time) runs again in the time left with every
/// call as written, and that run's outcome is the check's ([`Outcome::calls_as_written`]); with less than a second
/// left, the first run's is.
pub fn check(cp: &ClassPath, class: &str, method: &str, options: &Options) -> Result<Outcome, Error> {
    let started = Instant::now();
    let (given, mut options) = (options.timeout, options.clone());
    let first = cycles::check(&mut options, |options| check_once(cp, class, method, options))?;
    let first = one_by_one::in_parts(first, |part| {
        cycles::check(&mut Options { part, timeout: given.saturating_sub(started.elapsed()), ..options.clone() }, |options| check_once(cp, class, method, options))
    })?;
    let options = &options;
    if first.verdict != Verdict::Unverifiable || first.calls_as_one_function == 0 {
        return Ok(first);
    }
    let left = given.saturating_sub(started.elapsed());
    // With no time left the second run would end at once, and its account would hide the first's.
    if left < Duration::from_secs(1) {
        return Ok(first);
    }
    let mut as_written = Options { calls_as_one_function: false, timeout: left, ..options.clone() };
    let mut second = cycles::check(&mut as_written, |options| check_once(cp, class, method, options))?;
    second.calls_as_written = true;
    Ok(second)
}

fn check_once(cp: &ClassPath, class: &str, method: &str, options: &Options) -> Result<Outcome, Error> {
    let started = Instant::now();
    let Some(harness) = cp.bytecode(class)? else {
        return Err(Error::new(format!("harness class {class} not found")));
    };
    let m = harness.method_by_name(method).ok_or_else(|| Error::new(format!("no method {method} in {class}")))?.clone();
    let descriptor = MethodDescriptor::parse(&m.descriptor)?;
    sat::configuration()?;
    let mut solver = (options.solver)();
    let transcript = match transcript::destination(options.transcript.as_deref()) {
        None => None,
        Some(path) if solver.terms().is_some() => {
            return Err(Error::new(format!("cannot write the transcript {}: it records clauses, and {} is given the engine's terms", path.display(), solver.signature())));
        }
        Some(path) => {
            let header = [
                format!("jvmcontract {}: the own checker's solver calls, in order ({})", env!("CARGO_PKG_VERSION"), "lib/src/bmc/transcript.rs"),
                format!("solver: {}", solver.signature()),
                format!("check: {class}.{method}{}", m.descriptor),
                format!("options: unwind {}, max array length {}, max paths {}, merge after {}, timeout {:.3} s, gaps {}", options.unwind, options.max_array_length, options.max_paths, options.merge_after, options.timeout.as_secs_f64(), options.gaps.name()),
            ];
            Some(transcript::Transcript::create(&path, &header).map_err(|e| Error::new(format!("cannot write the transcript {}: {e}", path.display())))?)
        }
    };
    let certified = transcript.is_some();
    let mut b = Blaster::over(solver, transcript);
    // A certificate is of what the solver said, so that nothing else may answer there.
    if options.max_array_length > MOST_CELLS && !certified && !b.takes_terms() {
        b.keep_numbers(8);
    }
    // Emit a gate when an assertion or a solver query first observes it.
    b.defer();
    let mut engine = Engine {
        scope: options.scope.clone(),
        cp,
        b,
        codes: HashMap::new(),
        pending: Vec::new(),
        deferred: Vec::new(),
        waiting: BTreeMap::new(),
        merges: 0,
        merge_after: options.merge_after,
        merge_heaps_after: options.merge_heaps_after,
        aside: 0,
        invariants: options.invariants && !matches!(options.past, Past::GivenUp(_)),
        loops_at_once: options.invariants,
        past: options.past.clone(),
        unwind: options.unwind,
        started,
        deadline: started + options.timeout,
        witness_budget: None,
        assertions: Vec::new(),
        awaiting: None,
        late: Default::default(),
        max_paths: options.max_paths,
        paths: 0,
        params: Vec::new(),
        arrays: Vec::new(),
        texts: Vec::new(),
        pieces: HashMap::new(),
        fronts: HashMap::new(),
        lays: HashMap::new(),
        searches: 0,
        laid: HashMap::new(),
        string_arrays: Vec::new(),
        object_arrays: Vec::new(),
        assumed: Default::default(),
        trig_brackets: HashMap::new(),
        reciprocals: 0,
        reciprocals_proved: 0,
        quotients: 0,
        common_divisors: 0,
        odd_parts: 0,
        by_few: HashMap::new(),
        one_of: HashMap::new(),
        rounds: Default::default(),
        read_backs: 0,
        read_backs_proved: 0,
        assumption_ids: Default::default(),
        loops: Default::default(),
        relations: Default::default(),
        large_arrays: Default::default(),
        exhausted: Default::default(),
        met_exactly: Default::default(),
        ended_past: false,
        known_loops: Default::default(),
        measured: Default::default(),
        field_handles: Vec::new(),
        ties: Default::default(),
        indexed: None,
        guided: None,
        leaving: None,
        differed: Vec::new(),
        compared: Vec::new(),
        choices: Vec::new(),
        // The arrays that a method makes have cells up to a small bound where a caller's may have any length.
        max_array_length: if options.max_array_length > MOST_CELLS { FEW_CELLS } else { options.max_array_length },
        any_length: options.max_array_length > MOST_CELLS,
        stage_lits: vec![None; STAGES.len()],
        gap_mode: options.gaps,
        met: BTreeMap::new(),
        contracts: options.contracts.clone(),
        summaries: options.summaries.clone(),
        pure: options.pure.clone(),
        own_induction: options.own_induction,
        frame: options.frame.clone(),
        closed_frame: options.closed_frame,
        effects: options.effects.clone(),
        stand_ins: options.stand_ins.clone(),
        applied: BTreeMap::new(),
        hides: HashMap::new(),
        supers: HashMap::new(),
        runs: HashMap::new(),
        observed: options.observed.clone(),
        default_charset: None,
        default_encoder: None,
        previous: options.previous.clone(),
        calls_as_one_function: options.calls_as_one_function,
        cycles: options.cycles.clone(),
        repeats: options.repeats,
        dividends: Vec::new(),
        divided: Default::default(),
        part: options.part.clone(),
        small: Vec::new(),
        integer_cache: None,
        decoding: Duration::ZERO,
        witness: Duration::ZERO,
    };
    // An observed initializer is one the engine has the result of: an initializer that uses the class's static
    // fields is no further outside the fragment for it ([`gaps::runs_initializer`]), which is decided anew.
    if *cp.requested_models.borrow() != *options.models {
        *cp.requested_models.borrow_mut() = (*options.models).clone();
        cp.initializer_runs.borrow_mut().clear();
    }
    if *cp.observed_initializers.borrow() != options.observed.keys().cloned().collect() {
        *cp.observed_initializers.borrow_mut() = options.observed.keys().cloned().collect();
        cp.initializer_runs.borrow_mut().clear();
    }
    let loading_before = cp.loading();
    let solver = engine.b.signature();
    let jdk = gaps::jdk_release();
    let outcome = |engine: &Engine, verdict: Verdict, input: Input, stage: Option<String>, problem: Option<String>| Outcome {
        verdict,
        needs_jvm: false,
        raw_inputs: input.scalars,
        raw_arrays: input.arrays,
        raw_same: input.same,
        stage,
        problem,
        paths: engine.paths,
        merges: engine.merges,
        solves: engine.b.solves,
        conflicts: engine.b.work(),
        inputs_tried: engine.b.listed,
        calls_tried: engine.b.tries,
        calls_drawn: engine.b.hits,
        calls_mended: engine.b.mended,
        cycles: engine.cycles.iter().map(|input| input.cycle()).collect(),
        parts: 0,
        step_checks: engine.b.step_checks(),
        arithmetic_answers: engine.b.arithmetic_answers,
        solving: engine.b.solving.as_secs_f64(),
        evaluated: engine.b.evaluated,
        evaluating: engine.b.evaluating.as_secs_f64(),
        clauses: engine.b.clauses,
        variables: engine.b.emitted_variables(),
        divisions: engine.b.divisions().0,
        refined: engine.b.divisions().1,
        multiplications: engine.b.multiplications().0,
        refined_multiplications: engine.b.multiplications().1,
        reciprocals: engine.reciprocals,
        reciprocals_proved: engine.reciprocals_proved,
        quotients: engine.quotients,
        common_divisors: engine.common_divisors,
        odd_parts: engine.odd_parts,
        read_backs: engine.read_backs,
        read_backs_proved: engine.read_backs_proved,
        word_operations: engine.b.word_operations() as u64,
        finite_queries: engine.b.finite_queries(),
        seconds: started.elapsed().as_secs_f64(),
        loading: (cp.loading() - loading_before).as_secs_f64(),
        decoding: engine.decoding.as_secs_f64(),
        encoding: engine.b.encoding.as_secs_f64(),
        witness: engine.witness.as_secs_f64(),
        solver: solver.clone(),
        gaps: gaps::records(&engine.met, jdk.as_deref(), Some(if engine.gap_mode.refuses() { GapTreatment::Refused } else { GapTreatment::Assumed })).into_iter().chain(gaps::contract_records(&engine.applied, &engine.contracts, jdk.as_deref())).collect(),
        gap_mode: engine.gap_mode,
        assumed: engine.assumed.iter().map(|a| a.to_string()).collect(),
        assumption_ids: engine.assumption_ids.clone(),
        loops: engine.loops.iter().cloned().collect(),
        relations: engine.relations.iter().cloned().collect(),
        large_arrays: engine.large_arrays.iter().cloned().collect(),
        exhausted: engine.exhausted.values().cloned().collect(),
        tied: engine.ties.shared,
        summaries_reused: engine.ties.reused,
        calls_as_one_function: engine.ties.calls,
        calls_related: engine.ties.calls_related,
        calls_as_written: false,
        call_boundary: engine.b.call_boundary.clone(),
        transcript: engine.b.transcript_path().map(std::path::Path::to_path_buf),
        wanted: None,
        small: engine.small.clone(),
    };

    let result = 'search: {
        // The inputs: fresh bits per parameter, in its range; an array parameter is an object of a fresh length up to
        // the bound (the first path's condition) with fresh cells.
        let mut locals: Vec<Option<Val>> = Vec::new();
        let mut objects: Vec<Obj> = Vec::new();
        let mut cond: Vec<Lit> = Vec::new();
        let mut slot = 0u32;
        // Each array parameter's own array: slot, type and object.
        let mut own: Vec<(u32, Type, usize)> = Vec::new();
        let options_in = &options.parameters;
        let object_shape = match reference_inputs::shape(cp, &descriptor.params, options.max_array_length) {
            Ok(shape) => shape,
            Err(why) => break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(why))),
        };
        let made = engine.cycled_parameters(&descriptor.params, &mut cond);
        for t in &descriptor.params {
            if let Some(why) = unsupported_parameter(t) {
                break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(format!("outside the fragment: {why}"))));
            }
            // An array, or a String (its code units, as an array of chars is): its own object, of every length up
            // to its bound.
            let held = match t {
                Type::Array(element) => Some(((**element).clone(), options.max_array_length, t.descriptor())),
                t if is_string(t) => match options_in.max_string_length {
                    Some(bound) => Some((Type::Char, bound, STRING.to_string())),
                    None => break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some("outside the fragment: a java.lang.String parameter with no bound on its length (bmc::Parameters::max_string_length)".into()))),
                },
                _ => None,
            };
            if let Some((element, bound, class)) = held {
                if bound > MOST_CELLS && (is_string(t) || is_string(&element)) {
                    break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(format!("outside the fragment: a java.lang.String of up to {bound} code units (the most is {MOST_CELLS})"))));
                }
                let length = engine.b.fresh(32);
                let zero = engine.b.constant(0, 32);
                // A caller has no array that the JVM would refuse to make.
                let longest = crate::interp::LONGEST_ARRAY as u32;
                if bound > longest {
                    engine.assumed.insert(format!("no array has more than {longest} elements, the most that HotSpot gives one"));
                }
                let most = engine.b.constant(i64::from(bound.min(longest)), 32);
                cond.push(engine.b.sle(&zero, &length));
                cond.push(engine.b.sle(&length, &most));
                if is_string(&element) {
                    // An array of Strings: each cell null or a String of its own, of every content up to the
                    // Strings' bound; no two cells one object.
                    let Some(units) = options_in.max_string_length else {
                        break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some("outside the fragment: a java.lang.String[] parameter with no bound on its Strings' length (bmc::Parameters::max_string_length)".into())));
                    };
                    let most_units = engine.b.constant(i64::from(units), 32);
                    let mut refs = Vec::new();
                    let mut elements = Vec::new();
                    for _ in 0..bound {
                        let n = engine.b.fresh(32);
                        cond.push(engine.b.sle(&zero, &n));
                        cond.push(engine.b.sle(&n, &most_units));
                        let cells: Vec<Bits> = (0..units).map(|_| engine.b.fresh(16)).collect();
                        objects.push(Obj { array: Some(Array { element: Type::Char, length: n.clone(), cells: cells.clone(), refs: Vec::new() }), ..Obj::new(STRING) });
                        let null = engine.b.var();
                        refs.push(choice(&mut engine.b, vec![(null, None), (-null, Some(objects.len() - 1))]));
                        elements.push((null, n, cells));
                    }
                    engine.string_arrays.push((slot, length.clone(), elements));
                    objects.push(Obj { array: Some(Array { element, length, cells: Vec::new(), refs }), ..Obj::new(&class) });
                } else if let Some(shape) = &object_shape {
                    engine.object_arrays.push(reference_inputs::InputArray::allocate(shape, slot, length, bound, &mut engine.b, &mut objects, &mut cond));
                } else if bound > MOST_CELLS {
                    if options.previous.is_some() {
                        break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(format!("outside the fragment: an array parameter of up to {bound} elements in a pair of versions (the most is {MOST_CELLS})"))));
                    }
                    let fill = fills::any();
                    engine.texts.push((slot, element.clone(), length.clone(), fill.clone()));
                    objects.push(Obj { array: Some(Array { element, length, cells: Vec::new(), refs: Vec::new() }), unknown: true, fill: Some(fill), ..Obj::new(&class) });
                } else {
                    let cells: Vec<Bits> = (0..bound).map(|_| engine.b.fresh(cell_width(&element))).collect();
                    engine.arrays.push((slot, element.clone(), length.clone(), cells.clone()));
                    objects.push(Obj { array: Some(Array { element, length, cells, refs: Vec::new() }), ..Obj::new(&class) });
                }
                own.push((slot, t.clone(), objects.len() - 1));
                // Null, the own arrays of the parameters before it in its group of the same type, and its own,
                // one of them under exclusive guards that cover every input.
                let mut options: Vec<Option<u32>> = Vec::new();
                if options_in.nullable.contains(&slot) {
                    options.push(None);
                }
                if let Some(group) = options_in.may_alias.iter().find(|g| g.contains(&slot)) {
                    options.extend(own.iter().filter(|(s, ty, _)| *s != slot && ty == t && group.contains(s)).map(|(s, _, _)| Some(*s)));
                }
                options.push(Some(slot));
                let mut guarded = Vec::new();
                let mut none_before = TRUE;
                for (i, option) in options.iter().enumerate() {
                    let g = if i + 1 == options.len() {
                        none_before
                    } else {
                        let pick = engine.b.var();
                        let g = engine.b.and(none_before, pick);
                        none_before = engine.b.and(none_before, -pick);
                        g
                    };
                    guarded.push((g, *option));
                }
                let object_of = |s: Option<u32>| s.map(|s| own.iter().find(|(o, _, _)| *o == s).expect("an own array").2);
                let value = choice(&mut engine.b, guarded.iter().map(|(g, s)| (*g, object_of(*s))).collect());
                if guarded.len() > 1 {
                    engine.choices.push((slot, guarded));
                }
                locals.push(Some(value));
                slot += 1;
                continue;
            }
            let bits = match t {
                t if engine.fixed(slot).is_some() => engine.b.constant(engine.fixed(slot).expect("a value"), if *t == Type::Long { 64 } else { 32 }),
                Type::Int | Type::Long if made.contains_key(&slot) => made[&slot].clone(),
                Type::Boolean => {
                    let mut v = vec![FALSE; 32];
                    v[0] = engine.b.var();
                    v
                }
                Type::Byte => {
                    let small = engine.b.fresh(8);
                    engine.b.sext(&small, 32)
                }
                Type::Char => {
                    let small = engine.b.fresh(16);
                    engine.b.zext(&small, 32)
                }
                Type::Short => {
                    let small = engine.b.fresh(16);
                    engine.b.sext(&small, 32)
                }
                Type::Int => engine.b.int_input(options_in.int_intervals.get(&slot).copied()),
                Type::Float => engine.b.fresh(32),
                Type::Long | Type::Double => engine.b.fresh(64),
                _ => unreachable!(),
            };
            engine.params.push((slot, t.clone(), bits.clone()));
            locals.push(Some(if t.slots() == 2 { Val::J(bits) } else { Val::I(bits) }));
            if t.slots() == 2 {
                locals.push(None);
            }
            slot += u32::from(t.slots());
        }
        let code = engine.code(&harness, &m.name, &m.descriptor).map_err(|e| Error::new(stop_text(&e)))?;
        locals.resize(code.max_locals.max(locals.len()), None);
        let mut models = vec![Model::default()];
        // Without an answer, and with how the check has to start again if that is why.
        let stopped = |engine: &Engine, stop: Stop| {
            let open = outcome(engine, Verdict::Unverifiable, Input::default(), None, Some(stop_text(&stop)));
            match stop {
                Stop::Again(again) => Outcome { wanted: Some(again), ..open },
                _ => open,
            }
        };
        let outside = engine.outside();
        if !outside.is_empty() {
            cond.extend(outside);
            match engine.solve(&cond) {
                Ok(true) => models = vec![engine.b.snapshot()],
                Ok(false) => break 'search Ok(outcome(&engine, Verdict::Verified, Input::default(), None, None)),
                Err(stop) => break 'search Ok(stopped(&engine, stop)),
            }
        }
        let mut first = Path { frames: vec![Frame::new(harness.clone(), m.name.clone(), code, locals)], cond, models, undecided: false, resumed: false, objects, literals: BTreeMap::new(), classes: BTreeMap::new(), unheld_statics: Default::default(), statics: BTreeMap::new(), probing: None, unbound_platform_value: None, loose: false, summarized: Default::default(), calls: Default::default(), decided: Vec::new(), returned: false, due: None };
        let snapshots = engine.observed.clone();
        for (root, _) in snapshots.iter().filter(|(_, o)| o.joint_fields.is_some()) {
            if let Err(stop) = engine.take_observed(&mut first, root) {
                break 'search Ok(stopped(&engine, stop));
            }
        }
        engine.pending.push(first);

        // The smallest violating input so far, by stage: a path that only has one outside the stages does not end the
        // search, since another path may have one in the first stage, as it does when the first path to fail is an
        // overflow and the second a rounding. The search for a better one is given as much work again as the first
        // took (`witness_budget`), within the deadline; the violation stands whatever the remaining paths do.
        let mut best: Option<(usize, Input)> = None;
        let mut platform_failures = FALSE;
        let mut unqualified = None;
        // The first path that was given up at the bound.
        let mut given_up = None;
        // Whether every such candidate was on a path past a loop's invariant: the exhausted unwinding is then the
        // first stop ([`past_exhausted`]).
        let mut unqualified_only_past = true;
        // The first violating path that only arrays too long to be written down take, and whether every such path was past an
        // invariant. Another path may have a shorter one, as it does where the first to fail is an overflow.
        let mut long: Option<String> = None;
        let mut long_only_past = true;
        // Whether a path ended at a gap, which is on record where it did.
        let mut at_gap = false;
        let violation = |engine: &Engine, best: Option<(usize, Input)>| {
            let (stage, input) = best.expect("a violation");
            let stage = STAGES.get(stage).map(|(lo, hi)| format!("[{lo}:{hi}]"));
            outcome(engine, Verdict::Violation, input, stage, None)
        };
        loop {
            if let Some((paths, work)) = engine.witness_budget {
                if engine.paths >= paths || engine.b.work() >= work {
                    break;
                }
            }
            let path = match engine.next_path() {
                Ok(Some(path)) => path,
                Ok(None) => break,
                Err(stop) => break 'search Ok(if best.is_some() { violation(&engine, best) } else { stopped(&engine, stop) }),
            };
            if engine.paths > engine.max_paths {
                break 'search Ok(if best.is_some() { violation(&engine, best) } else { outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(format!("more than {} paths; the budget is spent", engine.max_paths))) });
            }
            match engine.run(path) {
                Ok(End::Returned) | Ok(End::Infeasible) | Ok(End::Parked) | Ok(End::Back(..)) | Ok(End::Left) => {}
                Ok(End::Gap) => at_gap = true,
                Ok(End::Violation(mut cond, platform)) => {
                    // Before anything of the input is held fixed.
                    let short = match engine.with_short_texts(&mut cond) {
                        Ok(short) => short,
                        Err(stop) => break 'search Ok(if best.is_some() { violation(&engine, best) } else { outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(stop_text(&stop))) }),
                    };
                    if let Some(why) = platform {
                        match engine.qualify_platform_failure(&mut cond, &mut platform_failures) {
                            Ok(true) => {}
                            Ok(false) => {
                                unqualified = Some(why);
                                unqualified_only_past &= engine.ended_past;
                                if !short {
                                    continue;
                                }
                                match engine.await_jvm(&cond, why) {
                                    Ok(true) if best.is_none() => engine.bound_the_rest(started),
                                    Ok(_) => {}
                                    Err(stop) => break 'search Ok(if best.is_some() { violation(&engine, best) } else { outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(stop_text(&stop))) }),
                                }
                                continue;
                            }
                            Err(stop) => break 'search Ok(if best.is_some() { violation(&engine, best) } else { stopped(&engine, stop) }),
                        }
                    }
                    if !short {
                        long_only_past &= engine.ended_past;
                        if long.is_none() {
                            match engine.too_long(&cond) {
                                Ok(why) => long = Some(why),
                                Err(stop) => break 'search Ok(if best.is_some() { violation(&engine, best) } else { outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(stop_text(&stop))) }),
                            }
                        }
                        continue;
                    }
                    let (stage, input) = match engine.staged_input(&cond) {
                        Ok(found) => found,
                        Err(stop) if best.is_some() => {
                            let _ = stop;
                            break 'search Ok(violation(&engine, best));
                        }
                        Err(stop) => break 'search Ok(stopped(&engine, stop)),
                    };
                    if best.as_ref().is_none_or(|(s, _)| stage < *s) {
                        if best.is_none() {
                            engine.bound_the_rest(started);
                        }
                        best = Some((stage, input));
                    }
                    if stage == 0 {
                        break 'search Ok(violation(&engine, best));
                    }
                }
                Ok(End::Unwound(what)) => {
                    if let Past::GivenUp(most) = options.past {
                        if given_up.is_none() {
                            engine.deadline = started.checked_add(most).map_or(engine.deadline, |end| engine.deadline.min(end));
                            given_up = Some(what);
                        }
                        continue;
                    }
                    break 'search Ok(if best.is_some() { violation(&engine, best) } else { outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(format!("a loop was not fully unwound with --unwind {} ({what})", options.unwind))) })
                }
                Err(Stop::Unsupported(what)) => {
                    break 'search Ok(if best.is_some() { violation(&engine, best) } else { outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(format!("outside the fragment: {what}"))) })
                }
                Err(stop) => break 'search Ok(if best.is_some() { violation(&engine, best) } else { stopped(&engine, stop) }),
            }
        }
        if best.is_some() {
            break 'search Ok(violation(&engine, best));
        }
        if let Some(problem) = long {
            let exhausted: Vec<Exhausted> = engine.exhausted.values().cloned().collect();
            let problem = if long_only_past { past_exhausted(problem, &exhausted, true) } else { problem };
            break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(problem)));
        }
        if !engine.met.is_empty() && (engine.gap_mode.refuses() || engine.met.keys().any(|g| !g.kind.assumable())) {
            let refused: BTreeMap<Gap, std::collections::BTreeSet<Site>> = engine.met.iter().filter(|(g, _)| engine.gap_mode.refuses() || !g.kind.assumable()).map(|(g, s)| (g.clone(), s.clone())).collect();
            let problem = refused_gaps(&gaps::records(&refused, jdk.as_deref(), None), engine.gap_mode);
            let exhausted: Vec<Exhausted> = engine.exhausted.values().cloned().collect();
            let problem = past_exhausted(problem, &exhausted, refused.keys().all(|g| !engine.met_exactly.contains(g)));
            break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(problem)));
        }
        if let Some(why) = unqualified {
            let problem = format!("a candidate counterexample on a path with {why} requires an independent JVM observation");
            let exhausted: Vec<Exhausted> = engine.exhausted.values().cloned().collect();
            let problem = past_exhausted(problem, &exhausted, unqualified_only_past);
            break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(problem)));
        }
        if let Some(what) = given_up {
            break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some(format!("a loop was not fully unwound with --unwind {} ({what})", options.unwind))));
        }
        if at_gap {
            break 'search Ok(outcome(&engine, Verdict::Unverifiable, Input::default(), None, Some("a path ended at a gap that is not on the run's record".into())));
        }
        Ok(outcome(&engine, Verdict::Verified, Input::default(), None, None))
    };
    engine.hold_notes();
    // The transcript ends with how the run ended; one that could not be written fails the run, which was asked for it.
    let mut result = result;
    if let Ok(out) = &mut result {
        if let Some(input) = engine.awaiting.take().filter(|_| out.verdict == Verdict::Unverifiable) {
            out.needs_jvm = true;
            (out.raw_inputs, out.raw_arrays, out.raw_same) = (input.scalars, input.arrays, input.same);
        }
        let last = format!("{:?}{}", out.verdict, out.problem.as_deref().map(|p| format!(": {p}")).unwrap_or_default());
        if let Some(written) = engine.b.finish_transcript(&last.replace('\n', " ")) {
            let path = out.transcript.clone().unwrap_or_default();
            written.map_err(|e| Error::new(format!("cannot write the transcript {}: {e}", path.display())))?;
        }
    }
    result
}

/// A reason for no verdict (a gap refused, a candidate counterexample nothing qualified) in a run in which the
/// unwinding of loops ran out. Where everything the
/// reason names was met only past such a loop (`only_past`), the exhausted unwinding is the first stop: the reason
/// begins with it, each loop with its place, its trip count and the bound that covers it, and what was met past it
/// follows, since with every iteration unwound it may not be reached at all (Commons Codec #455: a 65-iteration
/// static initializer at `--unwind 32`, then a JDK call no run reaches). Otherwise the reason stands as it is, and
/// the loops are named after it.
pub fn past_exhausted(reason: String, exhausted: &[Exhausted], only_past: bool) -> String {
    if exhausted.is_empty() {
        return reason;
    }
    let loops = exhausted.iter().map(Exhausted::describe).collect::<Vec<_>>().join("; ");
    let again = match covering_unwind(exhausted) {
        Some(unwind) => format!("Run it again with --unwind {unwind} before closing anything else: with every iteration unwound, what follows may not be reached"),
        None => "A larger --unwind follows more iterations exactly, and what follows may not be reached then".to_string(),
    };
    if only_past {
        format!("{}, and that is the first stop: {loops}. Past the bound the checker goes on from an invariant of the further iterations, under which what the loop writes is any value, and only on such a path {reason}. {again}", exhausted_text(exhausted))
    } else {
        format!("{reason}. Apart from that, {}: {loops}", exhausted_text(exhausted))
    }
}

/// Why a run that refused gaps has no verdict: each gap by its id, with the call and where.
pub fn refused_gaps(gaps: &[GapRecord], mode: GapMode) -> String {
    let n = gaps.len();
    let list = gaps.iter().map(|g| format!("{} ({} at {})", g.id, g.call, g.sites.join(", "))).collect::<Vec<_>>().join("; ");
    let assumable: Vec<&GapRecord> = gaps.iter().filter(|g| g.kind.assumable()).collect();
    let after = if assumable.is_empty() {
        if n == 1 { "It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)".to_string() } else { "They have no approximation under --gaps assume, since their values could only be made up: only contracts close them (--gaps advised)".to_string() }
    } else {
        let instead = match (gaps, assumable.as_slice()) {
            ([_], [g]) => format!("that {} {}", g.call, g.approximation),
            _ => "what each gap's approximation states".to_string(),
        };
        let rest = if assumable.len() < n { ", except where a gap has no approximation" } else { "" };
        format!("With --gaps assume it assumes instead {instead}, and the verdict names the assumption{rest}")
    };
    format!("the tool's own checker met {n} gap{s}, a construct it does not implement as the JVM does, and refused {it} (--gaps {mode}): {list}. {after}", s = if n == 1 { "" } else { "s" }, it = if n == 1 { "it" } else { "them" }, mode = mode.name())
}

/// The SAT solver checks run on by default, by name and version: `CaDiCaL 1.9.5 (bundled)`, unless the environment
/// variable [`sat::ENV`] chooses another.
pub fn solver_signature() -> String {
    match sat::configuration() {
        Ok(make) => make().signature(),
        Err(e) => format!("none: {}", e.0),
    }
}

/// Runs the engine on a harness for the proof drivers: the class path is the harness, the application classes
/// and their class path (not the JDK classes extracted for JBMC: a JDK method is modelled here, never run), with
/// the tool's models; the result is in JBMC's shape, and a line goes to `work/bmc.log`.
#[allow(clippy::too_many_arguments)] // the settings a proof driver passes on
#[allow(clippy::too_many_arguments)]
pub fn run_for_proof(entries: &[std::path::PathBuf], models: bool, class: &str, method: &str, unwind: u32, max_array_length: u32, timeout: Duration, gaps: &GapSetting, parameters: &Parameters, work: &std::path::Path) -> Result<crate::jbmc::JbmcResult, Error> {
    run_for_proof_with(entries, models, class, method, unwind, max_array_length, timeout, gaps, parameters, &[], None, false, None, false, &[], work)
}

/// [`run_for_proof`] with the calls checked summaries stand in for (`summaries`), and the method the check proves a
/// summary of, or proves by induction (`pure`; `own_induction` says which, [`Options::own_induction`]); the method a
/// write set frames (`frame`), proved as an effect contract where `closed_frame`, and the calls checked effect
/// contracts stand in for (`effects`).
#[allow(clippy::too_many_arguments)]
pub fn run_for_proof_with(entries: &[std::path::PathBuf], models: bool, class: &str, method: &str, unwind: u32, max_array_length: u32, timeout: Duration, gaps: &GapSetting, parameters: &Parameters, summaries: &[Summary], pure: Option<(String, String, String)>, own_induction: bool, frame: Option<(String, String, String)>, closed_frame: bool, effects: &[Effect], work: &std::path::Path) -> Result<crate::jbmc::JbmcResult, Error> {
    let cp = crate::witness::classpath(entries.iter().chain(&gaps.class_dir).map(std::path::PathBuf::as_path))?.with_models(models).with_previous(gaps.previous.clone());
    let paired = gaps.previous.as_ref().filter(|p| p.fresh_states).cloned();
    let outcome = check(&cp, class, method, &Options { scope: gaps.scope.clone(), unwind, timeout, max_array_length, gaps: gaps.mode, contracts: gaps.contracts.clone(), observed: gaps.observed.clone(), models: gaps.models.clone(), stand_ins: gaps.stand_ins.clone(), previous: paired, past: gaps.past.clone(), parameters: parameters.clone(), summaries: std::sync::Arc::new(summaries.to_vec()), pure, own_induction, frame, closed_frame, effects: std::sync::Arc::new(effects.to_vec()), ..Options::default() })?;
    let log = work.join("bmc.log");
    let _ = std::fs::write(&log, format!("jvmcontract's own checker on {class}.{method}\n{}\n", outcome.summary()));
    let pass = lrat::Pass::capture(&outcome,&log)?;
    let mut result = outcome.into_jbmc_result(log);
    if let Some(native) = &mut result.native { native.pass = pass; }
    Ok(result)
}

/// Where a frame is: its method and the source line of its instruction.
fn site(frame: &Frame) -> Site {
    Site { class: frame.class.name.clone(), method: frame.method.clone(), line: frame.code.lines[frame.at] }
}

fn stop_text(stop: &Stop) -> String {
    match stop {
        Stop::Unsupported(s) | Stop::Budget(s) => s.clone(),
        Stop::Again(again) => again.to_string(),
    }
}

impl ClassFile {
    /// The one method of this name (the harness has one `check`).
    fn method_by_name(&self, name: &str) -> Option<&crate::classfile::Method> {
        self.methods.iter().find(|m| m.name == name)
    }
}

impl<'a> Engine<'a> {
    fn code(&mut self, class: &Rc<ClassFile>, name: &str, descriptor: &str) -> Result<Rc<Decoded>, Stop> {
        let key = (class.name.clone(), name.to_string(), descriptor.to_string(), self.cp.is_map_image(class));
        if let Some(c) = self.codes.get(&key) {
            return Ok(c.clone());
        }
        let started = Instant::now();
        let compiled = self.decode(class, name, descriptor);
        self.decoding += started.elapsed();
        let compiled = compiled?;
        self.codes.insert(key, compiled.clone());
        Ok(compiled)
    }

    /// [`Engine::code`] for a method not decoded yet.
    fn decode(&mut self, class: &Rc<ClassFile>, name: &str, descriptor: &str) -> Result<Rc<Decoded>, Stop> {
        let method = class.method(name, descriptor).ok_or_else(|| Stop::Unsupported(format!("no method {}.{name}{descriptor}", class.name)))?;
        if method.is_native() {
            return unsupported(format!("{}.{name} is native", class.name.replace('/', ".")));
        }
        let code = method.code.as_ref().ok_or_else(|| Stop::Unsupported(format!("{}.{name} has no code", class.name.replace('/', "."))))?;
        let decoded = code.instructions().map_err(|e| Stop::Unsupported(e.to_string()))?;
        let mut index = HashMap::with_capacity(decoded.len());
        let mut insns = Vec::with_capacity(decoded.len());
        let mut pcs = Vec::with_capacity(decoded.len());
        for (i, (pc, insn)) in decoded.into_iter().enumerate() {
            index.insert(pc, i);
            insns.push(insn);
            pcs.push(pc);
        }
        // A join is an instruction with more than one way in: the fall-through from the one before it, a branch
        // to it, or, for a handler, any instruction its range covers.
        let mut ways_in = vec![0u32; insns.len()];
        ways_in[0] += 1;
        for (i, insn) in insns.iter().enumerate() {
            let falls_through = !matches!(insn, Insn::Goto(_) | Insn::Jsr(_) | Insn::Ret(_) | Insn::TableSwitch { .. } | Insn::LookupSwitch { .. } | Insn::Return(_) | Insn::AThrow);
            if falls_through && i + 1 < insns.len() {
                ways_in[i + 1] += 1;
            }
            for target in insn.targets() {
                if let Some(&j) = index.get(&target) {
                    ways_in[j] += 1;
                }
            }
        }
        for h in &code.exception_table {
            if let Some(&j) = index.get(&u32::from(h.handler_pc)) {
                ways_in[j] += 2;
            }
        }
        let joins: Vec<bool> = ways_in.iter().map(|&n| n >= 2).collect();
        let mut loops: BTreeMap<u32, u32> = BTreeMap::new();
        for (i, insn) in insns.iter().enumerate() {
            for target in insn.targets().into_iter().filter(|t| *t <= pcs[i]) {
                let last = loops.entry(target).or_insert(pcs[i]);
                *last = (*last).max(pcs[i]);
            }
        }
        let loops: Vec<(u32, u32)> = loops.into_iter().collect();
        // Where a loop is left is a join too once the paths are many ([`Options::merge_heaps_after`]): one way in,
        // but a path arrives from each iteration that leaves.
        let mut exits = vec![false; insns.len()];
        for (i, insn) in insns.iter().enumerate() {
            let falls_through = !matches!(insn, Insn::Goto(_) | Insn::Jsr(_) | Insn::Ret(_) | Insn::TableSwitch { .. } | Insn::LookupSwitch { .. } | Insn::Return(_) | Insn::AThrow);
            let mut after: Vec<usize> = insn.targets().into_iter().filter_map(|t| index.get(&t).copied()).collect();
            if falls_through && i + 1 < insns.len() {
                after.push(i + 1);
            }
            for j in after {
                if loops.iter().any(|(head, last)| (*head..=*last).contains(&pcs[i]) && !(*head..=*last).contains(&pcs[j])) {
                    exits[j] = true;
                }
            }
        }
        // Liveness, backwards to a fixed point: live before = read here, or live after and not written here.
        let slots = code.max_locals as usize;
        let handlers: Vec<(usize, usize, usize)> = code.exception_table.iter().filter_map(|h| Some((*index.get(&u32::from(h.start_pc))?, index.get(&u32::from(h.end_pc)).copied().unwrap_or(insns.len()), *index.get(&u32::from(h.handler_pc))?))).collect();
        let mut live = vec![vec![false; slots]; insns.len()];
        let mut changed = true;
        while changed {
            changed = false;
            for i in (0..insns.len()).rev() {
                let insn = &insns[i];
                let mut now = vec![false; slots];
                let falls_through = !matches!(insn, Insn::Goto(_) | Insn::Jsr(_) | Insn::Ret(_) | Insn::TableSwitch { .. } | Insn::LookupSwitch { .. } | Insn::Return(_) | Insn::AThrow);
                let mut after: Vec<usize> = insn.targets().into_iter().filter_map(|t| index.get(&t).copied()).collect();
                if falls_through && i + 1 < insns.len() {
                    after.push(i + 1);
                }
                for j in after {
                    for (s, l) in live[j].iter().enumerate() {
                        now[s] |= *l;
                    }
                }
                match insn {
                    Insn::Store(_, s) => {
                        if let Some(l) = now.get_mut(usize::from(*s)) {
                            *l = false;
                        }
                    }
                    Insn::Load(_, s) | Insn::IInc(s, _) | Insn::Ret(s) => {
                        if let Some(l) = now.get_mut(usize::from(*s)) {
                            *l = true;
                        }
                    }
                    // jsr/ret are refused where they run; until then every local is taken to be live.
                    Insn::Jsr(_) => now.iter_mut().for_each(|l| *l = true),
                    _ => {}
                }
                // What a handler reads is live at every instruction it covers, whatever that one writes.
                for (start, end, handler) in &handlers {
                    if (*start..*end).contains(&i) {
                        for (s, l) in live[*handler].clone().iter().enumerate() {
                            now[s] |= *l;
                        }
                    }
                }
                if now != live[i] {
                    live[i] = now;
                    changed = true;
                }
            }
        }
        let lines = pcs.iter().map(|&pc| code.line_at(pc)).collect();
        Ok(Rc::new(Decoded { insns, pcs, index, handlers: code.exception_table.clone(), max_locals: code.max_locals as usize, lines, joins, exits, live, loops, descriptor: descriptor.to_string() }))
    }

    /// Whether the paths are many enough to be merged eagerly ([`Options::merge_heaps_after`]): heaps of two shapes
    /// made one, a path rid of the locals no instruction reads again and of the objects it no longer reaches, and a
    /// loop's exit a join, the paths resumed in the order of the loops they are in. Before that the engine merges
    /// what is of one shape where two ways in meet, and nothing else.
    fn eager(&self) -> bool {
        self.paths - self.aside > self.merge_heaps_after
    }

    /// Runs one path to its end, or, once `Options::merge_after` paths have been explored, to a join point, where
    /// it waits (`End::Parked`) for the paths that arrive after it to be merged with it; twins of it go to `pending`.
    fn run(&mut self, mut path: Path) -> Result<End, Stop> {
        let mut steps: u64 = 0;
        loop {
            if let Some(probe) = &path.probing {
                if probe.left(&path) {
                    self.leaving.iter_mut().for_each(|leaving| leaving.push(path.clone()));
                    return Ok(End::Left);
                }
                if probe.returned(&path) {
                    return Ok(End::Back(0, Some(Box::new(path))));
                }
            }
            if !path.resumed && path.due.is_none() && self.paths - self.aside > self.merge_after && self.guided.is_none() {
                let frame = path.frames.last().expect("a frame");
                let eager = self.eager();
                if frame.code.joins[frame.at] || (eager && frame.code.exits[frame.at]) || path.returned {
                    if eager {
                        path.frames.iter_mut().for_each(Frame::forget_dead);
                    }
                    self.waiting.entry(join_key(&path, eager)).or_default().push(path);
                    return Ok(End::Parked);
                }
            }
            if let Some(due) = path.due.take() {
                let end = match *due {
                    loops::Due::Invariant(wanted) if !path.resumed => {
                        path.frames.iter_mut().for_each(Frame::forget_dead);
                        let mut key = join_key(&path, self.eager());
                        // After the paths that are still in the loop's body, which may come to wait here too.
                        *key.last_mut().expect("a frame").0.last_mut().expect("its instruction") = (wanted.last(&path), u32::MAX);
                        path.due = Some(Box::new(loops::Due::Invariant(wanted)));
                        self.waiting.entry(key).or_default().push(path);
                        return Ok(End::Parked);
                    }
                    loops::Due::Invariant(wanted) => {
                        path.resumed = false;
                        self.cover(&mut path, &wanted)?
                    }
                    loops::Due::Jump(target) => match self.jump(&mut path, target)? {
                        Some(End::Back(head, _)) if path.probing.as_ref().is_some_and(|p| p.is(path.frames.len(), head)) => {
                            return Ok(End::Back(head, Some(Box::new(path))));
                        }
                        end => end,
                    },
                    loops::Due::Return(head, from) => self.back_at(&mut path, head, from)?,
                    loops::Due::Violation(cond, platform) => Some(End::Violation(cond, platform)),
                };
                if let Some(end) = end {
                    self.ended_past = path.loose;
                    return Ok(end);
                }
                continue;
            }
            (path.resumed, path.returned) = (false, false);
            match if self.guided.is_none() { self.summarize_at_entry(&mut path)? } else { None } {
                Some(loops::Covered::GoesOn) => continue,
                Some(_) => {
                    self.ended_past = path.loose;
                    return Ok(End::Back(0, None));
                }
                None => {}
            }
            steps += 1;
            if steps % 256 == 0 && Instant::now() > self.deadline {
                return Err(Stop::Budget("the engine did not finish within the time limit".into()));
            }
            if self.guided.is_some() {
                self.settle_operands(&mut path);
            }
            match self.step(&mut path)? {
                Some(End::Back(head, _)) if path.probing.as_ref().is_some_and(|probe| probe.is(path.frames.len(), head)) => return Ok(End::Back(head, Some(Box::new(path)))),
                Some(end) => {
                    self.ended_past = path.loose;
                    return Ok(end);
                }
                None => {}
            }
        }
    }

    /// Which sides of a branch on `c` are feasible on the path. A condition the path has already taken (the
    /// same comparison of the same values, which the gate hashing makes the same literal: a loop bound both
    /// versions test) is decided without the solver; otherwise a side one of the path's models takes is feasible,
    /// and the solver is asked once, about a side no model takes.
    fn sides(&mut self, path: &mut Path, c: Lit) -> Result<Sides, Stop> {
        // Even a guard implied by the path is symbolic. Do this before the
        // feasibility shortcuts and before either twin can take a back edge.
        if c != TRUE && c != FALSE {
            self.symbolic_initializer_step(path)?;
        }
        if c == TRUE || path.cond.contains(&c) {
            return Ok(Sides::Then);
        }
        if c == FALSE || path.cond.contains(&-c) {
            return Ok(Sides::Else);
        }
        if let Some(mut model) = self.guided.take() {
            let holds = self.b.holds(&mut model, c);
            self.guided = Some(model);
            return Ok(if holds { Sides::Then } else { Sides::Else });
        }
        if let Some(holds) = self.b.known_by_size(&path.cond, c) {
            self.decide(path, if holds { c } else { -c });
            return Ok(if holds { Sides::Then } else { Sides::Else });
        }
        let (mut then_models, mut else_models): (Vec<Model>, Vec<Model>) = (Vec::new(), Vec::new());
        for mut model in path.models.drain(..) {
            if self.b.holds(&mut model, c) {
                then_models.push(model);
            } else {
                else_models.push(model);
            }
        }
        if !then_models.is_empty() && !else_models.is_empty() {
            return Ok(Sides::Both { then_models, else_models });
        }
        let model_takes_then = !then_models.is_empty();
        path.models = if model_takes_then { std::mem::take(&mut then_models) } else { std::mem::take(&mut else_models) };
        let other = self.at_a_position(path, if model_takes_then { -c } else { c });
        *(if model_takes_then { &mut then_models } else { &mut else_models }) = std::mem::take(&mut path.models);
        match other {
            None => {}
            Some(None) => {
                path.models = if model_takes_then { then_models } else { else_models };
                self.decide(path, if model_takes_then { c } else { -c });
                return Ok(if model_takes_then { Sides::Then } else { Sides::Else });
            }
            Some(Some(model)) => {
                (if model_takes_then { &mut else_models } else { &mut then_models }).push(model);
                return Ok(Sides::Both { then_models, else_models });
            }
        }
        let mut assumptions = path.cond.clone();
        assumptions.push(if model_takes_then { -c } else { c });
        let answer = self.probe(&assumptions);
        if let Ok(Some(true)) = answer {
            if model_takes_then {
                else_models.push(self.b.snapshot());
            } else {
                then_models.push(self.b.snapshot());
            }
            return Ok(Sides::Both { then_models, else_models });
        }
        // The path keeps its models, which all take one side.
        path.models = if model_takes_then { then_models } else { else_models };
        if answer?.is_none() {
            return Ok(Sides::Undecided { model_takes_then });
        }
        self.decide(path, if model_takes_then { c } else { -c });
        Ok(if model_takes_then { Sides::Then } else { Sides::Else })
    }

    /// Notes that a literal follows from the path's conditions ([`Path::decided`]).
    fn decide(&self, path: &mut Path, l: Lit) {
        if !self.cycles.is_empty() {
            path.decided.push(l);
        }
    }

    /// Whether every input of the path makes `c` true, asked within a branch probe's budget. No answer in it is no,
    /// so that a rule resting on `c` is left out. The path keeps its models, and gains one at another position that says no.
    fn implied(&mut self, path: &mut Path, c: Lit) -> Result<bool, Stop> {
        if c == TRUE || path.cond.contains(&c) {
            return Ok(true);
        }
        if c == FALSE || path.cond.contains(&-c) || path.models.iter_mut().any(|model| !self.b.holds(model, c)) {
            return Ok(false);
        }
        let holds = self.b.known_by_size(&path.cond, c) == Some(true) || match self.at_a_position(path, -c) {
            Some(None) => true,
            Some(Some(model)) => {
                if path.models.len() < MOST_MODELS {
                    path.models.push(model);
                }
                false
            }
            None => {
                let mut assumptions = path.cond.clone();
                assumptions.push(-c);
                self.probe(&assumptions)? == Some(false)
            }
        };
        if holds {
            self.decide(path, c);
        }
        Ok(holds)
    }

    /// Whether two longs are equal because none of the ints they were widened from wrapped on this path.
    fn equal_without_wrapping(&mut self, path: &mut Path, x: &Bits, y: &Bits) -> Result<bool, Stop> {
        let Some(exact) = self.b.equal_unless_wrapped(x, y) else { return Ok(false) };
        for c in exact {
            if !self.implied(path, c)? {
                return Ok(false);
            }
        }
        Ok(true)
    }

    /// Splits the path on `c` when both sides are feasible: the twin returned takes the then side when
    /// `twin_takes_then`, else the else side, and the path the other; each keeps the models of its side.
    fn split(&self, path: &mut Path, c: Lit, then_models: Vec<Model>, else_models: Vec<Model>, twin_takes_then: bool) -> Path {
        let mut twin = path.clone();
        twin.resumed = false;
        if twin_takes_then {
            twin.models = then_models;
            path.models = else_models;
        } else {
            twin.models = else_models;
            path.models = then_models;
        }
        twin.cond.push(if twin_takes_then { c } else { -c });
        path.cond.push(if twin_takes_then { -c } else { c });
        twin
    }

    /// Splits the path on `c` when the side its models do not take is undecided: the path goes on with its
    /// side, and the twin returned takes the other, undecided, with the path's models (see `Path::undecided`).
    fn split_undecided(&self, path: &mut Path, c: Lit, model_takes_then: bool) -> Path {
        let mut twin = path.clone();
        twin.resumed = false;
        twin.undecided = true;
        twin.cond.push(if model_takes_then { -c } else { c });
        path.cond.push(if model_takes_then { c } else { -c });
        twin
    }

    /// Decides an undecided twin now, with all the time left, where it cannot wait: `None` when it is infeasible.
    fn settle(&mut self, mut twin: Path) -> Result<Option<Path>, Stop> {
        if !self.solve(&twin.cond)? {
            return Ok(None);
        }
        twin.models = vec![self.b.snapshot()];
        twin.undecided = false;
        Ok(Some(twin))
    }

    /// The literal of stage `i`: every parameter within its range (a boolean is in every range).
    fn stage_literal(&mut self, i: usize) -> Lit {
        if let Some(l) = self.stage_lits[i] {
            return l;
        }
        let (lo, hi) = STAGES[i];
        let mut lits = Vec::new();
        let mut values: Vec<(Type, Bits)> = self.params.iter().map(|(_, t, bits)| (t.clone(), bits.clone())).collect();
        for (_, element, _, cells) in &self.arrays {
            values.extend(cells.iter().map(|c| (element.clone(), self.b.extend_cell(element, c))));
        }
        for (_, _, elements) in &self.string_arrays {
            for (_, _, cells) in elements {
                values.extend(cells.iter().map(|c| (Type::Char, self.b.extend_cell(&Type::Char, c))));
            }
        }
        for array in &self.object_arrays {
            array.stage_words(&mut values);
        }
        for (t, bits) in values {
            if t == Type::Boolean {
                continue;
            }
            if matches!(t, Type::Float | Type::Double) {
                lits.push(floating::in_interval(&mut self.b, &bits, lo, hi));
                continue;
            }
            let width = bits.len();
            let low = self.b.constant(lo, width);
            let high = self.b.constant(hi, width);
            let above = self.b.sle(&low, &bits);
            let below = self.b.sle(&bits, &high);
            lits.push(self.b.and(above, below));
        }
        let l = self.b.all(&lits);
        self.stage_lits[i] = Some(l);
        l
    }

    /// An input that takes the violating path of condition `cond`, from the first stage of [`STAGES`] that has
    /// one, or from the whole range (stage `STAGES.len()`) when none does.
    fn staged_input(&mut self, cond: &[Lit]) -> Result<(usize, Input), Stop> {
        // Its solving and encoding are counted as such; the rest is reading the witness.
        let (started, solving, encoding) = (Instant::now(), self.b.solving, self.b.encoding);
        let found = self.staged_input_solved(cond);
        let elsewhere = (self.b.solving - solving) + (self.b.encoding - encoding);
        self.witness += started.elapsed().saturating_sub(elsewhere);
        found
    }

    fn staged_input_solved(&mut self, cond: &[Lit]) -> Result<(usize, Input), Stop> {
        let mut assumptions = cond.to_vec();
        for i in 0..STAGES.len() {
            let l = self.stage_literal(i);
            assumptions.push(l);
            if self.solve(&assumptions)? {
                self.least(&mut assumptions)?;
                return Ok((i, self.input()));
            }
            assumptions.pop();
        }
        if !self.solve(&assumptions)? {
            return Err(Stop::Budget("the solver changed its mind about a violating path".into()));
        }
        self.least(&mut assumptions)?;
        Ok((STAGES.len(), self.input()))
    }

    /// Adds to the condition of a violating path that the arrays that may have any length ([`fills`]) are as short as one of a few
    /// bounds, where a violation has such ones: the input is written down with every element, and a question about short arrays
    /// is an easier one. `false` where none is short enough to be written down. The solver's model is an input either way.
    fn with_short_texts(&mut self, cond: &mut Vec<Lit>) -> Result<bool, Stop> {
        if self.texts.is_empty() {
            return Ok(true);
        }
        for most in [FEW_CELLS as usize, 1 << 10, MOST_SHOWN] {
            let most = self.b.constant(most as i64, 32);
            let lengths: Vec<Bits> = self.texts.iter().map(|(_, _, length, _)| length.clone()).collect();
            let short: Vec<Lit> = lengths.iter().map(|length| self.b.sle(length, &most)).collect();
            cond.push(self.b.all(&short));
            if self.solve(cond)? {
                return Ok(true);
            }
            cond.pop();
        }
        if !self.solve(cond)? {
            return Err(Stop::Budget("the solver changed its mind about a violating path".into()));
        }
        Ok(false)
    }

    /// Why the violating path of condition `cond` gives no counterexample, where its arrays are too long to be written down, and
    /// how long they have to be. The lengths are the only part of the input that is looked for, from the highest bit down, each
    /// with little work: the other paths are still to be run, and a bit with no quick answer stays as it is.
    fn too_long(&mut self, cond: &[Lit]) -> Result<String, Stop> {
        let mut assumptions = cond.to_vec();
        if !self.solve(&assumptions)? {
            return Err(Stop::Budget("the solver changed its mind about a violating path".into()));
        }
        let lengths: Vec<Bits> = self.texts.iter().map(|(_, _, length, _)| length.clone()).collect();
        let mut found: Vec<i64> = lengths.iter().map(|length| self.b.eval(length)).collect();
        for (n, length) in lengths.iter().enumerate() {
            for (k, &bit) in length.iter().enumerate().rev().filter(|(_, bit)| **bit != TRUE && **bit != FALSE) {
                assumptions.push(-bit);
                if found[n] >> k & 1 == 0 {
                    continue;
                }
                // eval reads the SAT model. A successful arithmetic probe only
                // supplies a snapshot and can leave the solver unsatisfied.
                if self.by_solver(&assumptions, SHORTER)? == Some(true) {
                    found = lengths.iter().map(|length| self.b.eval(length)).collect();
                } else {
                    assumptions.pop();
                    assumptions.push(bit);
                }
            }
        }
        let found: Vec<String> = found.iter().map(i64::to_string).collect();
        Ok(format!("{TOO_LONG} {MOST_SHOWN} elements or fewer, the most that are written down. One has arrays of {} elements, in the order of the parameters", found.join(" and ")))
    }

    /// In a run that covered a loop by an invariant ([`loops`]), makes the solver's model of `assumptions` the
    /// least violating input there is under them: the scalar parameters, then each array's length and, of a
    /// String, its code units, each in turn the least it can be with the ones before it as they are (a number not
    /// negative where it can be, a String the first in dictionary order). A witness of such a run is run on the
    /// method before it is believed, every iteration of the loop with it, and what a program takes its counts
    /// from (a cost, a length, the digits of one) is fewest where its input is least. One question to the solver
    /// for each bit that is set, up to [`LEAST_QUESTIONS`] and for at most half the time the run has left when the
    /// violation is found: a descent that runs out of either leaves the bits it has not asked about as the model
    /// has them, and the violation stands (before, the time limit passing in the descent lost it: example 287's
    /// byte guard on 6.3.7, whose violating path is found after four minutes and asks some 300 questions of a
    /// formula of millions of variables, 0.2 s each). The model the solver is left with is the input.
    fn least(&mut self, assumptions: &mut Vec<Lit>) -> Result<(), Stop> {
        if self.loops.is_empty() && self.texts.is_empty() {
            return Ok(());
        }
        let mut numbers: Vec<Bits> = self.params.iter().map(|(_, _, bits)| bits.clone()).collect();
        let arrays: Vec<(Type, Bits, Vec<Bits>)> = self.arrays.iter().map(|(_, element, length, cells)| (element.clone(), length.clone(), cells.clone()))
            .chain(self.texts.iter().map(|(_, element, length, _)| (element.clone(), length.clone(), Vec::new()))).collect();
        let (mut asked, mut holds) = (0, true);
        let mut next = arrays.into_iter();
        // Half the time the run has left is the descent's: the violation is found already, and stands without it.
        let until = {
            let now = Instant::now();
            now + self.deadline.saturating_duration_since(now) / 2
        };
        loop {
            for bits in std::mem::take(&mut numbers) {
                // From the sign or the highest bit down; a bit the model has clear stays clear.
                let mut model: Vec<bool> = bits.iter().map(|&bit| self.b.value(bit)).collect();
                for k in (0..bits.len()).rev() {
                    let bit = bits[k];
                    if bit == TRUE || bit == FALSE {
                        continue;
                    }
                    if !model[k] {
                        assumptions.push(-bit);
                        continue;
                    }
                    if asked == LEAST_QUESTIONS {
                        assumptions.push(bit);
                        continue;
                    }
                    asked += 1;
                    assumptions.push(-bit);
                    let answer = if self.witness_budget.is_some() { Some(self.solve(assumptions)?) } else { self.solve_until(assumptions, until, None)? };
                    holds = answer == Some(true);
                    if holds {
                        model = bits.iter().map(|&bit| self.b.value(bit)).collect();
                    } else {
                        assumptions.pop();
                        assumptions.push(bit);
                    }
                    if answer.is_none() {
                        // Out of its time: every bit left stays as the last model has it.
                        asked = LEAST_QUESTIONS;
                    }
                }
                if !holds {
                    // The model the bits before were read from is the solver's again.
                    holds = self.solve(assumptions)?;
                    if !holds {
                        return Err(Stop::Budget("the solver changed its mind about a violating path".into()));
                    }
                }
            }
            let Some((element, length, cells)) = next.next() else { return Ok(()) };
            numbers.push(length.clone());
            if element == Type::Char {
                // Its units up to the length the model gives it, which is the least by now.
                let n = usize::try_from(self.b.eval(&length)).unwrap_or(0).min(cells.len());
                numbers.extend(cells[..n].iter().cloned());
            }
        }
    }

    /// The parameters' values in the solver's last model: an array's elements are its cells up to its length.
    fn input(&self) -> Input {
        let unsigned = |t: &Type, v: i64| match t {
            Type::Char => v & 0xFFFF,
            Type::Boolean => v & 1,
            _ => v,
        };
        let mut input = Input::default();
        for (slot, t, bits) in &self.params {
            let value = self.b.eval(bits);
            let text = match t {
                Type::Float => format!("bits:0x{:08x}", value as u32),
                Type::Double => format!("bits:0x{:016x}", value as u64),
                _ => unsigned(t, value).to_string(),
            };
            input.scalars.insert(*slot, text);
        }
        let contents = |own: u32| -> Option<Vec<String>> {
            if let Some(array) = self.object_arrays.iter().find(|a| a.slot == own) {
                return Some(array.witness(&self.b));
            }
            // A String[]'s cells, each as [`string_element`] spells it.
            if let Some((_, length, elements)) = self.string_arrays.iter().find(|(s, ..)| *s == own) {
                let n = usize::try_from(self.b.eval(length)).unwrap_or(0).min(elements.len());
                return Some(elements[..n].iter().map(|(null, units, cells)| {
                    let m = usize::try_from(self.b.eval(units)).unwrap_or(0).min(cells.len());
                    string_element((!self.b.value(*null)).then(|| cells[..m].iter().map(|c| (self.b.eval(c) & 0xFFFF) as u16).collect::<Vec<u16>>()).as_deref())
                }).collect());
            }
            if let Some((_, element, length, fill)) = self.texts.iter().find(|(s, ..)| *s == own) {
                let n = usize::try_from(self.b.eval(length)).unwrap_or(0).min(MOST_SHOWN);
                return Some(self.text_shown(fill, n).into_iter().map(|value| unsigned(element, value).to_string()).collect());
            }
            let (_, element, length, cells) = self.arrays.iter().find(|(s, ..)| *s == own)?;
            let n = usize::try_from(self.b.eval(length)).unwrap_or(0).min(cells.len());
            Some(cells[..n].iter().map(|c| unsigned(element, self.b.eval(c)).to_string()).collect())
        };
        // Which array each parameter holds (its own, unless it is a choice), and the first parameter to hold each.
        let mut first: BTreeMap<u32, u32> = BTreeMap::new();
        let mut slots: Vec<u32> = self.arrays.iter().map(|(s, ..)| *s).chain(self.texts.iter().map(|(s, ..)| *s)).chain(self.string_arrays.iter().map(|(s, ..)| *s))
            .chain(self.object_arrays.iter().map(|a| a.slot)).collect();
        slots.sort_unstable();
        for slot in &slots {
            let held = match self.choices.iter().find(|(s, _)| s == slot) {
                Some((_, options)) => options.iter().find(|(g, _)| self.b.value(*g)).and_then(|(_, s)| *s),
                None => Some(*slot),
            };
            match held {
                None => {
                    input.arrays.insert(*slot, None);
                }
                Some(own) => {
                    input.arrays.insert(*slot, contents(own));
                    match first.get(&own) {
                        Some(&earlier) => {
                            input.same.insert(*slot, earlier);
                        }
                        None => {
                            first.insert(own, *slot);
                        }
                    }
                }
            }
        }
        input
    }

    /// Asks the solver, which is given the time left until the deadline, and during the search for a smaller witness
    /// after a violation the work left in [`Engine::witness_budget`]. A model is only taken when it is a real one:
    /// while the solver's choice for a division left to it is not the real division of the operands it chose, the
    /// circuit of that division is built and the solver asked again, so a `true` means an execution exists and
    /// its model (the parameters' values, the sides of later branches) is one.
    fn solve(&mut self, assumptions: &[Lit]) -> Result<bool, Stop> {
        let deadline = self.deadline;
        let Some((_, work)) = self.witness_budget else {
            return self.solve_until(assumptions, deadline, None)?.ok_or_else(|| {
                Stop::Budget(self.b.stop_reason().unwrap_or_else(|| "the solver did not finish within the time limit".into()))
            });
        };
        let spent = || Stop::Budget("the search for a smaller witness spent its work".into());
        let left = work.checked_sub(self.b.work()).filter(|&w| w > 0).ok_or_else(spent)?;
        let answer = self.solve_until(assumptions, deadline, Some(left));
        self.b.set_work_limit(None);
        answer?.ok_or_else(spent)
    }

    /// Asks the solver about the other side of a branch, for as much work as all the solver calls so far did
    /// together, at least [`PROBE_CONFLICTS`] conflicts: `None` when it did not answer, and the side is left
    /// undecided rather than waited for, since an infeasible side can be as hard to refute as the whole proof (that
    /// a value is not a multiple of another, say) while the violation on the feasible side is found at once, as JBMC
    /// finds it without ever deciding the side. What is undecided is decided once the decided paths are done, with
    /// all the time left, so a proof loses at most the probes' work.
    ///
    /// The budget is the solver's conflicts, not its time, so that which side is left undecided, and with it the
    /// order of the paths, is the same on every machine and every run (VF-010). Only the run's deadline is the
    /// clock's. A solver with no conflict limit ([`sat::Sat::set_work_limit`]) gets a fixed one-second probe.
    /// Prior expensive probes must never double the next call's timeout.
    fn probe(&mut self, assumptions: &[Lit]) -> Result<Option<bool>, Stop> {
        // proof-01: where the whole probe had no answer, the check may have to start again another way.
        let answer = self.within(assumptions, self.b.work().max(PROBE_CONFLICTS))?;
        match answer.is_none().then(|| self.without_an_answer()).flatten() {
            Some(again) => Err(again),
            None => Ok(answer),
        }
    }

    /// Asks the solver for `work` conflicts at most, or for a second where it takes no conflict limit: `None` when it did
    /// not answer.
    ///
    /// What is hard to say of the numbers is often easy for the solver, and the other way round: each has a little before either has
    /// much.
    fn within(&mut self, assumptions: &[Lit], work: u64) -> Result<Option<bool>, Stop> {
        if !self.b.keeps_numbers() {
            return self.by_solver(assumptions, work);
        }
        for (steps, work) in [(linear::FIRST_STEPS, work.min(FIRST_CONFLICTS)), (linear::MOST_STEPS, work.saturating_sub(FIRST_CONFLICTS))] {
            if work > 0 {
                let said = self.by_numbers(assumptions, steps)?;
                let answer = if said.is_none() { self.by_solver(assumptions, work)? } else { said };
                if answer.is_some() {
                    return Ok(answer);
                }
            }
        }
        Ok(None)
    }

    /// What the numbers say that the assumptions speak of, where that is kept ([`linear`]). Of a model there is only a copy to be had
    /// ([`bits::Blaster::snapshot`]).
    fn by_numbers(&mut self, assumptions: &[Lit], steps: u32) -> Result<Option<bool>, Stop> {
        if !self.b.keeps_numbers() {
            return Ok(None);
        }
        if Instant::now() > self.deadline {
            return Err(Stop::Budget("the engine did not finish within the time limit".into()));
        }
        Ok(match self.b.by_numbers(assumptions, steps) {
            bits::ByNumbers::Refuted => Some(false),
            bits::ByNumbers::Holds => Some(true),
            bits::ByNumbers::Open(_) => None,
        })
    }

    /// The same, of the solver alone.
    fn by_solver(&mut self, assumptions: &[Lit], work: u64) -> Result<Option<bool>, Stop> {
        let answer = if self.b.set_work_limit(Some(work)) {
            let answer = self.solve_until(assumptions, self.deadline, Some(work));
            self.b.set_work_limit(None);
            answer?
        } else {
            let until = self.deadline.min(Instant::now() + Duration::from_secs(1));
            self.solve_until(assumptions, until, None)?
        };
        Ok(answer)
    }

    /// Asks the solver until it answers with a real model or no model, refining the operations a model gets wrong:
    /// `None` when it did not answer by `until`, or within `conflicts` conflicts over all its calls here (a call
    /// goes some way past its limit, as far on every run, before the solver looks at it).
    ///
    /// Where the solver has not answered after a little work ([`BEFORE_NUMBERS`]), what the literals say of numbers is looked at
    /// ([`linear`]), and once more after some ([`FIRST_CONFLICTS`]). It may answer that there is no model, or say what one may be: then
    /// the solver is asked for that one.
    fn solve_until(&mut self, assumptions: &[Lit], until: Instant, conflicts: Option<u64>) -> Result<Option<bool>, Stop> {
        if let Some(answer) = self.b.tried(assumptions) {
            return Ok(Some(answer));
        }
        let answer = self.asked_until(assumptions, until, conflicts);
        if conflicts.is_none() && self.b.keeps_numbers() {
            self.b.set_work_limit(None);
        }
        answer
    }

    fn asked_until(&mut self, assumptions: &[Lit], until: Instant, conflicts: Option<u64>) -> Result<Option<bool>, Stop> {
        let started = self.b.work();
        // The work after which the numbers are looked at, and how many steps they have then.
        let mut looks: &[(u64, u32)] = &[(BEFORE_NUMBERS, linear::FIRST_STEPS), (FIRST_CONFLICTS, linear::MOST_STEPS)];
        if !self.b.keeps_numbers() || conflicts.is_some() {
            looks = &[];
        }
        let mut fits: Vec<Lit> = Vec::new();
        loop {
            let now = Instant::now();
            if now > self.deadline {
                return Err(Stop::Budget("the engine did not finish within the time limit".into()));
            }
            if now > until {
                return Ok(None);
            }
            let mut limit = None;
            if let Some(conflicts) = conflicts {
                let spent = self.b.work() - started;
                if spent >= conflicts {
                    return Ok(None);
                }
                limit = Some(conflicts - spent);
            }
            let little = if fits.is_empty() { looks.first().map(|(work, _)| *work) } else { Some(BEFORE_NUMBERS) };
            if little.is_some() {
                limit = little;
            }
            if conflicts.is_some() || self.b.keeps_numbers() {
                self.b.set_work_limit(limit);
            }
            self.b.set_timeout((until - now).as_secs_f32());
            let answered = if fits.is_empty() { self.b.solve_with(assumptions) } else { self.b.solve_with(&[assumptions, &fits].concat()) };
            match answered {
                None | Some(false) if !fits.is_empty() => fits.clear(),
                None => {
                    if let Some(reason) = self.b.stop_reason() {
                        return Err(Stop::Budget(reason));
                    }
                    if let Some(((_, steps), rest)) = looks.split_first() {
                        looks = rest;
                        match self.b.by_numbers(assumptions, *steps) {
                            bits::ByNumbers::Refuted => return Ok(Some(false)),
                            // Some of who asks reads the solver's model.
                            bits::ByNumbers::Holds => fits = self.b.fitting(),
                            bits::ByNumbers::Open(lits) => fits = lits,
                        }
                    }
                    if little.is_some() || !fits.is_empty() {
                        continue;
                    }
                    return Ok(None);
                }
                Some(false) => return Ok(false).map(Some),
                // A model that gives one function of equal operands two values is ruled out by a lemma first, so a
                // proof that two versions compute one remainder differently builds no divider.
                // Only of the operations the assumptions depend on: any other decides nothing of them.
                Some(true) => {
                    let disagreeing = self.b.disagreeing(assumptions);
                    if !disagreeing.is_empty() {
                        disagreeing.into_iter().for_each(|(i, j)| self.b.agree(i, j));
                        continue;
                    }
                    let among = self.b.operations_under(assumptions);
                    match (self.b.inconsistent_pair(&among), self.b.wrong_operation(&among)) {
                        (None, None) => return Ok(Some(true)),
                        _ if self.b.mended(assumptions, &among) => return Ok(Some(true)),
                        (Some((i, j, swapped)), _) => self.b.add_congruence(i, j, swapped),
                        (None, Some(i)) => self.b.refine_operation(i),
                    }
                }
            }
        }
    }

    /// The next path to run: a decided one from `pending`; when there is none, the group waiting at the earliest
    /// join point, merged; when nothing waits, a deferred one the solver now decides with all the time left (an
    /// infeasible one is dropped). `None` when every path is done.
    fn next_path(&mut self) -> Result<Option<Path>, Stop> {
        loop {
            if let Some(path) = self.pending.pop() {
                if path.undecided {
                    self.deferred.push(path);
                    continue;
                }
                if !path.resumed {
                    self.paths += 1;
                }
                return Ok(Some(path));
            }
            if let Some(key) = self.waiting.keys().next().cloned() {
                let group = self.waiting.remove(&key).expect("a group");
                let mut merged = self.merge(group);
                let first = merged.pop().expect("a path");
                self.pending.extend(merged);
                return Ok(Some(first));
            }
            let Some(mut path) = self.deferred.pop() else {
                return Ok(None);
            };
            if self.solve(&path.cond)? {
                path.models = vec![self.b.snapshot()];
                path.undecided = false;
                self.paths += 1;
                return Ok(Some(path));
            }
        }
    }

    /// Merges the paths waiting at one join point into as few as have one shape ([`same_shape`]): each path
    /// absorbed into another makes every value they differ in a choice by the absorbed path's condition, and the
    /// condition of the merged path the disjunction of theirs. The paths through an `if` are one path after it,
    /// and the paths through a loop body one path at the header, so that a method of `n` independent branches is
    /// explored in `n` paths and not `2^n`. The merged path keeps the models of both, which take it; its
    /// condition is the common prefix of the two, then the literals both took after it, then one literal for
    /// either rest.
    fn merge(&mut self, mut group: Vec<Path>) -> Vec<Path> {
        // Paths that differ only in what they left behind are of one shape once that is gone: each loads the
        // literals any of them loaded (a literal's object is the same whenever it is first loaded), and keeps only
        // the objects its state still reaches, numbered in the order the state reaches them ([`collect`]).
        // Heaps of two shapes are merged only once the paths are many ([`Engine::eager`]), or before a loop's
        // invariant is looked for, where each path left alone is a whole search of its own.
        let heaps = self.eager() || group.iter().any(|p| p.due.is_some());
        if group.len() > 1 {
            let literals: std::collections::BTreeSet<Literal> = group.iter().flat_map(|p| p.literals.keys().cloned()).collect();
            for path in &mut group {
                for literal in &literals {
                    let class = match literal {
                        Literal::Str(_) => STRING,
                        Literal::Class(_) | Literal::PrimitiveClass(_) => "java/lang/Class",
                        Literal::Loader { .. } => "java/lang/ClassLoader",
                        Literal::Logger(_) => "java/util/logging/Logger",
                        Literal::Charset(_) => bytes::CHARSET,
                        Literal::Locale(_) => locale::LOCALE,
                        Literal::Level(_) => runtime::LEVEL,
                        Literal::Thread => "java/lang/Thread",
                        Literal::Runtime => runtime::RUNTIME,
                        Literal::EmptyMap => runtime::EMPTY_MAP,
                        Literal::CollectionsEmptyList => throwables::EMPTY_LIST,
                        Literal::CollectionsEmptySet => "java/util/Collections$EmptySet",
                        Literal::HashSetPresent => "java/lang/Object",
                        Literal::BasicBase64Decoder => "java/util/Base64$Decoder",
                        Literal::BasicBase64Encoder => "java/util/Base64$Encoder",
                        Literal::EmptySuppressedArray => throwables::THROWABLE_ARRAY,
                        Literal::ListEmptyStorage(_) => array_list::OBJECT_ARRAY,
                        Literal::JavaLangAccess(provider) => provider.as_str(),
                        Literal::RawMemory => byte_views::RAW,
                        Literal::AsciiBoxes => "[Ljava/lang/Character;",
                        Literal::LineSeparator => STRING,
                        Literal::IgnoringCase => strings::IGNORING_CASE,
                        Literal::Truth(_) => runtime::BOOLEAN,
                        Literal::CachedIntegral(class, _) => class,
                        Literal::SmallInteger(_) => runtime::BIG_INTEGER,
                        Literal::SmallMagnitude(_) => "[I",
                        Literal::SmallIntegers(_) => "[Ljava/math/BigInteger;",
                        Literal::Unsafe => "jdk/internal/misc/Unsafe",
                        Literal::LookupOf(_) => "java/lang/invoke/MethodHandles$Lookup",
                    };
                    self.literal(path, literal.clone(), class);
                }
                if heaps {
                    collect(path);
                }
            }
            self.write_defaults(&mut group);
            self.initialise_alike(&mut group);
            if self.b.has_positions() {
                group.sort_by_cached_key(|path| self.constants(path));
            }
        }
        let mut merged: Vec<Path> = Vec::new();
        for mut path in group {
            path.resumed = true;
            if let Some(into) = merged.iter_mut().find(|m| same_shape(m, &path)) {
                Self::absorb(&mut self.b, into, &path);
                self.merges += 1;
                continue;
            }
            // Heaps of two shapes: one heap of both's objects ([`align`]), each path's state in its numbering.
            let Some((into, places)) = merged.iter_mut().find_map(|m| if heaps { align(m, &path).map(|places| (m, places)) } else { None }) else {
                merged.push(path);
                continue;
            };
            renumber(&mut path, &|o| places[o]);
            let total = places.iter().map(|p| p + 1).max().unwrap_or(0).max(into.objects.len());
            let mut theirs: Vec<Option<Obj>> = vec![None; total];
            for (obj, &place) in std::mem::take(&mut path.objects).into_iter().zip(&places) {
                theirs[place] = Some(obj);
            }
            for obj in &theirs[into.objects.len()..] {
                into.objects.push(obj.clone().expect("an object of the other path at every new place"));
            }
            // An object only one path has is itself on both sides: nothing of it is chosen.
            path.objects = theirs.into_iter().zip(&into.objects).map(|(obj, own)| obj.unwrap_or_else(|| own.clone())).collect();
            Self::absorb(&mut self.b, into, &path);
            self.merges += 1;
        }
        merged
    }

    /// Whether what `object` has nothing of under `key` is Java's default: every write to it is among its fields, and
    /// the key is that of a field a class declares.
    fn holds_default(&self, object: &Obj, key: &str) -> bool {
        self.written_whole(object) && self.declares(&object.class, key)
    }

    /// Whether every write to `object` since it was made is among its fields: one this run made with `new`, of a class
    /// whose methods it runs. Of an input, an object the JDK returned or one that was there before, a missing field is
    /// a value not known.
    fn written_whole(&self, object: &Obj) -> bool {
        object.bytecode_new && !object.given && !object.before && !object.assumed && !object.unknown
            && (self.cp.is_application(&object.class) || self.cp.state_image_class(&object.class).is_some())
    }

    /// Whether `key` is that of a field which an object of `class` has and a class whose methods this run runs
    /// declares. What the engine keeps among the fields for itself is no such field. Where the binding of a
    /// `ThreadLocal`, the list of an exception's suppressed ones or an identity hash is missing, nothing has asked for
    /// it yet, and the first to ask gets `initialValue()`, an empty list or any number: never null or zero because it
    /// was missing.
    fn declares(&self, class: &str, key: &str) -> bool {
        self.declared(class, key).is_some()
    }

    /// The descriptor of the field `key` that an object of `class` has and a class whose methods this run runs declares.
    fn declared(&self, class: &str, key: &str) -> Option<String> {
        let mut above = Some(class.to_string());
        while let Some(c) = above {
            let run = if self.cp.is_application(&c) { self.cp.application(&c).ok().flatten() } else { self.cp.checker_class(&c) };
            if let Some(field) = run.and_then(|cf| cf.fields.iter().find(|f| !f.is_static() && self.cp.field_key(class, &c, &f.name) == key).map(|f| f.descriptor.clone())) {
                return Some(field);
            }
            above = self.cp.load(&c).ok().flatten().and_then(|loaded| loaded.class.super_class.clone());
        }
        None
    }

    /// Writes out, on each path of a join point, the default that a field holds there where another path wrote the
    /// same object's field and this one has not yet: the object is then of one shape on both, and stays one object.
    /// A counter no constructor sets is written first on the paths that count. What else is kept of an object is no
    /// field ([`Engine::declares`]), and the paths that differ in it keep two objects.
    fn write_defaults(&self, group: &mut [Path]) {
        let mut first: HashMap<u64, (usize, usize)> = HashMap::new();
        let mut uneven: BTreeMap<u64, BTreeMap<String, Val>> = BTreeMap::new();
        for (p, path) in group.iter().enumerate() {
            for (o, object) in path.objects.iter().enumerate() {
                let &mut (q, n) = first.entry(object.made).or_insert((p, o));
                if !object.fields.keys().eq(group[q].objects[n].fields.keys()) && self.written_whole(object) {
                    uneven.entry(object.made).or_default();
                }
            }
        }
        if uneven.is_empty() {
            return;
        }
        let mut declared: HashMap<(&str, &str), bool> = HashMap::new();
        for object in group.iter().flat_map(|path| &path.objects) {
            let Some(defaults) = uneven.get_mut(&object.made) else { continue };
            for (key, value) in &object.fields {
                if defaults.contains_key(key) || !*declared.entry((&object.class, key)).or_insert_with(|| self.declares(&object.class, key)) {
                    continue;
                }
                let default = match value {
                    Val::I(bits) => Val::I(self.b.constant(0, bits.len())),
                    Val::J(bits) => Val::J(self.b.constant(0, bits.len())),
                    Val::R(_) | Val::C(_) => Val::R(None),
                    Val::Unobserved(_) | Val::Handle(_) => continue,
                };
                defaults.insert(key.clone(), default);
            }
        }
        for object in group.iter_mut().flat_map(|path| &mut path.objects) {
            if !self.written_whole(object) {
                continue;
            }
            for (key, default) in uneven.get(&object.made).into_iter().flatten() {
                object.fields.entry(key.clone()).or_insert_with(|| default.clone());
            }
        }
    }

    /// Makes the paths of a join point alike in the classes whose initialization does nothing: a class with no
    /// `<clinit>` that one path has initialized is initialized on each other path whose state already holds what
    /// initializing it there would do, which is to initialize its superclass and the superinterfaces JVMS §5.5
    /// names, each of them initialized there already. Nothing a path can observe differs: the class has no
    /// initializer to run later, and the classes above it are in the state they would be in.
    fn initialise_alike(&mut self, group: &mut [Path]) {
        let done: std::collections::BTreeSet<String> = group.iter().flat_map(|p| p.classes.iter().filter(|(_, s)| matches!(s, ClassState::Done)).map(|(c, _)| c.clone())).collect();
        let mut quiet: Vec<(String, Rc<Vec<String>>)> = Vec::new();
        for class in done {
            if group.iter().all(|p| p.classes.contains_key(&class)) || self.cp.checker_class(&class).is_some_and(|cf| cf.method("<clinit>", "()V").is_some()) {
                continue;
            }
            let supers = match self.supers.get(&class) {
                Some(s) => s.clone(),
                None => {
                    let s = Rc::new(gaps::initialization_supers(self.cp, &class));
                    self.supers.insert(class.clone(), s.clone());
                    s
                }
            };
            quiet.push((class, supers));
        }
        for path in group.iter_mut() {
            // A class whose supers are among these too follows them: to a fixed point.
            loop {
                let before = path.classes.len();
                for (class, supers) in &quiet {
                    if !path.classes.contains_key(class) && supers.iter().all(|s| !self.cp.checker_statics(s) || matches!(path.classes.get(s), Some(ClassState::Done | ClassState::Assumed))) {
                        path.classes.insert(class.clone(), ClassState::Done);
                    }
                }
                if path.classes.len() == before {
                    break;
                }
            }
        }
    }

    fn absorb(b: &mut Blaster, into: &mut Path, other: &Path) {
        into.loose |= other.loose;
        into.unbound_platform_value = into.unbound_platform_value.or(other.unbound_platform_value);
        if into.summarized != other.summarized {
            into.summarized = Rc::new(into.summarized.intersection(&other.summarized).cloned().collect());
        }
        let conditions = into.cond.clone();
        let prefix = into.cond.iter().zip(&other.cond).take_while(|(x, y)| x == y).count();
        let common: Vec<Lit> = into.cond[prefix..].iter().copied().filter(|l| other.cond[prefix..].contains(l)).collect();
        let rest = |path: &Path| -> Vec<Lit> { path.cond[prefix..].iter().copied().filter(|l| !common.contains(l) && !path.decided.contains(l)).collect() };
        let (rest_into, rest_other) = (rest(into), rest(other));
        let takes_into = b.all(&rest_into);
        let takes_other = b.all(&rest_other);
        let either = b.or(takes_into, takes_other);
        into.cond.truncate(prefix);
        into.cond.extend(common);
        into.decided.retain(|l| other.decided.contains(l));
        // What is decided may follow from this one alone, and says nothing for leaving it out.
        let given: Vec<Lit> = into.cond.iter().copied().filter(|l| !into.decided.contains(l)).collect();
        if either != TRUE && !b.at_all(&given, either) {
            into.cond.push(either);
        }
        // The path that joins has the simpler condition of the two, which more is an equal word by.
        let takes_into = if b.has_positions() { -takes_other } else { takes_into };
        // The calls both paths made ([`ties::Call`]), made before they parted, so alike but for a String result's
        // number: each path numbers its objects as its state reaches them, and where the two name different
        // objects the merged record takes this path's where it is taken and the other's elsewhere.
        if !Rc::ptr_eq(&into.calls, &other.calls) {
            let theirs: BTreeMap<u64, &ties::Call> = other.calls.iter().map(|c| (c.id, c)).collect();
            let mut calls = Vec::with_capacity(into.calls.len());
            for c in into.calls.iter() {
                let Some(d) = theirs.get(&c.id) else { continue };
                let mut c = c.clone();
                c.result = match (&c.result, &d.result) {
                    (Some(x), Some(y)) => choose(b, takes_into, x, y),
                    _ => None,
                };
                calls.push(c);
            }
            into.calls = Rc::new(calls);
        }
        let mut ranges: Vec<(Bits, (i128, i128))> = Vec::new();
        let mut choose = |b: &mut Blaster, x: &mut Val, y: &Val| {
            let sum = match (&*x, y) {
                (Val::I(p), Val::I(q)) | (Val::J(p), Val::J(q)) if p != q => b.choice(takes_into, (p, &conditions), (q, &other.cond)),
                _ => None,
            };
            let value = match sum {
                Some((word, range)) => {
                    ranges.extend(range.map(|range| (word.clone(), range)));
                    Some(if matches!(x, Val::I(_)) { Val::I(word) } else { Val::J(word) })
                }
                None => choose(b, takes_into, x, y),
            };
            if let (Some(Val::I(v)), Val::I(p), Val::I(q)) | (Some(Val::J(v)), Val::J(p), Val::J(q)) = (&value, &*x, y) {
                b.chosen_from(v, p, q);
                hold(b, &conditions, "a word of two paths", &[v, p], |v| v[0] == v[1]);
                hold(b, &other.cond, "a word of two paths", &[v, q], |v| v[0] == v[1]);
            }
            if let Some(v) = value {
                *x = v;
            }
        };
        for (f, g) in into.frames.iter_mut().zip(&other.frames) {
            for (x, y) in f.locals.iter_mut().zip(&g.locals) {
                if let (Some(x), Some(y)) = (x, y) {
                    choose(b, x, y);
                }
            }
            for (x, y) in f.stack.iter_mut().zip(&g.stack) {
                choose(b, x, y);
            }
        }
        for (x, y) in into.statics.values_mut().zip(other.statics.values()) {
            choose(b, x, y);
        }
        for (o, q) in into.objects.iter_mut().zip(&other.objects) {
            // An object that was there before a summarized method was entered, on either path.
            o.given |= q.given;
            o.before |= q.before;
            o.bytecode_new &= q.bytecode_new;
            for (name, x) in o.fields.iter_mut() {
                choose(b, x, &q.fields[name]);
            }
            if o.same != q.same {
                // One guard per object it may be: this path's where it is taken, the other's elsewhere.
                let targets: std::collections::BTreeSet<usize> = o.same.iter().chain(&q.same).map(|(_, t)| *t).collect();
                let guard = |same: &[(Lit, usize)], t: usize| same.iter().find(|(_, u)| *u == t).map(|(g, _)| *g).unwrap_or(FALSE);
                let mut same: Vec<(Lit, usize)> = Vec::new();
                for t in targets {
                    let (mine, theirs) = (guard(&o.same, t), guard(&q.same, t));
                    let g = if mine == theirs { mine } else { b.ite(takes_into, mine, theirs) };
                    if g != FALSE {
                        same.push((g, t));
                    }
                }
                o.same = same;
            }
            // One content kept where both paths keep the same; else none ([`ties`]).
            if o.unknown != q.unknown || o.content != q.content {
                o.content = None;
            }
            if o.unknown || q.unknown {
                o.fill = match (o.filling(), q.filling()) {
                    (Some(x), Some(y)) => Some(fills::either(takes_into, &x, &y)),
                    _ => None,
                };
            }
            o.unknown |= q.unknown;
            let unknown = o.unknown;
            if let (Some(x), Some(y)) = (&mut o.array, &q.array) {
                if x.length != y.length {
                    x.length = b.ite_bits(takes_into, &x.length, &y.length);
                }
                // Cells that hold any values on either path hold any on both.
                if unknown {
                    continue;
                }
                // A text's cells past the other's are its own where it is taken, and nothing's elsewhere.
                let blank = b.constant(0, 16);
                while x.cells.len() < y.cells.len() {
                    x.cells.push(blank.clone());
                }
                for (i, c) in x.cells.iter_mut().enumerate() {
                    let d = y.cells.get(i).unwrap_or(&blank);
                    if c != d {
                        *c = b.ite_bits(takes_into, c, d);
                    }
                }
                for (c, d) in x.refs.iter_mut().zip(&y.refs) {
                    choose(b, c, d);
                }
            }
        }
        // What both paths leave a chosen word, the merged one does.
        for (word, range) in ranges {
            for l in b.ranged(&into.cond, &word, range) {
                into.cond.push(l);
                into.decided.push(l);
            }
        }
        // The paths may be at different iterations of a loop (one left an earlier loop sooner); the merged path
        // counts the fewer, so that the iterations the other has left are not counted twice, which would report
        // the loop as beyond the bound when no path is. A path needing more than the bound is still stopped, at
        // most as many iterations later as the counts differed: nothing is cut short, only reported later.
        for (f, g) in into.frames.iter_mut().zip(&other.frames) {
            f.symbolic_heads.extend(&g.symbolic_heads);
            f.extended_heads.extend(&g.extended_heads);
            f.back_edges.retain(|head, taken| {
                *taken = (*taken).min(g.back_edges.get(head).copied().unwrap_or(0));
                *taken > 0
            });
            // A state that stands for the one path's later ones stands for the merged path's where the other's come of it too.
            for (head, stood) in &mut f.stood {
                let theirs = g.stood.get(head);
                Rc::make_mut(stood).retain(|stands| theirs.is_some_and(|theirs| theirs.iter().any(|other| Rc::ptr_eq(stands, other))));
            }
            for (&head, &had) in &g.structures {
                let count = f.structures.entry(head).or_insert(0);
                *count = had.max(*count);
            }
        }
        into.models.extend(other.models.iter().take(MOST_MODELS.saturating_sub(into.models.len())).cloned());
    }

    /// Takes the branch on `c`: the path goes on with `c` and jumps to `then`, or with `¬c` and jumps to `else_`,
    /// or both, the twin for the else side joining `pending`. `None` if neither side is feasible.
    fn branch(&mut self, path: &mut Path, c: Lit, then: usize, else_: usize) -> Result<Option<End>, Stop> {
        match self.sides(path, c)? {
            Sides::Both { then_models, else_models } => {
                let mut twin = self.split(path, c, then_models, else_models, false);
                twin.frames.last_mut().expect("a frame").at = else_;
                self.pending.push(twin);
                path.frames.last_mut().expect("a frame").at = then;
            }
            Sides::Then => {
                path.cond.push(c);
                path.frames.last_mut().expect("a frame").at = then;
            }
            Sides::Else => {
                path.cond.push(-c);
                path.frames.last_mut().expect("a frame").at = else_;
            }
            Sides::Undecided { model_takes_then } => {
                let mut twin = self.split_undecided(path, c, model_takes_then);
                twin.frames.last_mut().expect("a frame").at = if model_takes_then { else_ } else { then };
                self.pending.push(twin);
                path.frames.last_mut().expect("a frame").at = if model_takes_then { then } else { else_ };
            }
        }
        Ok(None)
    }

    /// Splits the path on `c` where the then side throws `exception` and the else side pushes `value` and goes
    /// on: a division by zero, an overflow.
    fn branch_throw(&mut self, path: &mut Path, c: Lit, exception: &str, value: Val) -> Step {
        self.branch_throw_or(path, c, exception, move |engine, path| {
            engine.push(path, value);
            engine.advance(path);
        })
    }

    /// Splits the path on `c` where the then side throws `exception` and the else side does `go_on` (which moves
    /// past the instruction): an index out of bounds, a negative array size.
    /// Splits the path on `c`: where it holds, the path meets the gap `gap` (a call a model takes only part of the
    /// inputs of, which stays the JDK call it was on the rest) and ends there under strict, an object of the
    /// call's result type its value otherwise; where it doesn't, `go_on` runs. A side no input takes is not run.
    fn branch_gap_or(&mut self, path: &mut Path, c: Lit, gap: (GapKind, &str, &str, &str), go_on: impl FnOnce(&mut Self, &mut Path)) -> Step {
        let (kind, owner, name, descriptor) = gap;
        let met = |engine: &mut Self, path: &mut Path| -> Step {
            if let Some(end) = engine.meet(path, kind, owner, name, descriptor) {
                return Ok(Some(end));
            }
            match MethodDescriptor::parse(descriptor).map(|d| d.ret) {
                Ok(Type::Object(class)) => {
                    let r = engine.assumed(path, &class);
                    engine.push(path, Val::R(Some(r)));
                }
                Ok(Type::Void) => {}
                // A primitive the JDK computed has no approximation, as on any JDK call ([`JdkCall::Refused`]).
                _ => return unsupported(format!("{}.{name}{descriptor} beyond what the engine models of it", owner.replace('/', "."))),
            }
            engine.advance(path);
            Ok(None)
        };
        match self.sides(path, c)? {
            Sides::Both { then_models, else_models } => {
                let mut twin = self.split(path, c, then_models, else_models, false);
                go_on(self, &mut twin);
                self.pending.push(twin);
                met(self, path)
            }
            Sides::Then => {
                path.cond.push(c);
                met(self, path)
            }
            Sides::Else => {
                path.cond.push(-c);
                go_on(self, path);
                Ok(None)
            }
            Sides::Undecided { model_takes_then: true } => {
                let mut twin = self.split_undecided(path, c, true);
                go_on(self, &mut twin);
                self.pending.push(twin);
                met(self, path)
            }
            Sides::Undecided { model_takes_then: false } => {
                let twin = self.split_undecided(path, c, false);
                if let Some(twin) = self.settle(twin)? {
                    let mut continuing = std::mem::replace(path, twin);
                    go_on(self, &mut continuing);
                    self.pending.push(continuing);
                    return met(self, path);
                }
                go_on(self, path);
                Ok(None)
            }
        }
    }

    fn branch_throw_or(&mut self, path: &mut Path, c: Lit, exception: &str, go_on: impl FnOnce(&mut Self, &mut Path)) -> Step {
        self.branch_exception_or(path, c, exception, Self::raise, go_on)
    }

    fn branch_exception_or(&mut self, path: &mut Path, c: Lit, exception: &str,
                           throw: fn(&mut Self, &mut Path, &str) -> Step,
                           go_on: impl FnOnce(&mut Self, &mut Path)) -> Step {
        match self.sides(path, c)? {
            Sides::Both { then_models, else_models } => {
                let mut twin = self.split(path, c, then_models, else_models, false);
                go_on(self, &mut twin);
                self.pending.push(twin);
                throw(self, path, exception)
            }
            Sides::Then => {
                path.cond.push(c);
                throw(self, path, exception)
            }
            Sides::Else => {
                path.cond.push(-c);
                go_on(self, path);
                Ok(None)
            }
            Sides::Undecided { model_takes_then: true } => {
                let mut twin = self.split_undecided(path, c, true);
                go_on(self, &mut twin);
                self.pending.push(twin);
                throw(self, path, exception)
            }
            Sides::Undecided { model_takes_then: false } => {
                // The throwing side cannot wait undecided: whether the exception leaves the harness is judged as
                // it is thrown.
                let twin = self.split_undecided(path, c, false);
                if let Some(twin) = self.settle(twin)? {
                    let mut continuing = std::mem::replace(path, twin);
                    go_on(self, &mut continuing);
                    self.pending.push(continuing);
                    return throw(self, path, exception);
                }
                go_on(self, path);
                Ok(None)
            }
        }
    }

    /// `arraylength`, `newarray`, and a load or store at an index: the index must be below the length (an int
    /// compared unsigned, so that a negative one is out of bounds too), else `ArrayIndexOutOfBoundsException`;
    /// a new array's size must not be negative, and must be known to be within the bound, since a cell is made
    /// per index.
    fn array_insn(&mut self, path: &mut Path, insn: &Insn) -> Step {
        match insn {
            Insn::ArrayLength => {
                if let Some(step) = self.concrete_ref(path, 0) {
                    return step;
                }
                let o = match self.pop_array(path) {
                    Ok(o) => o,
                    Err(step) => return step,
                };
                let length = path.objects[o].array.as_ref().expect("an array").length.clone();
                self.push(path, Val::I(length));
                self.advance(path);
                Ok(None)
            }
            Insn::ArrayLoad(ArrayKind::Ref) => {
                if let Some(step) = self.concrete_ref(path, 1) {
                    return step;
                }
                let index = self.pop_int(path)?;
                let o = match self.pop_array(path) {
                    Ok(o) => o,
                    Err(step) => return step,
                };
                if self.there_before(path, o) {
                    self.reads(path, || "reads an array that was there before the call".into())?;
                }
                let array = path.objects[o].array.clone().expect("an array");
                if !holds_references(&array.element) {
                    return unsupported(format!("an aaload from a {}[]", array.element.java_name()));
                }
                let value = match self.b.constant_value(&index) {
                    Some(k) => {
                        let Some(value) = usize::try_from(k).ok().and_then(|k| array.refs.get(k).cloned()) else {
                            // No cell there: out of bounds whatever the length.
                            return self.raise(path, "java/lang/ArrayIndexOutOfBoundsException");
                        };
                        value
                    }
                    // At a computed index, the reference is the one of the cell the index names: a choice among the
                    // cells' references, each under `index == i` (and under its own guard, where the cell holds a
                    // choice). In bounds one of them holds, since the array's length is at most its cells.
                    None => {
                        let mut options = Vec::new();
                        for (i, cell) in array.refs.iter().enumerate() {
                            let k = self.b.constant(i as i64, 32);
                            let here = self.b.eq(&index, &k);
                            for (g, t) in cell.options().expect("a cell of references") {
                                options.push((self.b.and(here, g), t));
                            }
                        }
                        choice(&mut self.b, options)
                    }
                };
                let in_bounds = self.b.ult(&index, &array.length);
                self.branch_throw(path, -in_bounds, "java/lang/ArrayIndexOutOfBoundsException", value)
            }
            Insn::ArrayStore(ArrayKind::Ref) => {
                // A symbolic value is stored as it is, as `putfield` stores one, when every object it may be is of
                // the element type; otherwise the path is split per object, so that the one that isn't throws.
                if let Some(step) = self.concrete_ref(path, 2) {
                    return step;
                }
                let stack = &path.frames.last().expect("a frame").stack;
                if let [.., Val::R(array), Val::I(index), _] = &stack[..] {
                    let Some(o) = array else { return self.raise(path, "java/lang/NullPointerException"); };
                    if let Some(target) = path.objects[*o].array.as_ref() {
                        let fits = self.b.ult(index, &target.length);
                        // Keep the operands for the in-bounds branch, just as System.arraycopy does.
                        if fits != TRUE && !path.cond.contains(&fits) {
                            return self.branch_throw_or(path, -fits, "java/lang/ArrayIndexOutOfBoundsException", |_, valid| valid.resumed = true);
                        }
                    }
                }
                if !self.stores_without_check(path) {
                    if let Some(step) = self.concrete_ref(path, 0) {
                        return step;
                    }
                }
                if let Some(step) = self.concrete_index(path, 1) {
                    return step;
                }
                let value = self.pop(path)?;
                if value.options().is_none() {
                    return unsupported(format!("an aastore of {value:?}, not a reference"));
                }
                let index = self.pop_int(path)?;
                let o = match self.pop_array(path) {
                    Ok(o) => o,
                    Err(step) => return step,
                };
                let array = path.objects[o].array.as_ref().expect("an array");
                if !holds_references(&array.element) {
                    return unsupported(format!("an aastore into a {}[]", array.element.java_name()));
                }
                let Some(cell) = self.b.constant_value(&index).and_then(|k| usize::try_from(k).ok()).filter(|&k| k < array.refs.len()) else {
                    return self.raise(path, "java/lang/ArrayIndexOutOfBoundsException");
                };
                if let Val::R(Some(v)) = value {
                    if !path.objects[v].is_instance(self.cp, &class_of(&array.element)) {
                        if path.objects[v].assumed { return self.of_unknown_class(path, v, "an aastore component check"); }
                        return self.throw_class_only(path, "java/lang/ArrayStoreException");
                    }
                }
                self.keeps(path, Some(o), "stores into an array made before it was called")?;
                path.objects[o].array.as_mut().expect("an array").refs[cell] = value;
                self.advance(path);
                Ok(None)
            }
            Insn::ArrayLoad(kind) => {
                if let Some(step) = self.concrete_ref(path, 1) {
                    return step;
                }
                let index = self.pop_int(path)?;
                let o = match self.pop_array(path) {
                    Ok(o) => o,
                    Err(step) => return step,
                };
                if self.there_before(path, o) {
                    self.reads(path, || "reads an array that was there before the call".into())?;
                }
                let array = path.objects[o].array.as_ref().expect("an array");
                check_kind(*kind, &array.element)?;
                let (element, length) = (array.element.clone(), array.length.clone());
                let width = cell_width(&element);
                self.index_used(path, o, &index);
                let array = path.objects[o].array.as_ref().expect("an array");
                // Past a summarized loop a computed index into a large array is not followed ([`loops`]).
                let constant = self.b.constant_value(&index);
                let loose = path.objects[o].unknown || (path.loose && array.cells.len() > loops::LOOSE_CELLS && constant.is_none());
                let value = if loose {
                    self.loose_read(path, o, &index, width)
                } else if let Some(i) = constant {
                    let Some(cell) = usize::try_from(i).ok().and_then(|i| array.cells.get(i)) else {
                        return self.raise(path, "java/lang/ArrayIndexOutOfBoundsException");
                    };
                    cell.clone()
                } else {
                    self.b.select_cell(&array.cells, &index, width)
                };
                let value = self.b.extend_cell(&element, &value);
                let value = if element.slots() == 2 { Val::J(value) } else { Val::I(value) };
                let in_bounds = self.b.ult(&index, &length);
                self.branch_throw(path, -in_bounds, "java/lang/ArrayIndexOutOfBoundsException", value)
            }
            Insn::ArrayStore(kind) => {
                if let Some(step) = self.concrete_ref(path, 2) {
                    return step;
                }
                if let Some(Val::R(Some(o))) = path.frames.last().and_then(|f| f.stack.len().checked_sub(3).map(|i| f.stack[i].clone())) {
                    self.keeps(path, Some(o), "stores into an array made before it was called")?;
                }
                let value = match self.pop(path)? {
                    Val::I(b) | Val::J(b) => b,
                    Val::R(_) | Val::C(_) | Val::Unobserved(_) | Val::Handle(_) => return unsupported("arrays of references"),
                };
                let index = self.pop_int(path)?;
                let o = match self.pop_array(path) {
                    Ok(o) => o,
                    Err(step) => return step,
                };
                let array = path.objects[o].array.as_ref().expect("an array");
                check_kind(*kind, &array.element)?;
                let width = cell_width(&array.element);
                if value.len() < width {
                    return unsupported("a store of a narrower value into an array");
                }
                if !path.objects[o].unknown && self.b.constant_value(&index).is_some_and(|i| i < 0 || i as usize >= array.cells.len()) {
                    return self.raise(path, "java/lang/ArrayIndexOutOfBoundsException");
                }
                let stored = self.b.trunc(&value, width);
                let length = array.length.clone();
                self.index_used(path, o, &index);
                let in_bounds = self.b.ult(&index, &length);
                self.branch_throw_or(path, -in_bounds, "java/lang/ArrayIndexOutOfBoundsException", move |engine, path| {
                    // Past a summarized loop a write at a computed index into a large array may be any cell's:
                    // the cells hold any values from here on ([`loops`]).
                    let cells = path.objects[o].array.as_ref().expect("an array").cells.len();
                    let loose = path.loose && cells > loops::LOOSE_CELLS && engine.b.constant_value(&index).is_none();
                    if loose || path.objects[o].unknown {
                        // What the cells hold is named by what it was and this write ([`ties`]).
                        let before = engine.content(path, o);
                        path.objects[o].content = engine.written(before, &index, &stored);
                        path.objects[o].fill = path.objects[o].fill.as_ref().map(|fill| fills::stored(fill, &index, &stored));
                        path.objects[o].unknown = true;
                        engine.advance(path);
                        return;
                    }
                    let cells = &mut path.objects[o].array.as_mut().expect("an array").cells;
                    if let Some(i) = engine.b.constant_value(&index) {
                        // This branch is reached only for an in-bounds index.
                        cells[i as usize] = stored;
                    } else {
                        for (i, cell) in cells.iter_mut().enumerate() {
                            let here = engine.b.constant(i as i64, 32);
                            let is = engine.b.eq(&index, &here);
                            *cell = engine.b.ite_bits(is, &stored, cell);
                        }
                    }
                    engine.advance(path);
                })
            }
            Insn::NewArray(kind) => {
                let element = match kind {
                    ArrayKind::Int => Type::Int,
                    ArrayKind::Long => Type::Long,
                    ArrayKind::Boolean => Type::Boolean,
                    ArrayKind::Byte => Type::Byte,
                    ArrayKind::Char => Type::Char,
                    ArrayKind::Short => Type::Short,
                    ArrayKind::Float => Type::Float,
                    ArrayKind::Double => Type::Double,
                    ArrayKind::Ref => return unsupported("arrays of references"),
                };
                let count = self.pop_int(path)?;
                let Some(cells) = self.number_cells(path, &count)? else { return self.new_large_array(path, element, count) };
                let negative = self.b.negative(&count);
                let width = cell_width(&element);
                self.branch_throw_or(path, negative, "java/lang/NegativeArraySizeException", move |engine, path| {
                    let zero = engine.b.constant(0, width);
                    let class = Type::Array(Box::new(element.clone())).descriptor();
                    path.objects.push(Obj { array: Some(Array { element, length: count, cells: vec![zero; cells], refs: Vec::new() }), ..Obj::new(&class) });
                    let o = path.objects.len() - 1;
                    engine.push(path, Val::R(Some(o)));
                    engine.advance(path);
                })
            }
            // Every cell null; the element class is not initialized (JVMS §6.5 anewarray).
            Insn::ANewArray(index) => {
                let frame = path.frames.last().expect("a frame");
                let name = frame.class.pool.class_name(*index).map_err(|e| Stop::Unsupported(e.to_string()))?.to_string();
                let element = if name.starts_with('[') { Type::parse(&name).map_err(|e| Stop::Unsupported(e.to_string()))? } else { Type::Object(name) };
                let count = self.pop_int(path)?;
                self.new_reference_array(path, element, count)
            }
            Insn::MultiANewArray(index, rank) => {
                let frame = path.frames.last().expect("a frame");
                let name = frame.class.pool.class_name(*index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                let ty = Type::parse(name).map_err(|e| Stop::Unsupported(e.to_string()))?;
                let mut element = &ty;
                if *rank == 0 { return unsupported("multianewarray without a dimension"); }
                let mut sizes = Vec::new();
                let mut negative = FALSE;
                for _ in 0..*rank {
                    let Type::Array(inner) = element else { return unsupported("multianewarray rank exceeds its descriptor") };
                    element = inner;
                    let size = self.pop_int(path)?;
                    let sign = self.b.negative(&size);
                    negative = self.b.or(negative, sign);
                    sizes.push(size);
                }
                if negative == TRUE { return self.raise(path, "java/lang/NegativeArraySizeException"); }
                let mut shape = Vec::new();
                let (mut arrays, mut total) = (1usize, 0usize);
                for size in sizes.into_iter().rev() {
                    let capacity = if arrays == 0 { 0 } else { self.new_array_cells(path, &size)? };
                    arrays = arrays.saturating_mul(capacity);
                    total = total.saturating_add(arrays);
                    if total > 1 << 16 { return unsupported("a multidimensional allocation exceeding 65536 bounded cells"); }
                    shape.push((size, capacity));
                }
                self.branch_throw_or(path, negative, "java/lang/NegativeArraySizeException", move |engine, path| {
                    let object = engine.make_rectangular_array(path, &ty, &shape);
                    engine.push(path, Val::R(Some(object)));
                    engine.advance(path);
                })
            }
            _ => unreachable!("array instruction"),
        }
    }

    fn make_rectangular_array(&mut self, path: &mut Path, ty: &Type, shape: &[(Bits, usize)]) -> usize {
        let Type::Array(element) = ty else { unreachable!("validated array rank") };
        let (length, capacity) = &shape[0];
        let mut array = Array { element: (**element).clone(), length: length.clone(), cells: Vec::new(), refs: Vec::new() };
        if shape.len() > 1 {
            array.refs = (0..*capacity).map(|_| Val::R(Some(self.make_rectangular_array(path, element, &shape[1..])))).collect();
        } else if holds_references(element) {
            array.refs = vec![Val::R(None); *capacity];
        } else {
            array.cells = vec![self.b.constant(0, cell_width(element)); *capacity];
        }
        let object = path.objects.len();
        path.objects.push(Obj { array: Some(array), ..Obj::new(&ty.descriptor()) });
        object
    }

    fn new_reference_array(&mut self, path: &mut Path, element: Type, count: Bits) -> Step {
        let cells = self.new_array_cells(path, &count)?;
        let negative = self.b.negative(&count);
        self.branch_throw_or(path, negative, "java/lang/NegativeArraySizeException", move |engine, path| {
            let class = Type::Array(Box::new(element.clone())).descriptor();
            path.objects.push(Obj { array: Some(Array { element, length: count, cells: Vec::new(), refs: vec![Val::R(None); cells] }), ..Obj::new(&class) });
            let o = path.objects.len() - 1;
            engine.push(path, Val::R(Some(o)));
            engine.advance(path);
        })
    }

    /// Split at the parameter bound unless one path already covers every length.
    /// On the large side, keep the length and track writes over the initial zeros
    /// with [`fills`]. A pair of versions keeps only the length. In either case
    /// assume enough memory up to [`crate::interp::LONGEST_ARRAY`].
    fn new_large_array(&mut self, path: &mut Path, element: Type, count: Bits) -> Step {
        let class = Type::Array(Box::new(element)).descriptor();
        self.push(path, Val::I(count.clone()));
        if self.any_length {
            return self.of_any_size(path, &count, &class, Self::make_large_array);
        }
        let most = self.b.constant(i64::from(self.max_array_length), 32);
        let large = self.b.slt(&most, &count);
        self.branch_exception_or(path, large, &class, Self::make_large_array, |_, path| path.resumed = true)
    }

    /// Makes an array of `count` elements, or throws where that is negative. The operands are on the stack.
    fn of_any_size(&mut self, path: &mut Path, count: &Bits, class: &str, make: fn(&mut Self, &mut Path, &str) -> Step) -> Step {
        let negative = self.b.negative(count);
        if negative != FALSE && !path.cond.contains(&-negative) {
            return self.branch_throw_or(path, negative, "java/lang/NegativeArraySizeException", |_, path| path.resumed = true);
        }
        make(self, path, class)
    }

    /// A large `Arrays.copyOf` keeps the shorter prefix over zeros when the source is tracked.
    fn new_large_copy(&mut self, path: &mut Path, original: usize, length: &Bits, held: usize) -> Step {
        let class = path.objects[original].class.clone();
        let make: fn(&mut Self, &mut Path, &str) -> Step = |engine, path, class| {
            let length = engine.pop_int(path)?;
            let Val::R(Some(original)) = engine.pop(path)? else { unreachable!("pushed above") };
            let fill = path.objects[original].filling().map(|source| {
                let (zero, had) = (engine.b.constant(0, 32), path.objects[original].array.as_ref().expect("an array").length.clone());
                let shorter = engine.b.slt(&length, &had);
                let n = engine.b.ite_bits(shorter, &length, &had);
                fills::copied(&fills::zeros(), &zero, &n, &source, &zero)
            });
            engine.push(path, Val::I(length));
            engine.make_large_array_of(path, class, fill)
        };
        // The call runs again on the side within the bound, its arguments back on the stack.
        self.push(path, Val::R(Some(original)));
        self.push(path, Val::I(length.clone()));
        if self.any_length {
            return self.of_any_size(path, length, &class, make);
        }
        let most = self.b.constant((held as i64 + 1).max(i64::from(self.max_array_length)), 32);
        let large = self.b.slt(&most, length);
        self.branch_exception_or(path, large, &class, make, |_, path| path.resumed = true)
    }

    /// `Arrays.copyOf` of an array of which the engine has no cells: the copy has them where its length is within the bound.
    fn copy_of_large(&mut self, path: &mut Path, original: usize, length: &Bits) -> Step {
        let Some(cells) = self.number_cells(path, length)? else { return self.new_large_copy(path, original, length, 0) };
        let (element, had) = { let a = path.objects[original].array.as_ref().expect("an array"); (a.element.clone(), a.length.clone()) };
        let (fill, width) = (path.objects[original].filling().expect("its caller asked"), cell_width(&element));
        let zero = self.b.constant(0, width);
        let copied = (0..cells).map(|i| {
            let here = self.b.constant(i as i64, 32);
            let inside = self.b.slt(&here, &had);
            let value = self.filled_at(path, &fill, &here, width);
            self.b.ite_bits(inside, &value, &zero)
        }).collect();
        let (negative, length, class) = (self.b.negative(length), length.clone(), path.objects[original].class.clone());
        self.branch_throw_or(path, negative, "java/lang/NegativeArraySizeException", move |engine, path| {
            path.objects.push(Obj { array: Some(Array { element, length, cells: copied, refs: Vec::new() }), ..Obj::new(&class) });
            let o = path.objects.len() - 1;
            engine.push(path, Val::R(Some(o)));
            engine.advance(path);
        })
    }

    /// The array of the length on the stack, or the error of a length that no JVM gives an array.
    fn make_large_array(&mut self, path: &mut Path, class: &str) -> Step {
        self.make_large_array_of(path, class, Some(fills::zeros()))
    }

    fn make_large_array_of(&mut self, path: &mut Path, class: &str, fill: Option<fills::Fill>) -> Step {
        let length = self.pop_int(path)?;
        let refused = self.b.slt(&self.b.constant(i64::from(crate::interp::LONGEST_ARRAY), 32), &length);
        let class = class.to_string();
        self.branch_exception_or(path, refused, "java/lang/OutOfMemoryError", Self::throw_class_only, move |engine, path| engine.hold_large_array(path, &class, length, fill))
    }

    fn hold_large_array(&mut self, path: &mut Path, class: &str, length: Bits, fill: Option<fills::Fill>) {
        let Ok(Type::Array(element)) = Type::parse(class) else { unreachable!("an array's class") };
        let top = path.frames.last().expect("a frame");
        self.large_arrays.insert(format!("{}.{}", top.class.name.replace('/', "."), top.method));
        self.assumed.insert("the JVM has the memory for every array of up to 2147483645 elements that is asked for".into());
        path.loose = true;
        path.objects.push(Obj { array: Some(Array { element: *element, length, cells: Vec::new(), refs: Vec::new() }), unknown: true, fill: fill.filter(|_| self.previous.is_none()), ..Obj::new(class) });
        self.push(path, Val::R(Some(path.objects.len() - 1)));
        self.advance(path);
    }

    /// [`Engine::array_cells`], for an array the engine makes every cell of.
    fn new_array_cells(&mut self, path: &Path, count: &Bits) -> Result<usize, Stop> {
        self.array_cells(path, count)?.ok_or_else(|| {
            let top = path.frames.last().expect("a frame");
            let size = self.b.constant_value(count).map_or("computed size".into(), |n| format!("{n} elements"));
            Stop::Unsupported(format!("an array of {size} beyond the checked local allocation limit (in {}.{})", top.class.name.replace('/', "."), top.method))
        })
    }

    /// [`Engine::array_cells`], for an array of numbers, which can do without ([`fills`]). Where the caller's arrays may have any
    /// length, one of a computed length does so as soon as it may be longer than the bound: each cell copied from such an array
    /// would be one more place of it to compare with every other.
    fn number_cells(&mut self, path: &Path, count: &Bits) -> Result<Option<usize>, Stop> {
        if !self.any_length || self.b.constant_value(count).is_some() {
            return self.array_cells(path, count);
        }
        let mut longer = path.cond.clone();
        longer.push(self.b.slt(&self.b.constant(i64::from(self.max_array_length), 32), count));
        Ok(if self.solve(&longer)? { None } else { Some(self.max_array_length as usize) })
    }

    /// How many cells a new array of `count` elements has: its size when that is a constant (none when it is
    /// negative, which throws), and otherwise the bound, once the solver shows the size is within it on the path;
    /// or the cells of the largest array the path holds. For a larger local allocation, find its maximum
    /// by SAT under the actual path condition, up to the same ceiling as a constant allocation: `None` past that.
    fn array_cells(&mut self, path: &Path, count: &Bits) -> Result<Option<usize>, Stop> {
        Ok(Some(match self.b.constant_value(count) {
            Some(n) if n < 0 => 0,
            Some(n) if n <= 1 << 16 => n as usize,
            Some(_) => return Ok(None),
            None => {
                // A computed size: within the bound, as a copy of a parameter is; within one more, as a table over
                // the positions of a bounded String is (`new boolean[s.length() + 1]`) and the parts a String splits
                // into are; within the path's largest array; or beyond the engine.
                let bound = self.max_array_length as usize;
                let largest = path.objects.iter().filter_map(|o| o.as_array()).map(|a| a.cells.len().max(a.refs.len())).max().unwrap_or(0);
                let mut within = None;
                for cells in [Some(bound), Some(bound + 1), Some(largest).filter(|l| *l > bound + 1)].into_iter().flatten() {
                    if within.is_some() {
                        break;
                    }
                    let most = self.b.constant(cells as i64, 32);
                    let beyond = self.b.slt(&most, count);
                    let mut assumptions = path.cond.clone();
                    assumptions.push(beyond);
                    if !self.solve(&assumptions)? {
                        within = Some(cells);
                    }
                }
                match within {
                    Some(cells) => cells,
                    None => {
                        // An internally allocated buffer can exceed the input length (for example
                        // source.length() + 32). Prove its capacity from the original path without
                        // restricting an input or allocating the whole implementation ceiling.
                        let mut low = (bound + 1).max(largest);
                        let mut high = 1usize << 16;
                        let exceeds = |engine: &mut Self, size: usize| {
                            let test = engine.b.slt(&engine.b.constant(size as i64, 32), count);
                            let mut conditions = path.cond.clone();
                            conditions.push(test);
                            engine.solve(&conditions)
                        };
                        if low >= high || exceeds(self, high)? {
                            return Ok(None);
                        }
                        while high - low > 1 {
                            let mid = low + (high - low)/2;
                            if exceeds(self, mid)? { low = mid } else { high = mid }
                        }
                        high
                    }
                }
            }
        }))
    }

    /// Makes the index of an `aastore` (`depth` 1, under the value) a constant, when it is not one and the array
    /// below it is an array: which cell is written is not a choice among bits, as an int is, so the path is split
    /// on `index == i` for each cell `i` in turn, as a switch is. (An `aaload` at such an index reads a choice
    /// among the cells and splits nothing.) Each side that takes a cell
    /// runs the instruction again with `i` in place of the index, and the path on which the index is none of
    /// them throws `ArrayIndexOutOfBoundsException`, since the array's length is at most its cells. `None` when
    /// there is nothing to split, and the instruction goes on (or throws, on a null array).
    fn concrete_index(&mut self, path: &mut Path, depth: usize) -> Option<Step> {
        let stack = &path.frames.last().expect("a frame").stack;
        let n = stack.len();
        if n < depth + 2 {
            return None;
        }
        let at = n - 1 - depth;
        let (Val::I(index), Val::R(Some(o))) = (&stack[at], &stack[at - 1]) else { return None };
        if self.b.constant_value(index).is_some() {
            return None;
        }
        let array = path.objects[*o].array.as_ref().filter(|a| holds_references(&a.element))?;
        let cells = array.refs.len();
        let index = index.clone();
        Some(self.split_index(path, index, at, cells))
    }

    /// [`Engine::concrete_index`]'s split. A path that runs the instruction again does so rather than wait at it,
    /// as one taken from a join point does (`Path::resumed`): merged with the others there, its constant would
    /// be a choice again.
    fn split_index(&mut self, path: &mut Path, index: Bits, at: usize, cells: usize) -> Step {
        let fix = |path: &mut Path, k: &Bits| {
            path.frames.last_mut().expect("a frame").stack[at] = Val::I(k.clone());
            path.resumed = true;
        };
        for i in 0..cells {
            let k = self.b.constant(i as i64, 32);
            let c = self.b.eq(&index, &k);
            match self.sides(path, c)? {
                Sides::Both { then_models, else_models } => {
                    let mut twin = self.split(path, c, then_models, else_models, true);
                    fix(&mut twin, &k);
                    // Counted here, since it does not come back from `next_path` as a new path.
                    self.paths += 1;
                    self.pending.push(twin);
                }
                Sides::Then => {
                    path.cond.push(c);
                    fix(path, &k);
                    return Ok(None);
                }
                Sides::Else => path.cond.push(-c),
                Sides::Undecided { model_takes_then: true } => {
                    // The twin takes the other cells: it runs the instruction again, this cell decided against.
                    let mut twin = self.split_undecided(path, c, true);
                    twin.resumed = true;
                    self.pending.push(twin);
                    fix(path, &k);
                    return Ok(None);
                }
                Sides::Undecided { model_takes_then: false } => {
                    let mut twin = self.split_undecided(path, c, false);
                    fix(&mut twin, &k);
                    self.pending.push(twin);
                }
            }
        }
        self.raise(path, "java/lang/ArrayIndexOutOfBoundsException")
    }

    /// Whether an `aastore`'s value, on top of the stack, is a symbolic reference every object of which is of the
    /// element type of the array below it (a known one): stored as it is, it can't throw `ArrayStoreException`.
    fn stores_without_check(&self, path: &Path) -> bool {
        let stack = &path.frames.last().expect("a frame").stack;
        let n = stack.len();
        let (Some(Val::C(choice)), Some(Val::R(Some(o)))) = (stack.last(), n.checked_sub(3).map(|i| &stack[i])) else { return false };
        let Some(array) = path.objects[*o].as_array().filter(|a| holds_references(&a.element)) else { return false };
        let element = class_of(&array.element);
        choice.0.iter().all(|(_, t)| t.is_none_or(|v| path.objects[v].is_instance(self.cp, &element)))
    }

    /// Splits the path per option of the symbolic reference `depth` values below the top of the stack, if it is one
    /// ([`Choice`]): the instruction, which needs to know the object, runs again on each part with the reference
    /// known, as [`Engine::concrete_index`] makes an index known. `None` when it is known already.
    fn concrete_ref(&mut self, path: &mut Path, depth: usize) -> Option<Step> {
        let stack = &path.frames.last().expect("a frame").stack;
        let at = stack.len().checked_sub(depth + 1)?;
        let Val::C(choice) = &stack[at] else { return None };
        let choice = choice.clone();
        Some(self.split_choice(path, &choice))
    }

    /// Splits the path per option of `choice`, every option but the last asked of the solver, the last taking what
    /// is left; on each part, every copy of the choice in the path's state is the option's target.
    fn split_choice(&mut self, path: &mut Path, choice: &Rc<Choice>) -> Step {
        let fix = |path: &mut Path, target: Option<usize>| {
            substitute(path, choice, target);
            path.resumed = true;
        };
        let (last, rest) = choice.0.split_last().expect("a choice has options");
        for &(c, target) in rest {
            match self.sides(path, c)? {
                Sides::Both { then_models, else_models } => {
                    let mut twin = self.split(path, c, then_models, else_models, true);
                    fix(&mut twin, target);
                    self.paths += 1;
                    self.pending.push(twin);
                }
                Sides::Then => {
                    path.cond.push(c);
                    fix(path, target);
                    return Ok(None);
                }
                Sides::Else => path.cond.push(-c),
                Sides::Undecided { model_takes_then: true } => {
                    // The twin takes the other options: it runs the instruction again, this one decided against.
                    let mut twin = self.split_undecided(path, c, true);
                    twin.resumed = true;
                    self.pending.push(twin);
                    fix(path, target);
                    return Ok(None);
                }
                Sides::Undecided { model_takes_then: false } => {
                    let mut twin = self.split_undecided(path, c, false);
                    fix(&mut twin, target);
                    self.pending.push(twin);
                }
            }
        }
        // Every other option excluded: the last one's guard holds under the path's condition.
        if !path.cond.contains(&last.0) {
            path.cond.push(last.0);
        }
        fix(path, last.1);
        Ok(None)
    }

    /// Whether the reference is null, as a literal: a formula over a [`Choice`]'s guards.
    fn null_lit(&mut self, v: &Val) -> Result<Lit, Stop> {
        let Some(options) = v.options() else { return unsupported(format!("expected a reference on the stack, found {v:?}")) };
        let guards: Vec<Lit> = options.iter().filter(|(_, t)| t.is_none()).map(|(g, _)| *g).collect();
        Ok(self.any(&guards))
    }

    /// A reference's options as the objects they are: an object that is another under a guard ([`Obj::same`]) is
    /// that one there, and itself elsewhere.
    fn identities(&mut self, path: &Path, options: &[(Lit, Option<usize>)]) -> Vec<(Lit, Option<usize>)> {
        let mut out = Vec::new();
        for &(g, t) in options {
            let same = match t {
                Some(o) if !path.objects[o].same.is_empty() => path.objects[o].same.clone(),
                _ => {
                    out.push((g, t));
                    continue;
                }
            };
            let mut itself = g;
            for (h, other) in same {
                let there = self.b.and(g, h);
                itself = self.b.and(itself, -h);
                out.extend(self.identities(path, &[(there, Some(other))]));
            }
            out.push((itself, t));
        }
        out
    }

    /// Whether two references are the same object (or both null), as a literal: some pair of their options with
    /// one target, both guards holding.
    fn same_lit(&mut self, path: &Path, x: &Val, y: &Val) -> Result<Lit, Stop> {
        let (Some(xs), Some(ys)) = (x.options(), y.options()) else { return unsupported(format!("expected two references on the stack, found {x:?} and {y:?}")) };
        // One reference is itself, whatever it may be: two options of one choice never hold together.
        let one = xs == ys;
        // Each option as the object it is ([`Obj::same`]): itself, or another under a guard.
        let xs = self.identities(path, &xs);
        let ys = self.identities(path, &ys);
        let mut pairs = Vec::new();
        for (g, t) in &xs {
            for (h, u) in &ys {
                if let (Some(t), Some(u)) = (t, u) {
                    // Which object a String a call taken as one function returned is, is not computed ([`ties`]):
                    // two calls on equal inputs may return one object or two, and a literal is one object. A
                    // later call on equal inputs holds the earlier one's very value, so not even one reference
                    // compared with itself is known to be one object.
                    let opaque = |o: usize| path.objects[o].limit.as_deref() == Some(ties::ONE_FUNCTION_RESULT);
                    if (opaque(*t) || opaque(*u)) && self.b.and(*g, *h) != FALSE {
                        return unsupported("a comparison by reference (==) of a String a call taken as one function of both versions returned (lib/src/bmc/ties.rs): which object it is, is not computed");
                    }
                }
                if t == u {
                    pairs.push(self.b.and(*g, *h));
                } else if let (Some(t), Some(u)) = (t, u) {
                    if !one && path.objects[*t].class == STRING && path.objects[*u].class == STRING
                        && [t, u].into_iter().any(|o| path.objects[*o].limit.as_deref() == Some(strings::TRIM_IDENTITY)) {
                        let a = path.objects[*t].content();
                        let b = path.objects[*u].content();
                        let guards = self.b.and(*g, *h);
                        if guards != FALSE {
                            let (Some(a), Some(b)) = (a, b) else { return unsupported(strings::TRIM_IDENTITY) };
                            let lengths = self.b.eq(&a.length, &b.length);
                            let units = self.units_agree(a, b, &a.length);
                            let equal_contents = self.b.all(&[guards, lengths, units]);
                            if equal_contents != FALSE {
                                let mut possible = path.cond.clone();
                                possible.push(equal_contents);
                                if self.solve(&possible)? { return unsupported(strings::TRIM_IDENTITY); }
                            }
                        }
                    }
                    if !one && path.objects[*t].class == STRING && path.objects[*u].class == STRING
                        && [t, u].into_iter().any(|o| path.objects[*o].limit.as_deref() == Some(runtime::LINE_SEPARATOR))
                        && self.b.and(*g, *h) != FALSE { return unsupported(runtime::LINE_SEPARATOR); }
                    // Whether two Locales are one object is the JDK's cache's to say ([`locale`]).
                    if !one && Self::is_known_locale(path, *t) && Self::is_known_locale(path, *u) && self.b.and(*g, *h) != FALSE {
                        return unsupported("a comparison of two Locale objects by reference: whether Locale.forLanguageTag returns one of Locale's constants, or the object an earlier call returned, is the JDK's cache's to say");
                    }
                }
            }
        }
        Ok(self.any(&pairs))
    }

    /// The disjunction of `lits`, `FALSE` when there are none.
    fn any(&mut self, lits: &[Lit]) -> Lit {
        let mut c = FALSE;
        for &l in lits {
            c = self.b.or(c, l);
        }
        c
    }

    /// `getfield` through a symbolic reference: the field of each object it may be, chosen among by the guards, and
    /// `NullPointerException` where it is null.
    fn get_field(&mut self, path: &mut Path, choice: &Choice, owner: &str, name: &str, descriptor: &str) -> Step {
        let mut values: Vec<(Lit, Val)> = Vec::new();
        let mut null = Vec::new();
        for &(g, t) in &choice.0 {
            match t {
                None => null.push(g),
                Some(o) => {
                    self.reads_field(path, o, owner, name, descriptor)?;
                    let key = self.field_key(path, o, owner, name, descriptor)?;
                    let v = match path.objects[o].fields.get(&key) {
                        Some(v) => v.clone(),
                        None => self.default_value(descriptor)?,
                    };
                    values.push((g, v));
                }
            }
        }
        // Where no object is the target the reference is null, which throws; there the value is any of them.
        let (_, mut value) = values.pop().expect("a choice has an object or two options");
        while let Some((g, v)) = values.pop() {
            value = self.choose_on(path, g, &v, &value).ok_or_else(|| Stop::Unsupported(format!("fields {name} of different kinds")))?;
        }
        let null = self.any(&null);
        self.branch_throw(path, null, "java/lang/NullPointerException", value)
    }

    /// Refuses, inside a summarized method, a `getfield` of a field that is not final on an object that was there
    /// before the call ([`Engine::reads`]). Inside the method proved as an effect contract
    /// ([`Engine::in_closed_frame`]) a final one is refused too: the proof made the receiver and the object arguments
    /// with their constructors in the harness's fresh state, and a caller's were made in the caller's, so a final
    /// field holds what its constructor made of a state the proof never had.
    fn reads_field(&self, path: &Path, o: usize, owner: &str, name: &str, descriptor: &str) -> Result<(), Stop> {
        if path.objects[o].fields.contains_key(reference_queues::FRESH_QUEUE) && matches!(name, "head" | "queueLength")
            && self.cp.resolve_field(owner, name, descriptor).as_deref() == Some("java/lang/ref/ReferenceQueue") {
            return unsupported("the asynchronous internal state of a reference queue");
        }
        if path.objects[o].fields.contains_key(runtime::REGISTERED_QUEUE) && matches!(name, "referent" | "queue" | "next" | "discovered")
            && self.cp.resolve_field(owner, name, descriptor).as_deref() == Some("java/lang/ref/Reference") {
            return unsupported("a GC-sensitive field of a registered reference");
        }
        if !self.there_before(path, o) {
            return Ok(());
        }
        if self.in_closed_frame(path) && self.final_field(owner, name, descriptor) {
            let (frame_owner, method, _) = self.frame.as_ref().expect("in a frame");
            return unsupported(format!("{}.{method} reads the final field {name} of an object that was there before the call, which its constructor set in the state a caller made it in, where the proof made it in the harness's: it is not a method an effect contract can stand in for", frame_owner.replace('/', ".")));
        }
        if (self.in_lemma(path) || self.in_closed_frame(path)) && !self.final_field(owner, name, descriptor) {
            self.reads(path, || format!("reads the field {name} of an object that was there before the call"))?;
        }
        Ok(())
    }

    /// `putfield` through a symbolic reference: each object it may be gets the value where its guard holds and keeps
    /// its own elsewhere, and where it is null, `NullPointerException`.
    fn put_field(&mut self, path: &mut Path, choice: &Choice, value: Val, owner: &str, name: &str, descriptor: &str) -> Step {
        let mut writes: Vec<(usize, String, Val)> = Vec::new();
        let mut null = Vec::new();
        for &(g, t) in &choice.0 {
            match t {
                None => null.push(g),
                Some(o) => {
                    self.keeps(path, Some(o), "writes a field of an object made before it was called")?;
                    let key = self.field_key(path, o, owner, name, descriptor)?;
                    let old = match path.objects[o].fields.get(&key) {
                        Some(v) => v.clone(),
                        None => self.default_value(descriptor)?,
                    };
                    let new = choose(&mut self.b, g, &value, &old).ok_or_else(|| Stop::Unsupported(format!("a putfield of {value:?} into {name}")))?;
                    writes.push((o, key, new));
                }
            }
        }
        let null = self.any(&null);
        self.branch_throw_or(path, null, "java/lang/NullPointerException", move |engine, path| {
            for (o, key, v) in writes {
                path.objects[o].fields.insert(key, v);
            }
            engine.advance(path);
        })
    }

    /// A jump within the top frame, counting back edges against the bound per entry of a loop (VF-011).
    ///
    /// A back edge from `from` to `target` takes another iteration of the loop headed at `target`, and is counted
    /// for that head. It also leaves the iteration of every loop whose head is in its body, after `target` and up to
    /// `from` (an inner loop, run again from its entry in the next iteration), so their counts start again. Each
    /// count is kept while the path stays in its loop, and a new frame starts with none.
    ///
    /// It stays a bound: on a path that goes on forever in a frame, take the lowest head whose back edges it takes
    /// without end. Its count starts again only on a back edge to a lower head, which the path takes finitely
    /// often, so the count grows past the bound (calls are at most 64 deep). Only a concrete initializer
    /// can use the separate, finite allowance in [`loops::INITIALIZER_EDGES`].
    fn jump(&mut self, path: &mut Path, target: u32) -> Step {
        let frame = path.frames.last_mut().expect("a frame");
        let to = *frame.code.index.get(&target).ok_or_else(|| Stop::Unsupported(format!("jump to no instruction at pc {target}")))?;
        if to <= frame.at {
            let from = frame.pc();
            frame.back_edges.retain(|&head, _| head <= target || head > from);
            frame.symbolic_heads.retain(|&head| head <= target || head > from);
            frame.extended_heads.retain(|&head| head <= target || head > from);
            frame.summarized.retain(|&head, _| head <= target || head > from);
            frame.structures.retain(|&head, _| head <= target || head > from);
            frame.stood.retain(|&head, _| head <= target || head > from);
            // Back at the head of a loop an invariant covers: the head's state stands for this one.
            if frame.summarized.get(&target) == Some(&true) {
                return Ok(Some(End::Back(target, None)));
            }
            if frame.stood.contains_key(&target) {
                return self.back_at(path, target, from);
            }
            let count = frame.back_edges.entry(target).or_insert(0);
            *count += 1;
            if self.guided.is_some() {
                if *count > loops::INNER_TURNS {
                    return Ok(Some(End::Unwound("a loop goes round too often to follow it".into())));
                }
                frame.at = to;
                return Ok(None);
            }
            let before = frame.conditions.insert(target, path.cond.len());
            if *count > self.unwind {
                // With small parameters as constants, a loop that goes round without a new condition is followed to its end.
                if !self.part.fixed.is_empty() && *count <= one_by_one::ROUNDS && !path.loose && path.probing.is_none() && self.indexed.is_none() {
                    let known = |conditions: &[Lit], before: usize| conditions.get(before..).is_some_and(|new| new.iter().all(|c| *c == TRUE || conditions[..before].contains(c)));
                    if before.is_some_and(|before| known(&path.cond, before)) {
                        frame.at = to;
                        return Ok(None);
                    }
                }
                if frame.in_initializer && !frame.symbolic_heads.contains(&target)
                    && self.indexed.is_none()
                {
                    if *count > loops::INITIALIZER_EDGES {
                        return self.initializer_limit(path, target, from);
                    }
                    frame.extended_heads.insert(target);
                    frame.at = to;
                    return Ok(None);
                }
                // Past the bound a loop that its code says goes round a few more times is followed to its end. Any other gets
                // an invariant of the further iterations, or is left unwound ([`loops`]).
                if !self.ends_soon(path, target, from)? {
                    return self.summarize(path, target, from);
                }
            }
        }
        path.frames.last_mut().expect("a frame").at = to;
        Ok(None)
    }

    fn advance(&self, path: &mut Path) {
        let frame = path.frames.last_mut().expect("a frame");
        match std::mem::take(&mut frame.lambda_return) {
            LambdaReturn::BoxInt => {
                frame.lambda_return = LambdaReturn::IntegerValueOf;
                return;
            }
            LambdaReturn::Adapt(from, to) => {
                frame.lambda_return = LambdaReturn::AdaptResult(from, to);
                return;
            }
            LambdaReturn::Discard => { frame.stack.pop().expect("adapted method result"); }
            LambdaReturn::AdaptResult(..) | LambdaReturn::IntegerValueOf | LambdaReturn::Pass => {}
        }
        frame.at += 1;
    }

    fn push(&self, path: &mut Path, v: Val) {
        path.frames.last_mut().expect("a frame").stack.push(v);
    }

    fn pop(&self, path: &mut Path) -> Result<Val, Stop> {
        path.frames.last_mut().expect("a frame").stack.pop().ok_or_else(|| Stop::Unsupported("operand stack underflow".into()))
    }

    fn pop_int(&self, path: &mut Path) -> Result<Bits, Stop> {
        match self.pop(path)? {
            Val::I(b) => Ok(b),
            other => {
                let f = path.frames.last().expect("a frame");
                unsupported(format!("expected an int on the stack, found {other:?} at {}.{}{} pc {}", f.class.name, f.method, f.code.descriptor, f.pc()))
            }
        }
    }

    fn pop_long(&self, path: &mut Path) -> Result<Bits, Stop> {
        match self.pop(path)? {
            Val::J(b) => Ok(b),
            other => unsupported(format!("expected a long on the stack, found {other:?}")),
        }
    }

    fn pop_ref(&self, path: &mut Path) -> Result<Option<usize>, Stop> {
        match self.pop(path)? {
            Val::R(r) => Ok(r),
            other => unsupported(format!("expected a reference on the stack, found {other:?}")),
        }
    }

    fn alloc(&self, path: &mut Path, class: &str) -> usize {
        path.objects.push(Obj::new(class));
        path.objects.len() - 1
    }

    /// The new object a JDK call under `--gaps assume` is taken to return: of the class its descriptor declares, or,
    /// where that class is not final, of one at or below it that the engine does not know ([`Obj::assumed`]).
    fn assumed(&self, path: &mut Path, declared: &str) -> usize {
        let r = self.alloc(path, declared);
        path.objects[r].assumed = !self.cp.is_effectively_final(declared);
        r
    }

    /// Refuses by name what `what` would read of object `o`'s class where that class is not known ([`Obj::assumed`]).
    fn of_unknown_class(&self, path: &Path, o: usize, what: &str) -> Step {
        unsupported(format!("{what} on an object a JDK call returned under --gaps assume, declared {}: the JDK's object may be of any class below that one, which the engine does not know", path.objects[o].class.replace('/', ".")))
    }

    /// The array the reference on the stack is, after the null check.
    fn pop_array(&mut self, path: &mut Path) -> Result<usize, Step> {
        let r = self.pop_ref(path).map_err(Err)?;
        let o = self.null_check(path, r)?.expect("checked");
        if !path.objects[o].is_array() {
            return Err(unsupported("an array operation on an object that is not an array"));
        }
        Ok(o)
    }

    /// Throws a new exception of the class from the current instruction.
    fn raise(&mut self, path: &mut Path, class: &str) -> Step {
        let obj = self.alloc(path, class);
        self.throw(path, obj)
    }

    /// Unwinds to the nearest handler of the object's class; a path the harness's `AssertionError` leaves is a
    /// violation, and any other uncaught exception is outside what the engine can judge.
    ///
    /// An exception that leaves a `<clinit>` makes its class erroneous and, unless it is an `Error`, is replaced by
    /// an `ExceptionInInitializerError`; the classes the instruction that ran it was initializing are erroneous
    /// too (JVMS §5.5, steps 7 and 11).
    fn throw(&mut self, path: &mut Path, mut obj: usize) -> Step {
        let mut class = path.objects[obj].class.clone();
        while let Some(frame) = path.frames.last_mut() {
            for c in std::mem::take(&mut frame.entered) {
                path.classes.insert(c, ClassState::Erroneous);
            }
            let pc = frame.pc();
            let handler = frame.code.handlers.iter().find(|h| u32::from(h.start_pc) <= pc && pc < u32::from(h.end_pc) && h.catch_type.as_deref().is_none_or(|t| self.cp.is_subtype(&class, t))).cloned();
            if let Some(h) = handler {
                let to = *frame.code.index.get(&u32::from(h.handler_pc)).ok_or_else(|| Stop::Unsupported("handler at no instruction".into()))?;
                frame.lambda_return = LambdaReturn::Pass;
                frame.stack.clear();
                frame.stack.push(Val::R(Some(obj)));
                frame.at = to;
                return Ok(None);
            }
            if let Some(c) = path.frames.pop().and_then(|f| f.initializes) {
                path.classes.insert(c, ClassState::Erroneous);
                if !self.cp.is_subtype(&class, "java/lang/Error") {
                    class = "java/lang/ExceptionInInitializerError".to_string();
                    obj = self.initialization_error(path, obj);
                }
            }
        }
        if self.cp.is_subtype(&class, "java/lang/AssertionError") {
            let feasible = self.solve(&path.cond.clone())?;
            return Ok(Some(if feasible { End::Violation(std::mem::take(&mut path.cond), path.unbound_platform_value) } else { End::Infeasible }));
        }
        unsupported(format!("an uncaught {} leaves the harness", class.replace('/', ".")))
    }

    fn null_check(&mut self, path: &mut Path, r: Option<usize>) -> Result<Option<usize>, Step> {
        match r {
            Some(o) => Ok(Some(o)),
            None => Err(self.raise(path, "java/lang/NullPointerException")),
        }
    }

    /// What is left of the run once an input that breaks the claim is at hand: as much work again as it took to find, for a
    /// smaller one or one that needs nothing of the JVM.
    fn bound_the_rest(&mut self, started: Instant) {
        if self.b.set_work_limit(None) {
            let (paths, work) = (self.paths, self.b.work());
            self.witness_budget = Some((paths + paths.max(WITNESS_PATHS), work + work.max(PROBE_CONFLICTS)));
        } else {
            // A solver with no conflict limit is given as long again as the first took, at least a second.
            self.deadline = self.deadline.min(Instant::now() + started.elapsed().max(Duration::from_secs(1)));
        }
    }

    /// The path condition `cond` breaks the claim, on a JVM that chose for `why` as the path says. Where that is an assertion
    /// setting, keeps an input that breaks it with every assertion off, as a JVM has them unless it is told otherwise, and
    /// says whether this is the first: a run on a JVM decides about it, and the checker gives no verdict of its own. The
    /// other things a JVM chooses (a hash, the clock) are none that a second run would repeat.
    fn await_jvm(&mut self, cond: &[Lit], why: &str) -> Result<bool, Stop> {
        if why != runtime::ASSERTIONS || self.awaiting.is_some() {
            return Ok(false);
        }
        let mut off = cond.to_vec();
        off.extend(self.assertions.iter().map(|flag| -flag));
        if !self.solve(&off)? {
            return Ok(false);
        }
        self.awaiting = Some(self.staged_input(&off)?.1);
        Ok(true)
    }

    /// Hold the initial input graph fixed, including row lengths, contents and aliases.
    /// Only input-derived literals appear here, and the greatest number of the Integer cache: a JVM keeps the boxes up to
    /// 127 unless it is told to keep more, so an input that fails there is a counterexample. Class assertion settings and
    /// other platform choices stay free in the query for a non-failing execution.
    fn qualify_platform_failure(&mut self, cond: &mut Vec<Lit>, covered: &mut Lit) -> Result<bool, Stop> {
        let usual = self.b.constant(127, 32);
        let usual = self.integer_cache.clone().map(|greatest| self.b.eq(&greatest, &usual));
        if let Some(usual) = usual {
            cond.push(usual);
            if !self.solve(cond)? { return Ok(false); }
        }
        let mut fixed = self.b.cycled_literals();
        for (_, _, word) in &self.params { fixed.extend_from_slice(word); }
        for (_, _, length, cells) in &self.arrays {
            fixed.extend_from_slice(length);
            fixed.extend(cells.iter().flatten().copied());
        }
        for (_, _, length, _) in &self.texts { fixed.extend_from_slice(length); }
        for (_, length, strings) in &self.string_arrays {
            fixed.extend_from_slice(length);
            for (null, units, cells) in strings {
                fixed.push(*null);
                fixed.extend_from_slice(units);
                fixed.extend(cells.iter().flatten().copied());
            }
        }
        for (_, roots) in &self.choices { fixed.extend(roots.iter().map(|(guard, _)| *guard)); }
        for array in &self.object_arrays { array.input_literals(&mut fixed); }
        fixed.extend(usual);
        fixed.retain(|bit| bit.abs() > TRUE);
        for literal in &mut fixed {
            if !self.b.value(*literal) { *literal = -*literal; }
        }
        for name in self.texts.iter().map(|(_, _, _, fill)| fill.name()).collect::<Vec<_>>() { fixed.extend(self.b.holding(name)); }
        let here = self.b.all(cond);
        *covered = self.b.or(*covered, here);
        fixed.push(-*covered);
        if self.solve(&fixed)? { return Ok(false); }
        fixed.pop();
        cond.extend(fixed);
        Ok(true)
    }

    /// Executes the instruction at the top frame's `at`.
    fn step(&mut self, path: &mut Path) -> Step {
        let frame = path.frames.last().expect("a frame");
        if frame.in_initializer && frame.stack.iter().any(|v| match v {
            Val::I(bits) | Val::J(bits) => self.b.constant_value(bits).is_none(),
            Val::R(Some(o)) => path.objects[*o].unknown || path.objects[*o].assumed,
            Val::C(_) | Val::Unobserved(_) => true,
            Val::R(None) | Val::Handle(_) => false,
        }) {
            self.symbolic_initializer_step(path)?;
        }
        let frame = path.frames.last().expect("a frame");
        let class = frame.class.clone();
        if let LambdaReturn::AdaptResult(from, to) = frame.lambda_return.clone() {
            if from.is_reference() {
                if let Some(step) = self.concrete_ref(path, 0) { return step; }
            }
            let value = self.pop(path)?;
            let adapted = match self.adapt_lambda_value(path, value, &from, &to) {
                Ok(v) => v, Err(step) => return step,
            };
            self.push(path, adapted);
            self.advance(path);
            return Ok(None);
        }
        if frame.lambda_return == LambdaReturn::IntegerValueOf {
            // Keep this phase until valueOf completes, including initialization or a path split.
            let factory = crate::classfile::MemberRef::new("java/lang/Integer", "valueOf", "(I)Ljava/lang/Integer;");
            return self.invoke_static(path, &class.name, &factory);
        }
        let insn = frame.code.insns[frame.at].clone();
        if !self.observed.is_empty() || self.default_charset.is_some() {
            if let Some(reason) = frame.stack.iter().find_map(|v| match v { Val::Unobserved(s) => Some(s.clone()), _ => None }) {
                if let Some(step) = self.transport_unobserved(path, &class, &insn, &reason) { return step; }
            }
        }
        if matches!(insn, Insn::GetStatic(_) | Insn::New(_)) {
            if let Some(step) = self.fold_class_tables(path) { return step; }
        }
        if matches!(insn, Insn::Load(Kind::Int, _)) {
            if let Some(step) = self.fill_loop(path) { return step; }
        }
        if matches!(insn, Insn::Load(Kind::Int | Kind::Long, _)) {
            if let Some(step) = self.common_divisor(path) { return step; }
            self.halve_at_once(path)?;
            self.subtract_at_once(path)?;
        }
        match insn {
            Insn::Nop => {}
            Insn::AConstNull => self.push(path, Val::R(None)),
            Insn::IConst(v) => {
                let c = self.b.constant(i64::from(v), 32);
                self.push(path, Val::I(c));
            }
            Insn::LConst(v) => {
                let c = self.b.constant(v, 64);
                self.push(path, Val::J(c));
            }
            Insn::FConst(v) => self.push(path, Val::I(self.b.constant(i64::from(v.to_bits()), 32))),
            Insn::DConst(v) => self.push(path, Val::J(self.b.constant(v.to_bits() as i64, 64))),
            Insn::Ldc(index) => match class.pool.loadable(index).map_err(|e| Stop::Unsupported(e.to_string()))? {
                // One object per distinct content, as the JVM interns strings (JLS §3.10.5).
                loaded @ (BootstrapArg::Str(_) | BootstrapArg::Units(_)) => {
                    let units = loaded.string_units().expect("a String constant").into_owned();
                    let o = self.literal(path, Literal::Str(units), "java/lang/String");
                    self.push(path, Val::R(Some(o)));
                }
                BootstrapArg::Int(v) => {
                    let c = self.b.constant(i64::from(v), 32);
                    self.push(path, Val::I(c));
                }
                BootstrapArg::Long(v) => {
                    let c = self.b.constant(v, 64);
                    self.push(path, Val::J(c));
                }
                // One object per class literal, as the JVM has one `Class` object per class.
                BootstrapArg::Class(name) => {
                    let o = self.literal(path, Literal::Class(name), "java/lang/Class");
                    self.push(path, Val::R(Some(o)));
                }
                BootstrapArg::Float(v) => self.push(path, Val::I(self.b.constant(i64::from(v.to_bits()), 32))),
                BootstrapArg::Double(v) => self.push(path, Val::J(self.b.constant(v.to_bits() as i64, 64))),
                other => return unsupported(format!("ldc of {other:?}")),
            },
            Insn::Load(_, slot) => {
                let frame = path.frames.last().expect("a frame");
                let v = frame.locals.get(slot as usize).cloned().flatten().ok_or_else(|| Stop::Unsupported(format!("load of an unset local {slot}")))?;
                self.push(path, v);
            }
            Insn::Store(_, slot) => {
                let v = self.pop(path)?;
                let frame = path.frames.last_mut().expect("a frame");
                let slot = slot as usize;
                if frame.locals.len() <= slot + 1 {
                    frame.locals.resize(slot + 2, None);
                }
                if v.category() == 2 {
                    frame.locals[slot + 1] = None;
                }
                frame.locals[slot] = Some(v);
            }
            Insn::ArrayLoad(_) | Insn::ArrayStore(_) | Insn::NewArray(_) | Insn::ANewArray(_) | Insn::ArrayLength | Insn::MultiANewArray(..) => return self.array_insn(path, &insn),
            Insn::Pop => {
                self.pop(path)?;
            }
            Insn::Pop2 => {
                if self.pop(path)?.category() == 1 {
                    self.pop(path)?;
                }
            }
            Insn::Dup => {
                let v = self.pop(path)?;
                self.push(path, v.clone());
                self.push(path, v);
            }
            Insn::DupX1 => {
                let v1 = self.pop(path)?;
                let v2 = self.pop(path)?;
                self.push(path, v1.clone());
                self.push(path, v2);
                self.push(path, v1);
            }
            Insn::DupX2 => {
                let v1 = self.pop(path)?;
                let v2 = self.pop(path)?;
                if v2.category() == 2 {
                    self.push(path, v1.clone());
                    self.push(path, v2);
                    self.push(path, v1);
                } else {
                    let v3 = self.pop(path)?;
                    self.push(path, v1.clone());
                    self.push(path, v3);
                    self.push(path, v2);
                    self.push(path, v1);
                }
            }
            Insn::Dup2 => {
                let v1 = self.pop(path)?;
                if v1.category() == 2 {
                    self.push(path, v1.clone());
                    self.push(path, v1);
                } else {
                    let v2 = self.pop(path)?;
                    self.push(path, v2.clone());
                    self.push(path, v1.clone());
                    self.push(path, v2);
                    self.push(path, v1);
                }
            }
            Insn::Dup2X1 => {
                let v1 = self.pop(path)?;
                if v1.category() == 2 {
                    let v2 = self.pop(path)?;
                    self.push(path, v1.clone());
                    self.push(path, v2);
                    self.push(path, v1);
                } else {
                    let v2 = self.pop(path)?;
                    let v3 = self.pop(path)?;
                    self.push(path, v2.clone());
                    self.push(path, v1.clone());
                    self.push(path, v3);
                    self.push(path, v2);
                    self.push(path, v1);
                }
            }
            Insn::Dup2X2 => {
                let v1 = self.pop(path)?;
                let v2 = self.pop(path)?;
                if v1.category() == 2 && v2.category() == 2 {
                    self.push(path, v1.clone());
                    self.push(path, v2);
                    self.push(path, v1);
                } else if v1.category() == 1 && v2.category() == 1 {
                    let v3 = self.pop(path)?;
                    if v3.category() == 2 {
                        self.push(path, v2.clone());
                        self.push(path, v1.clone());
                        self.push(path, v3);
                        self.push(path, v2);
                        self.push(path, v1);
                    } else {
                        let v4 = self.pop(path)?;
                        self.push(path, v2.clone());
                        self.push(path, v1.clone());
                        self.push(path, v4);
                        self.push(path, v3);
                        self.push(path, v2);
                        self.push(path, v1);
                    }
                } else {
                    // v1 wide over v2, v3 narrow.
                    let v3 = self.pop(path)?;
                    self.push(path, v1.clone());
                    self.push(path, v3);
                    self.push(path, v2);
                    self.push(path, v1);
                }
            }
            Insn::Swap => {
                let v1 = self.pop(path)?;
                let v2 = self.pop(path)?;
                self.push(path, v1);
                self.push(path, v2);
            }
            Insn::Arith(op, kind @ (Kind::Float | Kind::Double)) => return self.floating_arithmetic(path, op, kind),
            Insn::Arith(op, kind) => return self.arith(path, op, kind),
            Insn::IInc(slot, delta) => {
                let frame = path.frames.last_mut().expect("a frame");
                let Some(Some(Val::I(v))) = frame.locals.get(slot as usize).cloned() else { return unsupported(format!("iinc of an unset local {slot}")) };
                let d = self.b.constant(i64::from(delta), 32);
                let sum = self.b.add(&v, &d);
                path.frames.last_mut().expect("a frame").locals[slot as usize] = Some(Val::I(sum));
            }
            Insn::Convert(from, to) => {
                let v = match (from, to) {
                    (Kind::Int, Narrow::To(Kind::Long)) => {
                        let x = self.pop_int(path)?;
                        Val::J(self.widened(path, &x))
                    }
                    (Kind::Long, Narrow::To(Kind::Int)) => {
                        let x = self.pop_long(path)?;
                        Val::I(self.b.narrowed(&x))
                    }
                    (Kind::Int, Narrow::Byte) => {
                        let x = self.pop_int(path)?;
                        let t = self.b.cast(&x, 8);
                        Val::I(self.b.sext(&t, 32))
                    }
                    (Kind::Int, Narrow::Char) => {
                        let x = self.pop_int(path)?;
                        let t = self.b.trunc(&x, 16);
                        Val::I(self.b.zext(&t, 32))
                    }
                    (Kind::Int, Narrow::Short) => {
                        let x = self.pop_int(path)?;
                        let t = self.b.trunc(&x, 16);
                        Val::I(self.b.sext(&t, 32))
                    }
                    (from, Narrow::To(to)) => self.floating_convert(path, from, to)?,
                    _ => return unsupported(format!("invalid numeric conversion {from:?} to {to:?}")),
                };
                self.push(path, v);
            }
            Insn::Cmp(op) => {
                if op.kind != Kind::Long {
                    let result = self.floating_cmp(path, op.kind, op.nan)?;
                    self.push(path, Val::I(result));
                    self.advance(path);
                    return Ok(None);
                }
                let y = self.pop_long(path)?;
                let x = self.pop_long(path)?;
                let equal = self.equal_without_wrapping(path, &x, &y)?;
                // The branch on what it leaves is one comparison of the longs.
                let frame = path.frames.last().expect("a frame");
                if let Some(&Insn::If(cond, target)) = frame.code.insns.get(frame.at + 1) {
                    // proof-03: what a loop tests is noted for the search of its invariant.
                    self.tested(&x, &y);
                    let c = if !equal { self.compare_on(path, cond, &x, &y) } else if matches!(cond, Cond::Eq | Cond::Le | Cond::Ge) { TRUE } else { FALSE };
                    self.advance(path);
                    return self.conditional(path, c, target);
                }
                if equal {
                    let equal = self.b.constant(0, 32);
                    self.push(path, Val::I(equal));
                    self.advance(path);
                    return Ok(None);
                }
                let lt = self.b.slt(&x, &y);
                let eq = self.b.eq(&x, &y);
                let minus_one = self.b.constant(-1, 32);
                let zero = self.b.constant(0, 32);
                let one = self.b.constant(1, 32);
                let tail = self.b.ite_bits(eq, &zero, &one);
                let r = self.b.ite_bits(lt, &minus_one, &tail);
                self.push(path, Val::I(r));
            }
            Insn::If(cond, target) => {
                let x = self.pop_int(path)?;
                let zero = self.b.constant(0, 32);
                self.tested(&x, &zero);
                let c = self.compare_on(path, cond, &x, &zero);
                return self.conditional(path, c, target);
            }
            Insn::IfICmp(cond, target) => {
                let y = self.pop_int(path)?;
                let x = self.pop_int(path)?;
                self.tested(&x, &y);
                let c = self.compare_on(path, cond, &x, &y);
                return self.conditional(path, c, target);
            }
            // Over known references these are constants; over a symbolic one, formulas of its guards.
            Insn::IfACmp(equal, target) => {
                let y = self.pop(path)?;
                let x = self.pop(path)?;
                self.compares(path, &x)?;
                self.compares(path, &y)?;
                let same = self.same_lit(path, &x, &y)?;
                return self.conditional(path, if equal { same } else { -same }, target);
            }
            Insn::IfNull(target) => {
                let x = self.pop(path)?;
                let null = self.null_lit(&x)?;
                return self.conditional(path, null, target);
            }
            Insn::IfNonNull(target) => {
                let x = self.pop(path)?;
                let null = self.null_lit(&x)?;
                return self.conditional(path, -null, target);
            }
            Insn::Goto(target) => return self.jump(path, target),
            Insn::Jsr(_) | Insn::Ret(_) => return unsupported("jsr/ret"),
            Insn::TableSwitch { default, low, high, targets } => {
                let key = self.pop_int(path)?;
                let cases: Vec<(i32, u32)> = targets.iter().enumerate().map(|(i, &t)| (low + i as i32, t)).collect();
                debug_assert_eq!(cases.len() as i32, high - low + 1);
                return self.switch(path, key, &cases, default);
            }
            Insn::LookupSwitch { default, pairs } => {
                let key = self.pop_int(path)?;
                return self.switch(path, key, &pairs, default);
            }
            Insn::Return(kind) => {
                let value = match kind {
                    Some(_) => Some(self.pop(path)?),
                    None => None,
                };
                let returned = path.frames.pop().expect("a frame");
                if path.frames.is_empty() {
                    return Ok(Some(End::Returned));
                }
                path.returned = !self.cycles.is_empty();
                // A `<clinit>` returned: its class is initialized, and the instruction that ran it runs again.
                if let Some(c) = returned.initializes {
                    // In a lemma's proof, what it made a caller may change before anything else reads it (an
                    // initializer that started before it and reads its array): it was there before ([`Engine::in_lemma`]).
                    if self.pure.is_some() && !self.own_induction {
                        path.objects.iter_mut().for_each(|o| o.given = true);
                    }
                    path.classes.insert(c, ClassState::Done);
                    return Ok(None);
                }
                if let Some(v) = value {
                    if let Some(key) = returned.thread_local_key {
                        path.objects[key].fields.insert(thread_locals::BINDING.into(), v.clone());
                    }
                    self.push(path, v);
                }
                self.advance(path);
                return Ok(None);
            }
            // The class that declares the resolved field is initialized first (JVMS §5.5).
            Insn::GetStatic(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                if self.output_stream(path, &member) { return Ok(None); }
                if class.name == reference_handles::ATOMIC && member.owner == class.name
                    && member.name == "AA" && member.descriptor == "Ljava/lang/invoke/VarHandle;"
                    && self.cp.atomic_array_image() {
                    self.push(path, Val::Handle(ArrayHandle::ObjectElements));
                    self.advance(path);
                    return Ok(None);
                }
                let frame = path.frames.last().expect("a frame");
                // `in == System.in`: a stream may read its source in another way where that is the terminal. No reference of a run
                // is that object, since a read of the field for any other use is refused. That it is none is as the JVM starts.
                if (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str()) == ("java/lang/System", "in", "Ljava/io/InputStream;")
                    && matches!(frame.code.insns.get(frame.at + 1), Some(Insn::IfACmp(..))) {
                    let input = self.alloc(path, "java/io/InputStream");
                    self.push(path, Val::R(Some(input)));
                    self.advance(path);
                    return Ok(None);
                }
                if self.cp.properties_store_fence(&class, &member, frame.code.insns.get(frame.at + 1)) {
                    path.frames.last_mut().expect("a frame").at += 2;
                    return Ok(None);
                }
                if let Some(index) = self.cp.concurrent_size_cas(&class, &frame.method, &frame.code.insns[frame.at..]) {
                    let (Some(Some(Val::R(Some(o)))), Some(Some(Val::I(expected)))) = (frame.locals.first(), frame.locals.get(index)) else {
                        return unsupported("a ConcurrentHashMap presize without its receiver and expected sizeCtl");
                    };
                    let o = *o;
                    if !path.objects[o].fields.contains_key(map_views::CONCURRENT_IMAGE) {
                        return unsupported("a ConcurrentHashMap presize without its original fields");
                    }
                    self.keeps(path, Some(o), "updates the sizeCtl of a previously allocated concurrent map")?;
                    let old = path.objects[o].fields.get("sizeCtl").cloned().unwrap_or_else(|| Val::I(self.b.constant(0, 32)));
                    let Val::I(old) = old else { return unsupported("a non-integer sizeCtl"); };
                    let matched = self.b.eq(&old, expected);
                    let value = self.b.ite_bits(matched, &self.b.constant(-1, 32), &old);
                    path.objects[o].fields.insert("sizeCtl".into(), Val::I(value));
                    self.push(path, Val::I([vec![matched], vec![FALSE; 31]].concat()));
                    path.frames.last_mut().expect("a frame").at += 6;
                    return Ok(None);
                }
                let declaring = self.cp.resolve_field(&member.owner, &member.name, &member.descriptor).unwrap_or_else(|| member.owner.clone());
                if class.name == declaring && matches!(declaring.as_str(), "java/math/BigInteger" | "java/math/BigDecimal")
                    && !self.is_observed(&declaring) && matches!(member.descriptor.as_str(), "[I" | "[J") {
                    let key = (declaring.clone(), member.name.clone());
                    let mut table = path.statics.get(&key).cloned();
                    if table.is_none() {
                        if let Some((element, words)) = self.cp.decimal_table(&declaring, &member.name) {
                            let array = self.alloc(path, &member.descriptor);
                            let length = self.b.constant(words.len() as i64, 32);
                            let cells = words.into_iter().map(|n| self.b.constant(n, cell_width(&element))).collect();
                            path.objects[array].array = Some(Array { element, length, cells, refs: Vec::new() });
                            path.objects[array].given = true;
                            path.objects[array].before = true;
                            table = Some(Val::R(Some(array)));
                            path.statics.insert(key, Val::R(Some(array)));
                        }
                    }
                    if let Some(value) = table {
                        self.push(path, value);
                        self.advance(path);
                        return Ok(None);
                    }
                }
                if let Some((constant, ty)) = runtime::integer_constant(&declaring, &member.name, &member.descriptor).filter(|_| !self.is_observed(&declaring) && self.cp.small_integers()) {
                    let object = self.literal(path, constant, ty);
                    self.push(path, Val::R(Some(object)));
                    self.advance(path);
                    return Ok(None);
                }
                if (declaring.as_str(), member.name.as_str(), member.descriptor.as_str()) == ("java/lang/ref/SoftReference", "clock", "J")
                    && class.name == declaring && path.frames.last().is_some_and(|f| matches!(f.method.as_str(), "<init>" | "get")) {
                    self.reads(path, || "reads the GC soft-reference clock".into())?;
                    path.unbound_platform_value = Some("the GC soft-reference clock");
                    let stamp = Val::J(self.b.fresh(64));
                    self.push(path, stamp);
                    self.advance(path);
                    return Ok(None);
                }
                let platform_flag = match (declaring.as_str(), member.name.as_str()) {
                    (STRING, "COMPACT_STRINGS") => Some("the JVM's compact-string setting"),
                    ("java/util/ImmutableCollections", "REVERSE") => Some("the JVM's immutable collection iteration order"),
                    _ => None,
                };
                if let Some(reason) = platform_flag.filter(|_| member.descriptor == "Z" && !self.is_observed(&declaring)
                    && self.cp.load(&declaring).ok().flatten().is_some_and(|loaded| loaded.origin == crate::classpath::Origin::Jdk
                        && loaded.class.field(&member.name).is_some_and(|f| f.is_static() && f.is_final() && f.descriptor == "Z"))) {
                    // Each bootstrap flag is fixed for the process. Carry both choices consistently.
                    let slot = (declaring.clone(), member.name.clone());
                    let value = path.statics.entry(slot).or_insert_with(|| {
                        let mut flag = self.b.fresh(1);
                        flag.resize(32, FALSE);
                        Val::I(flag)
                    }).clone();
                    path.unbound_platform_value = Some(reason);
                    self.push(path, value);
                    self.advance(path);
                    return Ok(None);
                }
                if (declaring.as_str(), member.name.as_str(), member.descriptor.as_str()) == (STRING, "CASE_INSENSITIVE_ORDER", "Ljava/util/Comparator;") {
                    let order = self.literal(path, Literal::IgnoringCase, strings::IGNORING_CASE);
                    self.push(path, Val::R(Some(order)));
                    self.advance(path);
                    return Ok(None);
                }
                if (declaring.as_str(), member.name.as_str(), member.descriptor.as_str()) == ("java/util/HashSet", "PRESENT", "Ljava/lang/Object;")
                    && class.name == declaring && self.cp.is_map_image(&class) {
                    let sentinel = self.literal(path, Literal::HashSetPresent, "java/lang/Object");
                    self.push(path, Val::R(Some(sentinel)));
                    self.advance(path);
                    return Ok(None);
                }
                if (declaring.as_str(), member.name.as_str(), member.descriptor.as_str()) ==
                    ("sun/nio/cs/UTF_8", "JLA", "Ljdk/internal/access/JavaLangAccess;") {
                    let slot = (declaring.clone(), member.name.clone());
                    if let Some(v) = path.statics.get(&slot).cloned() {
                        self.push(path, v);
                        self.advance(path);
                        return Ok(None);
                    }
                    if let Some(provider) = self.cp.language_access_provider(&declaring) {
                        let object = self.literal(path, Literal::JavaLangAccess(provider.clone()), &provider);
                        let value = Val::R(Some(object));
                        path.statics.insert(slot, value.clone());
                        self.push(path, value);
                        self.advance(path);
                        return Ok(None);
                    }
                }
                if (declaring.as_str(), member.name.as_str(), member.descriptor.as_str())
                    == ("java/nio/Buffer", "SCOPED_MEMORY_ACCESS", "Ljdk/internal/misc/ScopedMemoryAccess;")
                    && ClassPath::heap_buffer_owner(&class.name) && self.cp.heap_buffer_copy() {
                    let access = self.literal(path, Literal::RawMemory, byte_views::RAW);
                    self.push(path, Val::R(Some(access)));
                    self.advance(path);
                    return Ok(None);
                }
                // Only the numeric array-layout constants in the boot image. A raw-memory
                // operation reached from another buffer implementation still refuses.
                // A byte array's elements are one byte apart: the bound accessors address
                // element i at address + i. How long its header is, no claim may depend on.
                if ClassPath::heap_buffer_owner(&declaring) && member.descriptor == "J"
                    && matches!(member.name.as_str(), "ARRAY_BASE_OFFSET" | "ARRAY_INDEX_SCALE")
                    && self.cp.load(&declaring).ok().flatten().is_some_and(|l| matches!(l.origin, crate::classpath::Origin::Jdk)
                        && l.class.field(&member.name).is_some_and(|f| f.is_static() && f.is_final() && f.descriptor == "J")) {
                    if member.name == "ARRAY_INDEX_SCALE" && declaring == "java/nio/HeapByteBuffer" && self.cp.heap_buffer_copy() {
                        let one = self.b.constant(1, 64);
                        self.push(path, Val::J(one));
                        self.advance(path);
                        return Ok(None);
                    }
                    let value = path.statics.entry((declaring, member.name)).or_insert_with(|| {
                        let size = self.b.fresh(31);
                        Val::J(self.b.zext(&size, 64))
                    }).clone();
                    path.unbound_platform_value = Some("the VM's primitive-array layout");
                    self.push(path, value);
                    self.advance(path);
                    return Ok(None);
                }
                let setting = match (declaring.as_str(), member.name.as_str(), member.descriptor.as_str()) {
                    ("java/io/File", "separatorChar", "C") => Some((16, "the platform file separator")),
                    ("java/util/Arrays$LegacyMergeSort", "userRequested", "Z") => Some((1, "the JDK array sort selection")),
                    _ => None,
                };
                if let Some((width, reason)) = setting {
                    let value = path.statics.entry((declaring, member.name)).or_insert_with(|| {
                        let unit = self.b.fresh(width);
                        Val::I(self.b.zext(&unit, 32))
                    }).clone();
                    path.unbound_platform_value = Some(reason);
                    self.push(path, value);
                    self.advance(path);
                    return Ok(None);
                }
                if (declaring.as_str(), member.name.as_str(), member.descriptor.as_str()) == ("java/util/Collections", "EMPTY_SET", "Ljava/util/Set;") && self.cp.collections_empty_singleton("emptySet") {
                    let o = self.literal(path, Literal::CollectionsEmptySet, "java/util/Collections$EmptySet");
                    self.push(path, Val::R(Some(o)));
                    self.advance(path);
                    return Ok(None);
                }
                if (declaring.as_str(), member.name.as_str(), member.descriptor.as_str()) == ("java/util/Collections", "EMPTY_LIST", "Ljava/util/List;")
                    && self.cp.collections_empty_singleton("emptyList") {
                    let o = self.literal(path, Literal::CollectionsEmptyList, throwables::EMPTY_LIST);
                    self.push(path, Val::R(Some(o)));
                    self.advance(path);
                    return Ok(None);
                }
                if member.name == "TYPE" && member.descriptor == "Ljava/lang/Class;" {
                    if let Some(ty) = Type::for_wrapper(&declaring) {
                        let o = self.literal(path, Literal::PrimitiveClass(ty.descriptor()), "java/lang/Class");
                        self.push(path, Val::R(Some(o)));
                        self.advance(path);
                        return Ok(None);
                    }
                }
                if (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str())
                    == ("java/lang/Long$LongCache", "cache", "[Ljava/lang/Long;") {
                    if let Some(step) = self.long_cache_return(path) { return step; }
                }
                if class.name == "java/lang/Character" && path.frames.last().is_some_and(|f| f.method == "valueOf")
                    && (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str())
                        == ("java/lang/Character$CharacterCache", "cache", "[Ljava/lang/Character;") {
                    let Some(Val::I(unit)) = path.frames.last().and_then(|f| f.locals.first()).and_then(Option::as_ref) else {
                        return unsupported("Character.valueOf with an unknown cache index");
                    };
                    let beyond = self.b.ult(&self.b.constant(127, 32), unit);
                    let mut outside = path.cond.clone();
                    outside.push(beyond);
                    if self.solve(&outside)? { return unsupported("Character.valueOf reads a cache outside the mandated ASCII range"); }
                    let o = self.literal(path, Literal::AsciiBoxes, "[Ljava/lang/Character;");
                    self.push(path, Val::R(Some(o)));
                    self.advance(path);
                    return Ok(None);
                }
                if class.name == "java/util/ArrayList" {
                    if let Some(default) = array_list::empty_storage(self.cp, &member) {
                        let object = self.literal(path, Literal::ListEmptyStorage(default), array_list::OBJECT_ARRAY);
                        self.push(path, Val::R(Some(object)));
                        self.advance(path);
                        return Ok(None);
                    }
                }
                if declaring == throwables::THROWABLE && class.name == throwables::THROWABLE {
                    let constant = match (member.name.as_str(), member.descriptor.as_str()) {
                        ("SUPPRESSED_SENTINEL", "Ljava/util/List;") => Some((Literal::CollectionsEmptyList, throwables::EMPTY_LIST)),
                        ("EMPTY_THROWABLE_ARRAY", "[Ljava/lang/Throwable;") => Some((Literal::EmptySuppressedArray, throwables::THROWABLE_ARRAY)),
                        _ => None,
                    };
                    if let Some((key, ty)) = constant {
                        let object = self.literal(path, key, ty);
                        self.push(path, Val::R(Some(object)));
                        self.advance(path);
                        return Ok(None);
                    }
                }
                if declaring == "java/nio/Buffer" && member.name == "IOOBE_FORMATTER" && member.descriptor == "Ljava/util/function/BiFunction;"
                    && class.name == declaring && path.frames.last().is_some_and(|f| f.method == "checkIndex") && self.cp.plain_buffer_formatter() {
                    let key = (declaring, member.name);
                    let formatter = match path.statics.get(&key) {
                        Some(v) => v.clone(),
                        None => {
                            let v = Val::R(Some(self.alloc(path, "jdk/internal/util/Preconditions$4")));
                            path.statics.insert(key, v.clone());
                            v
                        }
                    };
                    self.push(path, formatter);
                    self.advance(path);
                    return Ok(None);
                }
                if self.cp.numeric_assertion_flag(&declaring, &member.name, &member.descriptor) {
                    let key = (declaring, member.name);
                    let flag = path.statics.entry(key).or_insert_with(|| {
                        let bit = self.b.var();
                        Val::I(self.b.zext(&vec![bit], 32))
                    }).clone();
                    self.push(path, flag);
                    self.advance(path);
                    return Ok(None);
                }
                // The JDK's UTF-8 and US-ASCII charsets are each one object ([`bytes`]).
                if let Some(name) = bytes::charset_constant(&declaring, &member.name) {
                    let charset = self.literal(path, Literal::Charset(name), bytes::CHARSET);
                    self.push(path, Val::R(Some(charset)));
                    self.advance(path);
                    return Ok(None);
                }
                // Each of `Locale`'s constants is one object ([`locale`]).
                if locale::constant(&declaring, &member.name) {
                    let constant = self.locale_constant(path, &member.name);
                    self.push(path, Val::R(Some(constant)));
                    self.advance(path);
                    return Ok(None);
                }
                // Each level of `java.util.logging` but `OFF` is one object ([`runtime`]).
                if let Some(level) = runtime::level_constant(&declaring, &member.name) {
                    let constant = self.literal(path, Literal::Level(level), runtime::LEVEL);
                    self.push(path, Val::R(Some(constant)));
                    self.advance(path);
                    return Ok(None);
                }
                // `Boolean.TRUE` and `Boolean.FALSE` are one object each ([`runtime`]).
                if let Some(truth) = runtime::truth_constant(&declaring, &member.name) {
                    let constant = self.literal(path, Literal::Truth(truth), runtime::BOOLEAN);
                    self.push(path, Val::R(Some(constant)));
                    self.advance(path);
                    return Ok(None);
                }
                if let Some(step) = self.initialise(path, &declaring) {
                    return step;
                }
                self.check_static_field_read(path, &declaring, &member.name, &member.descriptor)?;
                let value = match self.application_static(path, &declaring, &member.name, &member.descriptor) {
                    Some(v) => v,
                    None => self.get_static(&member.owner, &member.name, &member.descriptor),
                };
                let v = value.map_err(|stop| match stop {
                    Stop::Unsupported(reason) if crate::classpath::is_jdk_name(&class.name) => {
                        match path.frames.iter().rev().find(|f| self.cp.is_application(&f.class.name)) {
                            Some(caller) => Stop::Unsupported(format!("{reason} from {}.{}", caller.class.name.replace('/', "."), caller.method)),
                            None => Stop::Unsupported(reason),
                        }
                    }
                    other => other,
                })?;
                self.push(path, v);
            }
            Insn::PutStatic(index) => {
                self.keeps(path, None, "writes a static field")?;
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                let declaring = self.cp.resolve_field(&member.owner, &member.name, &member.descriptor).unwrap_or_else(|| member.owner.clone());
                if !self.cp.checker_statics(&declaring) {
                    return unsupported(format!("writes static field {}.{} of the JDK", declaring.replace('/', "."), member.name));
                }
                if let Some(step) = self.initialise(path, &declaring) {
                    return step;
                }
                if path.classes.get(&declaring) == Some(&ClassState::Assumed) {
                    return unsupported(format!("writes static field {}.{} of a class whose initializer was not run", declaring.replace('/', "."), member.name));
                }
                let v = self.pop(path)?;
                path.statics.insert((declaring, member.name.clone()), v);
            }
            Insn::GetField(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                if let Some(Val::C(choice)) = path.frames.last().expect("a frame").stack.last().cloned() {
                    self.pop(path)?;
                    return self.get_field(path, &choice, &member.owner, &member.name, &member.descriptor);
                }
                let r = self.pop_ref(path)?;
                let o = match self.null_check(path, r) {
                    Ok(o) => o.expect("checked"),
                    Err(step) => return step,
                };
                self.reads_field(path, o, &member.owner, &member.name, &member.descriptor)?;
                let key = self.field_key(path, o, &member.owner, &member.name, &member.descriptor)?;
                let v = match path.objects[o].fields.get(&key) {
                    Some(v) => v.clone(),
                    None => self.default_value(&member.descriptor)?,
                };
                self.push(path, v);
            }
            Insn::PutField(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                let v = self.pop(path)?;
                if let Some(Val::C(choice)) = path.frames.last().expect("a frame").stack.last().cloned() {
                    self.pop(path)?;
                    return self.put_field(path, &choice, v, &member.owner, &member.name, &member.descriptor);
                }
                let r = self.pop_ref(path)?;
                let o = match self.null_check(path, r) {
                    Ok(o) => o.expect("checked"),
                    Err(step) => return step,
                };
                self.keeps(path, Some(o), "writes a field of an object made before it was called")?;
                let key = self.field_key(path, o, &member.owner, &member.name, &member.descriptor)?;
                path.objects[o].fields.insert(key, v);
            }
            Insn::InvokeStatic(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                return self.invoke_static(path, &class.name, &member);
            }
            Insn::InvokeSpecial(index) | Insn::InvokeVirtual(index) | Insn::InvokeInterface(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                return self.invoke_instance(path, &class.name, matches!(insn, Insn::InvokeSpecial(_)), &member);
            }
            Insn::InvokeDynamic(index) => {
                let (bootstrap, _, descriptor_text) = class.pool.invoke_dynamic(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                let descriptor = MethodDescriptor::parse(descriptor_text).map_err(|e| Stop::Unsupported(e.to_string()))?;
                // A lambda or a method reference: an object of the interface, which holds what the site captured.
                let site = class.bootstrap_methods().ok().and_then(|b| b.into_iter().nth(usize::from(bootstrap)));
                if let Some(b) = site.as_ref().filter(|b| b.method.member.owner == "java/lang/invoke/LambdaMetafactory"
                    && matches!(b.method.member.name.as_str(), "metafactory" | "altMetafactory")) {
                    let (_, sam, _) = class.pool.invoke_dynamic(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                    let (Type::Object(interface), [BootstrapArg::MethodType(erased), BootstrapArg::MethodHandle(handle), BootstrapArg::MethodType(instantiated), flags @ ..]) = (&descriptor.ret, b.args.as_slice()) else { return unsupported("a lambda site without its three metafactory arguments") };
                    let serializable = match (b.method.member.name.as_str(), flags) {
                        ("metafactory", []) | ("altMetafactory", [BootstrapArg::Int(0)]) => false,
                        ("altMetafactory", [BootstrapArg::Int(1)] | [BootstrapArg::Int(5), BootstrapArg::Int(0)]) => true,
                        _ => return unsupported("a lambda with additional marker interfaces or bridge methods"),
                    };
                    let instantiated = MethodDescriptor::parse(instantiated).map_err(|e| Stop::Unsupported(e.to_string()))?;
                    let lambda = Lambda { interface: interface.clone(), serializable, name: sam.to_string(), handle: handle.clone(), sam_descriptor: erased.clone(), instantiated, captured: descriptor.params.len() };
                    let captured = self.pop_args(path, descriptor.params.len())?;
                    let r = self.alloc(path, interface);
                    path.objects[r].lambda = Some(Rc::new(lambda));
                    for (i, v) in captured.into_iter().enumerate() {
                        path.objects[r].fields.insert(captured_key(i), v);
                    }
                    self.push(path, Val::R(Some(r)));
                    self.advance(path);
                    return Ok(None);
                }
                if !is_string(&descriptor.ret) {
                    return unsupported("invokedynamic other than a lambda and string concatenation");
                }
                // An object argument is converted by its toString, which the engine does not run.
                for class in gaps::converted_arguments(&descriptor) {
                    if let Some(end) = self.meet(path, GapKind::StringConversion, &class, "toString", "()Ljava/lang/String;") {
                        return Ok(Some(end));
                    }
                }
                // The Strings concatenated are known objects, each with its content or none.
                for (depth, t) in descriptor.params.iter().rev().enumerate() {
                    if is_string(t) || matches!(t, Type::Object(class) if class == "java/lang/Character") {
                        if let Some(step) = self.concrete_ref(path, depth) {
                            return step;
                        }
                    }
                }
                let args = self.pop_args(path, descriptor.params.len())?;
                let recipe = class.bootstrap_methods().ok().and_then(|b| b.into_iter().nth(usize::from(bootstrap)));
                let r = self.concatenation(path, recipe.as_ref(), &descriptor, args)?;
                self.push(path, Val::R(Some(r)));
            }
            Insn::New(index) => {
                let name = class.pool.class_name(index).map_err(|e| Stop::Unsupported(e.to_string()))?.to_string();
                if let Some(step) = self.initialise(path, &name) {
                    return step;
                }
                let r = self.alloc(path, &name);
                path.objects[r].bytecode_new = true;
                self.push(path, Val::R(Some(r)));
            }
            Insn::AThrow => {
                if let Some(step) = self.concrete_ref(path, 0) {
                    return step;
                }
                let r = self.pop_ref(path)?;
                let o = match self.null_check(path, r) {
                    Ok(o) => o.expect("checked"),
                    Err(step) => return step,
                };
                if path.objects[o].assumed {
                    return self.of_unknown_class(path, o, "a throw (which handler takes it)");
                }
                return self.throw(path, o);
            }
            Insn::CheckCast(index) => {
                let target = class.pool.class_name(index).map_err(|e| Stop::Unsupported(e.to_string()))?.to_string();
                if let Some(step) = self.concrete_ref(path, 0) {
                    return step;
                }
                let r = self.pop_ref(path)?;
                if let Some(o) = r {
                    if !path.objects[o].is_instance(self.cp, &target) {
                        if path.objects[o].assumed {
                            return self.of_unknown_class(path, o, &format!("a cast to {}", target.replace('/', ".")));
                        }
                        return self.raise(path, "java/lang/ClassCastException");
                    }
                }
                self.push(path, Val::R(r));
            }
            Insn::InstanceOf(index) => {
                let target = class.pool.class_name(index).map_err(|e| Stop::Unsupported(e.to_string()))?.to_string();
                let r = self.pop(path)?;
                let Some(options) = r.options() else { return unsupported(format!("expected a reference on the stack, found {r:?}")) };
                if let Some(o) = options.iter().filter_map(|(_, t)| *t).find(|&o| path.objects[o].assumed && !path.objects[o].is_instance(self.cp, &target)) {
                    return self.of_unknown_class(path, o, &format!("an instanceof {}", target.replace('/', ".")));
                }
                let guards: Vec<Lit> = options.iter().filter(|(_, t)| t.is_some_and(|o| path.objects[o].is_instance(self.cp, &target))).map(|(g, _)| *g).collect();
                let is = self.any(&guards);
                let (one, zero) = (self.b.constant(1, 32), self.b.constant(0, 32));
                let c = self.b.ite_bits(is, &one, &zero);
                self.push(path, Val::I(c));
            }
            // In a run of one thread a monitor is always free and always held by it: only a null one does anything.
            Insn::MonitorEnter | Insn::MonitorExit => {
                if let Some(step) = self.concrete_ref(path, 0) {
                    return step;
                }
                let r = self.pop_ref(path)?;
                if let Err(step) = self.null_check(path, r) {
                    return step;
                }
            }
        }
        self.advance(path);
        Ok(None)
    }

    /// `length()`, `isEmpty()`, `charAt(int)`, `equals(Object)` and `startsWith(String)` of a String whose content
    /// the engine holds ([`Obj::content`]), as the JDK's do, by its Javadoc: `charAt` out of range throws
    /// `StringIndexOutOfBoundsException`, `startsWith(null)` a `NullPointerException`, and `equals` is true of the
    /// very object, false of null and of any other class, and otherwise compares the lengths and every code unit.
    /// `None` for any other call, and for one whose String has no content, which stays the JDK call it was (a
    /// gap), unless what it lacks is a named limit ([`Obj::limit`]), which ends the path with no verdict.
    fn string_method(&mut self, path: &mut Path, o: usize, name: &str, descriptor: &str, args: &[Val]) -> Option<Step> {
        if name == "getBytes" && descriptor == "()[B" && args.is_empty() {
            if let Some(step) = self.observed_default_bytes(path, o) { return Some(step); }
        }
        if name == "equals" && descriptor == "(Ljava/lang/Object;)Z" {
            if let [Val::R(Some(other))] = args {
                if let Some(step) = self.separator_equals(path, o, *other) { return Some(step); }
            }
        }
        if let Err(stop) = self.resolve_separator(path, o) { return Some(Err(stop)); }
        if self.gap_mode == GapMode::Strict && name == "replace" && descriptor == "(Ljava/lang/CharSequence;Ljava/lang/CharSequence;)Ljava/lang/String;" {
            return self.replace_string_unit(path, o, args);
        }
        if !models_string_method(STRING, name, descriptor) {
            return None;
        }
        // `chars()` enters the model of its stream, which reads the String unit by unit as any caller does.
        if let Some((class, method, entry)) = crate::models::entry(STRING, name, descriptor) {
            return Some(self.call(path, class, method, entry, vec![Val::R(Some(o))]));
        }
        // A String already in this path's literal pool is its own canonical instance.
        // For any other receiver the process may have interned an equal string earlier.
        if name == "intern" {
            if !path.literals.iter().any(|(key, id)| *id == o && matches!(key, Literal::Str(_))) {
                return Some(unsupported("String.intern on a receiver not established as a canonical literal"));
            }
            self.push(path, Val::R(Some(o)));
            self.advance(path);
            return Some(Ok(None));
        }
        // `toString()` of a String is the String itself (its Javadoc), whatever the engine holds of its content.
        if name == "toString" {
            self.push(path, Val::R(Some(o)));
            self.advance(path);
            return Some(Ok(None));
        }
        // `equals` of a String a call taken as one function returned ([`ties`]), whose content is not computed: true
        // of the very object (the JDK's first test), and any value of another such String, which is the result of
        // a call whose inputs were not equal to this one's (where they were, the call returned this very object).
        let opaque = |obj: &Obj| obj.limit.as_deref() == Some(ties::ONE_FUNCTION_RESULT);
        if name == "equals" && opaque(&path.objects[o]) {
            if let [Val::R(Some(a))] = args {
                if *a == o || opaque(&path.objects[*a]) {
                    let truth = if *a == o { self.b.constant(1, 32) } else { let any = self.b.fresh(1); [any, vec![FALSE; 31]].concat() };
                    self.push(path, Val::I(truth));
                    self.advance(path);
                    return Some(Ok(None));
                }
            }
        }
        let limited = |obj: &Obj| obj.limit.clone().map(|why| unsupported(why));
        let Some(s) = path.objects[o].content().cloned() else { return limited(&path.objects[o]) };
        if strings::models(name, descriptor) || locale::models_string(name, descriptor) {
            return Some(self.string_method_on_content(path, o, &s, name, descriptor, args));
        }
        if name == "matches" && regex::models_string(name, descriptor) {
            return self.string_matches(path, &s, args);
        }
        if bytes::models_string(name, descriptor) {
            return self.string_bytes(path, &s, descriptor, args);
        }
        if regex::models_string(name, descriptor) {
            return Some(self.string_split(path, o, &s, args));
        }
        let zero = self.b.constant(0, 32);
        let truth = match (name, args) {
            ("length", _) => {
                self.push(path, Val::I(s.length));
                self.advance(path);
                return Some(Ok(None));
            }
            // s[0]*31^(n-1) + ... + s[n-1], in int arithmetic (String.hashCode's Javadoc): 0 for the empty String.
            ("hashCode", _) => {
                let mut hash = self.b.constant(0, 32);
                let five = self.b.constant(5, 32);
                for (i, cell) in s.cells.iter().enumerate() {
                    let here = self.b.constant(i as i64, 32);
                    let inside = self.b.ult(&here, &s.length);
                    let shifted = self.b.shl(&hash, &five);
                    let times31 = self.b.sub(&shifted, &hash);
                    let unit = self.b.extend_cell(&Type::Char, cell);
                    let next = self.b.add(&times31, &unit);
                    hash = self.b.ite_bits(inside, &next, &hash);
                }
                self.push(path, Val::I(hash));
                self.advance(path);
                return Some(Ok(None));
            }
            ("isEmpty", _) => self.b.eq(&s.length, &zero),
            ("charAt", [Val::I(index)]) => {
                let mut unit = s.cells.last().cloned().unwrap_or_else(|| self.b.constant(0, 16));
                for (i, cell) in s.cells.iter().enumerate().rev().skip(1) {
                    let here = self.b.constant(i as i64, 32);
                    let is = self.b.eq(index, &here);
                    unit = self.b.ite_bits(is, cell, &unit);
                }
                let unit = self.b.extend_cell(&Type::Char, &unit);
                let in_bounds = self.b.ult(index, &s.length);
                return Some(self.branch_throw(path, -in_bounds, "java/lang/StringIndexOutOfBoundsException", Val::I(unit)));
            }
            ("equals", [Val::R(other)]) => match *other {
                None => FALSE,
                Some(p) if p == o => TRUE,
                Some(p) if path.objects[p].class != STRING => FALSE,
                Some(p) => match path.objects[p].content().cloned() {
                    Some(t) => {
                        let lengths = self.b.eq(&s.length, &t.length);
                        let units = self.units_agree(&s, &t, &s.length);
                        self.b.and(lengths, units)
                    }
                    None => return limited(&path.objects[p]),
                },
            },
            ("startsWith", [Val::R(prefix)]) => match *prefix {
                None => return Some(self.raise(path, "java/lang/NullPointerException")),
                Some(p) => match path.objects[p].content().cloned() {
                    Some(t) => {
                        let fits = self.b.sle(&t.length, &s.length);
                        let units = self.units_agree(&s, &t, &t.length);
                        self.b.and(fits, units)
                    }
                    None => return limited(&path.objects[p]),
                },
            },
            _ => return Some(unsupported(format!("String.{name}{descriptor} with arguments {args:?}"))),
        };
        let (one, zero) = (self.b.constant(1, 32), self.b.constant(0, 32));
        let value = self.b.ite_bits(truth, &one, &zero);
        self.push(path, Val::I(value));
        self.advance(path);
        Some(Ok(None))
    }

    /// Whether two contents have the same code unit at every index below `upto` (the length of one of them, which
    /// the caller has made at most the other's): an index past either's cells is past `upto` too.
    fn units_agree(&mut self, s: &Array, t: &Array, upto: &Bits) -> Lit {
        let mut agree = Vec::new();
        for (i, (x, y)) in s.cells.iter().zip(&t.cells).enumerate() {
            let here = self.b.constant(i as i64, 32);
            let inside = self.b.ult(&here, upto);
            let same = self.b.eq(x, y);
            agree.push(self.b.or(-inside, same));
        }
        // Beyond the cells both have, `upto` must not reach.
        let common = self.b.constant(s.cells.len().min(t.cells.len()) as i64, 32);
        agree.push(self.b.sle(upto, &common));
        self.b.all(&agree)
    }

    /// The String a compiler-generated concatenation (`StringConcatFactory.makeConcatWithConstants`, or
    /// `makeConcat`) makes of its arguments: Strings (`null` as "null"), `char`s, `int`s, `short`s and `byte`s (their
    /// decimal digits, [`Engine::decimal`]), and the recipe's constants, with the content of each in order. A
    /// `long`, a floating-point number or a boolean converted, or a String with no content, makes one with no
    /// content (their formatting is outside the model), and one that could have more than
    /// [`MAX_STRING_CONTENT`] code units has none either, its limit named.
    fn concatenation(&mut self, path: &mut Path, bootstrap: Option<&crate::classfile::BootstrapMethod>, descriptor: &MethodDescriptor, args: Vec<Val>) -> Result<usize, Stop> {
        enum Piece {
            Units(Vec<u16>),
            Content(Array),
        }
        let opaque = |engine: &mut Self, path: &mut Path, limit: Option<String>| {
            let r = engine.alloc(path, STRING);
            path.objects[r].limit = limit;
            Ok(r)
        };
        let mut pieces = Vec::new();
        let mut args = args.into_iter().zip(&descriptor.params);
        let mut argument = |engine: &mut Self, path: &Path, pieces: &mut Vec<Piece>| -> Result<Option<Option<String>>, Stop> {
            let (v, t) = args.next().ok_or_else(|| Stop::Unsupported("a concatenation recipe with more arguments than its call site".into()))?;
            match (t, v) {
                (Type::Object(_), Val::R(None)) => pieces.push(Piece::Units("null".encode_utf16().collect())),
                (t, Val::R(Some(p))) if is_string(t) => match path.objects[p].content() {
                    Some(content) => pieces.push(Piece::Content(content.clone())),
                    None => return Ok(Some(path.objects[p].limit.clone())),
                },
                (Type::Char, Val::I(bits)) => {
                    let length = engine.b.constant(1, 32);
                    pieces.push(Piece::Content(Array { element: Type::Char, length, cells: vec![engine.b.trunc(&bits, 16)], refs: Vec::new() }));
                }
                (Type::Object(class), Val::R(Some(o))) if class == "java/lang/Character" => {
                    let Some(Val::I(unit)) = path.objects[o].fields.get("value") else {
                        return unsupported("String concatenation needs an initialized Character value");
                    };
                    pieces.push(Piece::Content(Array { element: Type::Char, length: engine.b.constant(1, 32), cells: vec![engine.b.trunc(unit, 16)], refs: Vec::new() }));
                }
                // An int, a short or a byte is converted as `Integer.toString` converts it (JLS §5.1.11).
                (Type::Int | Type::Short | Type::Byte, Val::I(bits)) => {
                    let (length, cells) = engine.decimal(&bits);
                    pieces.push(Piece::Content(Array { element: Type::Char, length, cells, refs: Vec::new() }));
                }
                _ => return Ok(Some(None)),
            }
            Ok(None)
        };
        // What leaves the content unknown, if anything: the first such piece's limit, if it has one.
        let mut unknown: Option<Option<String>> = None;
        let with_constants = bootstrap.filter(|b| b.method.member.owner == "java/lang/invoke/StringConcatFactory" && b.method.member.name == "makeConcatWithConstants");
        match with_constants {
            Some(b) => {
                let Some(recipe) = b.args.first().and_then(BootstrapArg::string_units) else { return unsupported("a concatenation with no recipe") };
                let mut constants = b.args[1..].iter();
                for &unit in recipe.iter() {
                    match unit {
                        1 => {
                            if let Some(why) = argument(self, path, &mut pieces)? {
                                unknown.get_or_insert(why);
                            }
                        }
                        2 => match constants.next() {
                            Some(c @ (BootstrapArg::Str(_) | BootstrapArg::Units(_))) => pieces.push(Piece::Units(c.string_units().expect("a String constant").into_owned())),
                            Some(BootstrapArg::Int(v)) => pieces.push(Piece::Units(v.to_string().encode_utf16().collect())),
                            Some(BootstrapArg::Long(v)) => pieces.push(Piece::Units(v.to_string().encode_utf16().collect())),
                            _ => {
                                unknown.get_or_insert(None);
                            }
                        },
                        unit => pieces.push(Piece::Units(vec![unit])),
                    }
                }
            }
            None => {
                for _ in 0..descriptor.params.len() {
                    if let Some(why) = argument(self, path, &mut pieces)? {
                        unknown.get_or_insert(why);
                    }
                }
            }
        }
        if let Some(limit) = unknown {
            return opaque(self, path, limit);
        }
        let most: usize = pieces.iter().map(|p| match p {
            Piece::Units(u) => u.len(),
            Piece::Content(c) => c.cells.len(),
        }).sum();
        if most > MAX_STRING_CONTENT {
            return opaque(self, path, Some(format!("a concatenation of up to {most} code units, beyond the own checker's content cap of {MAX_STRING_CONTENT}: a named limit, not a truncated String")));
        }
        // Each piece's units at its offset, the sum of the lengths before it; a cell no piece reaches is past the length.
        let mut length = self.b.constant(0, 32);
        let mut cells = vec![self.b.constant(0, 16); most];
        for piece in pieces {
            let content = match piece {
                Piece::Units(units) => {
                    let length = self.b.constant(units.len() as i64, 32);
                    Array { element: Type::Char, length, cells: units.iter().map(|&u| self.b.constant(i64::from(u), 16)).collect(), refs: Vec::new() }
                }
                Piece::Content(c) => c,
            };
            for (i, unit) in content.cells.iter().enumerate() {
                let here = self.b.constant(i as i64, 32);
                let present = self.b.ult(&here, &content.length);
                let at = self.b.add(&length, &here);
                for (j, cell) in cells.iter_mut().enumerate() {
                    let target = self.b.constant(j as i64, 32);
                    let is = self.b.eq(&at, &target);
                    let writes = self.b.and(present, is);
                    if writes != FALSE {
                        *cell = self.b.ite_bits(writes, unit, cell);
                    }
                }
            }
            length = self.b.add(&length, &content.length);
        }
        path.objects.push(Obj { array: Some(Array { element: Type::Char, length, cells, refs: Vec::new() }), ..Obj::new(STRING) });
        Ok(path.objects.len() - 1)
    }

    /// The path reaches a gap: it is recorded with where, and under strict the path ends there (`Some(End::Gap)`);
    /// under assume the caller goes on with the approximation (`None`).
    fn meet(&mut self, path: &Path, kind: GapKind, owner: &str, name: &str, descriptor: &str) -> Option<End> {
        let site = site(path.frames.last().expect("a frame"));
        let gap = Gap { kind, owner: owner.to_string(), name: name.to_string(), descriptor: descriptor.to_string() };
        if !path.loose {
            self.met_exactly.insert(gap.clone());
        }
        self.met.entry(gap).or_default().insert(site);
        (self.gap_mode.refuses() || !kind.assumable()).then_some(End::Gap)
    }

    /// The path reaches a gap a contract closes: recorded with where, for the verdict to say what it rests on.
    fn apply(&mut self, path: &Path, gap: Gap) {
        let site = site(path.frames.last().expect("a frame"));
        self.applied.entry(gap).or_default().insert(site);
    }

    /// A call of [`crate::gap_contracts::INTRINSICS`] from a contract's method: what bytecode cannot say.
    fn intrinsic(&mut self, path: &mut Path, name: &str, args: Vec<Val>) -> Step {
        match (name, args.as_slice()) {
            // The input is outside the contract's `assume:`: the gap is open, and met at the call the contract is
            // for, in the frame below the contract's method.
            ("open", [Val::I(index)]) => {
                let index = self.b.constant_value(index).ok_or_else(|| Stop::Unsupported("a contract's number is not a constant".into()))? as usize;
                let gap = self.contracts.iter().find(|(_, c)| c.contract.index == index).map(|(g, _)| g.clone()).ok_or_else(|| Stop::Unsupported(format!("no contract {index}")))?;
                let caller = path.frames.len().checked_sub(2).map(|i| path.frames[i].clone()).ok_or_else(|| Stop::Unsupported("a contract's method called from nowhere".into()))?;
                let assumable = gap.kind.assumable();
                if !path.loose {
                    self.met_exactly.insert(gap.clone());
                }
                self.met.entry(gap).or_default().insert(site(&caller));
                if self.gap_mode.refuses() || !assumable {
                    return Ok(Some(End::Gap));
                }
            }
            // The array's elements become any values: what the call wrote, which the assertion that follows
            // narrows. Its length is the length it had.
            ("havoc", [Val::R(Some(o))]) => {
                let Some(array) = path.objects[*o].as_array() else { return unsupported("a contract modifies an object that is not an array") };
                let width = cell_width(&array.element);
                let cells: Vec<Bits> = (0..array.cells.len()).map(|_| self.b.fresh(width)).collect();
                path.objects[*o].array.as_mut().expect("an array").cells = cells;
            }
            ("havoc", [Val::R(None)]) => return self.raise(path, "java/lang/NullPointerException"),
            // A primitive result: any value of the width, which the contract's method narrows to its type and its
            // assertion to what the contract states.
            ("anyInt", []) => {
                let v = self.b.fresh(32);
                self.push(path, Val::I(v));
            }
            ("anyLong", []) => {
                let v = self.b.fresh(64);
                self.push(path, Val::J(v));
            }
            // Either truth value, as the int a boolean is: no branch decides which.
            ("anyBoolean", []) => {
                let bit = self.b.fresh(1);
                let v = self.b.zext(&bit, 32);
                self.push(path, Val::I(v));
            }
            // No run of the call takes the path: what it returned does not satisfy the contract's assertion.
            ("infeasible", []) => return Ok(Some(End::Infeasible)),
            // A checked effect contract's writes, from the stub's frame ([`Effect`]): each field it writes holds the
            // parameter its assertion says, or any value of its primitive type; nothing else changes. Each write
            // passes [`Engine::keeps`] as the method's own would.
            ("effect", [Val::I(index)]) => {
                let index = self.b.constant_value(index).ok_or_else(|| Stop::Unsupported("an effect contract's number is not a constant".into()))? as usize;
                let effect = self.effects.get(index).cloned().ok_or_else(|| Stop::Unsupported(format!("no effect contract {index}")))?;
                let locals = path.frames.last().expect("the stub's frame").locals.clone();
                self.assumed.insert(format!("the effect contract of {}.{}{}, proved beside this check", effect.owner.replace('/', "."), effect.name, effect.descriptor));
                for write in &effect.writes {
                    let Some(Some(Val::R(Some(o)))) = locals.get(write.object).cloned() else {
                        return unsupported(format!("an effect contract of {}.{} writes a field of an object the engine does not hold as one", effect.owner.replace('/', "."), effect.name));
                    };
                    let value = match write.value {
                        Some(local) => locals.get(local).cloned().flatten().ok_or_else(|| Stop::Unsupported("an effect contract's value is no local of its stub".into()))?,
                        None => match write.descriptor.as_str() {
                            "J" => Val::J(self.b.fresh(64)),
                            "Z" => {
                                let bit = self.b.fresh(1);
                                Val::I(self.b.zext(&bit, 32))
                            }
                            "I" => Val::I(self.b.fresh(32)),
                            "B" | "S" => {
                                let v = self.b.fresh(if write.descriptor == "B" { 8 } else { 16 });
                                Val::I(self.b.sext(&v, 32))
                            }
                            "C" => {
                                let v = self.b.fresh(16);
                                Val::I(self.b.zext(&v, 32))
                            }
                            other => return unsupported(format!("an effect contract leaves the field {} of type {other} any value", write.field)),
                        },
                    };
                    // The gate the method's own putfield meets: a proof by induction and a write set rest on it.
                    self.keeps(path, Some(o), "writes a field of an object made before it was called")?;
                    let key = self.field_key(path, o, &write.owner, &write.field, &write.descriptor)?;
                    path.objects[o].fields.insert(key, value);
                }
            }
            // An induction hypothesis used where it says nothing ([`crate::summary`]): the proof does not go through.
            ("unproved", []) => {
                return unsupported("the induction does not go through: a recursive call is reached whose arguments the hypothesis does not cover (outside the property's assumption or its bounds, or the measure not below the call's own and at least zero)");
            }
            // Whether two objects are of one class, as `a.getClass() == b.getClass()` is on the JVM: a proof of a
            // contract against the JDK's bytecode ([`crate::contract_proving`]) checks the exception's exact class.
            ("sameClass", [Val::R(Some(a)), Val::R(Some(b))]) => {
                if let Some(&o) = [a, b].into_iter().find(|&&o| path.objects[o].assumed) {
                    return self.of_unknown_class(path, o, "sameClass");
                }
                let same = path.objects[*a].class == path.objects[*b].class;
                let v = self.b.constant(i64::from(same), 32);
                self.push(path, Val::I(v));
            }
            ("sameClass", [_, _]) => return self.raise(path, "java/lang/NullPointerException"),
            _ => return unsupported(format!("unknown intrinsic {name} of a contract")),
        }
        self.advance(path);
        Ok(None)
    }

    /// The path uses `class` in a way that initializes it (JVMS §5.5: `new`, `getstatic`, `putstatic`,
    /// `invokestatic`), from the instruction at the top frame: `None` when the class is initialized, or being
    /// initialized by an enclosing use, and the instruction goes on; otherwise what the instruction does instead,
    /// having pushed a `<clinit>` to run first (the instruction runs again when it returns), thrown
    /// `NoClassDefFoundError` for an erroneous class, or ended at a gap. The engine runs an application class's
    /// `<clinit>` when it is in the fragment ([`gaps::runs_initializer`]); any other is a `class-initializer` gap,
    /// which under assume, or closed by a contract that it throws nothing, is taken to have run. A JDK class is
    /// taken to be initialized already.
    fn initialise(&mut self, path: &mut Path, class: &str) -> Option<Step> {
        if !self.cp.checker_statics(class) {
            return None;
        }
        match self.initialise_class(path, class) {
            Ok(Initialising::Ready) => {
                debug_assert!(path.frames.last().expect("a frame").entered.is_empty());
                None
            }
            Ok(Initialising::Running) => Some(Ok(None)),
            Ok(Initialising::Erroneous) => Some(self.raise(path, "java/lang/NoClassDefFoundError")),
            Ok(Initialising::End(end)) => Some(Ok(Some(end))),
            Err(stop) => Some(Err(stop)),
        }
    }

    /// The procedure of JVMS §5.5 for `class`, from the top frame's instruction, resumed where it stopped each
    /// time a `<clinit>` it pushed returns.
    fn initialise_class(&mut self, path: &mut Path, class: &str) -> Result<Initialising, Stop> {
        let top = path.frames.len() - 1;
        match path.classes.get(class) {
            Some(ClassState::Done | ClassState::Assumed) => return Ok(Initialising::Ready),
            Some(ClassState::Erroneous) => return Ok(Initialising::Erroneous),
            // Being initialized by this thread, from an enclosing use: go on (step 3).
            Some(ClassState::InProgress) if !path.frames[top].entered.iter().any(|c| c == class) => return Ok(Initialising::Ready),
            // Begun by this instruction, which runs again: resume.
            Some(ClassState::InProgress) => {}
            None => {
                if !self.cp.checker_statics(class) {
                    return Ok(Initialising::Ready);
                }
                path.classes.insert(class.to_string(), ClassState::InProgress);
                path.frames[top].entered.push(class.to_string());
            }
        }
        let supers = match self.supers.get(class) {
            Some(s) => s.clone(),
            None => {
                let s = Rc::new(gaps::initialization_supers(self.cp, class));
                self.supers.insert(class.to_string(), s.clone());
                s
            }
        };
        for s in supers.iter() {
            match self.initialise_class(path, s)? {
                Initialising::Ready => {}
                other => return Ok(other),
            }
        }
        path.frames[top].entered.retain(|c| c != class);
        let Some(cf) = self.cp.checker_class(class) else {
            path.classes.insert(class.to_string(), ClassState::Done);
            return Ok(Initialising::Ready);
        };
        let replay_encoding = self.observed.get(class).and_then(|o| o.on.charset.as_ref())
            .is_some_and(|fact| fact.encoding.is_some());
        if self.is_observed(class) && !replay_encoding {
            if self.in_summary(path) {
                return unsupported(format!("the method initializes the class {}, whose initializer is observed, {}", class.replace('/', "."), self.result_only()));
            }
            self.initializes_in_frame(path, class)?;
            self.take_observed(path, class)?;
            path.classes.insert(class.to_string(), ClassState::Done);
            return Ok(Initialising::Ready);
        }
        if cf.method("<clinit>", "()V").is_none() {
            path.classes.insert(class.to_string(), ClassState::Done);
            return Ok(Initialising::Ready);
        }
        let gap = Gap { kind: GapKind::ClassInitializer, owner: class.to_string(), name: "<clinit>".into(), descriptor: "()V".into() };
        let runs = match self.runs.get(class) {
            Some(&r) => r,
            None => {
                let r = (self.gap_mode == GapMode::Strict && (self.cp.state_image_class(class).is_some() ||
                    (!self.contracts.contains_key(&gap) && (gaps::builds_static_objects(self.cp, &cf)
                        || self.cp.is_application(class) && gaps::builds_primitive_tables(&cf)))))
                    || gaps::runs_initializer(self.cp, class);
                self.runs.insert(class.to_string(), r);
                r
            }
        };
        if self.in_summary(path) {
            let (owner, name, _) = self.pure.as_ref().expect("in a summary");
            return unsupported(format!("{}.{name} initializes the class {}, {}", owner.replace('/', "."), class.replace('/', "."), self.result_only()));
        }
        self.initializes_in_frame(path, class)?;
        if runs || replay_encoding {
            self.call(path, class, "<clinit>", "()V", Vec::new())?;
            let init = path.frames.last_mut().expect("a frame");
            init.initializes = Some(class.to_string());
            init.in_initializer = true;
            return Ok(Initialising::Running);
        }
        if self.contracts.get(&gap).is_some_and(|k| k.how == Closing::Initialised) {
            self.apply(path, gap);
        } else if let Some(end) = self.meet(path, GapKind::ClassInitializer, class, "<clinit>", "()V") {
            return Ok(Initialising::End(end));
        }
        path.classes.insert(class.to_string(), ClassState::Assumed);
        Ok(Initialising::Ready)
    }

    /// A generated lemma stub obtains its symbolic result only after its guard holds. Its other arm calls
    /// the original method. Bind a concrete use to the actual caller instruction as well as the stub.
    fn record_integral_summary(&mut self, path: &Path) {
        let [.., caller, stub] = path.frames.as_slice() else { return };
        let Some(Insn::InvokeStatic(index)) = caller.code.insns.get(caller.at) else { return };
        let pc = caller.pc();
        let Ok(target) = caller.class.pool.member(*index) else { return };
        if !self.summaries.iter().any(|s| s.stub == stub.method && s.stub != crate::summary::HYPOTHESIS &&
            (s.owner.as_str(), s.name.as_str(), s.descriptor.as_str()) ==
            (target.owner.as_str(), target.name.as_str(), target.descriptor.as_str())) { return }
        let Some((params, _)) = target.descriptor.strip_prefix('(').and_then(|d| d.split_once(')')) else { return };
        if !params.bytes().all(|c| matches!(c, b'I' | b'J' | b'Z' | b'C' | b'B' | b'S')) { return }
        let values: Option<Vec<i64>> = stub.locals.iter().flatten().take(params.len()).map(|v| match v {
            Val::I(bits) | Val::J(bits) => self.b.constant_value(bits),
            _ => None,
        }).collect();
        let Some(values) = values.filter(|v| v.len() == params.len()) else { return };
        let args = values.iter().map(i64::to_string).collect::<Vec<_>>().join(",");
        let entry = format!("{}#{}{}", target.owner.replace('/', "."), target.name, target.descriptor);
        let site = format!("{}#{}@{pc}", caller.class.name.replace('/', "."), caller.method);
        let text = format!("The proved summary of {entry} supplied the result for ({args}) at {site}");
        self.assumption_ids.insert(text.clone(), format!("summary-use:{entry}:{site}:{args}"));
        self.assumed.insert(text);
    }

    /// Purity and closed-frame checks before reading `declaring.name` (`getstatic` or `Field.get(null)`).
    pub(super) fn check_static_field_read(&self, path: &Path, declaring: &str, name: &str, descriptor: &str) -> Result<(), Stop> {
        if declaring != crate::harness::expr::CLAIM_CLASS
            && self.cp.checker_statics(declaring)
            && !self.final_field(declaring, name, descriptor)
            && path.classes.get(declaring) != Some(&ClassState::InProgress)
        {
            self.reads(path, || format!("reads the static field {}.{}", declaring.replace('/', "."), name))?;
        }
        if self.in_closed_frame(path)
            && declaring != crate::harness::expr::CLAIM_CLASS
            && self.cp.checker_statics(declaring)
            && !self.constant_field(declaring, name)
        {
            self.reads(path, || {
                format!(
                    "reads the static field {}.{}, which its class's initializer computed in the state it ran in (it is no constant)",
                    declaring.replace('/', "."),
                    name
                )
            })?;
        }
        Ok(())
    }

    /// The value of the static field `name` that `declaring`, an application class, declares, once the class is
    /// initialized: what the path wrote, else its `ConstantValue`, else zero or null. `None` for a JDK class, read
    /// by [`Engine::get_static`]. A class taken to be initialized has only its constants.
    pub(super) fn application_static(&mut self, path: &mut Path, declaring: &str, name: &str, descriptor: &str) -> Option<Result<Val, Stop>> {
        if !self.cp.checker_statics(declaring) {
            return None;
        }
        if path.classes.get(declaring) == Some(&ClassState::Assumed) {
            return Some(self.get_static(declaring, name, descriptor));
        }
        if let Some(v) = path.statics.get(&(declaring.to_string(), name.to_string())) {
            return Some(Ok(v.clone()));
        }
        if let Some(refused) = self.unheld_static(path, declaring, name) {
            return Some(unsupported(refused));
        }
        let constant = self.cp.checker_class(declaring).and_then(|cf| {
            let field = cf.field(name).filter(|f| f.is_static())?;
            let attr = field.attributes.iter().find(|a| a.name == "ConstantValue").filter(|a| a.data.len() == 2)?;
            cf.pool.loadable(u16::from_be_bytes([attr.data[0], attr.data[1]])).ok()
        });
        Some(match constant {
            Some(BootstrapArg::Int(v)) => Ok(Val::I(self.b.constant(i64::from(v), 32))),
            Some(BootstrapArg::Long(v)) => Ok(Val::J(self.b.constant(v, 64))),
            Some(loaded @ (BootstrapArg::Str(_) | BootstrapArg::Units(_))) => {
                let units = loaded.string_units().expect("a String constant").into_owned();
                let o = self.literal(path, Literal::Str(units), "java/lang/String");
                Ok(Val::R(Some(o)))
            }
            Some(BootstrapArg::Float(v)) => Ok(Val::I(self.b.constant(i64::from(v.to_bits()), 32))),
            Some(BootstrapArg::Double(v)) => Ok(Val::J(self.b.constant(v.to_bits() as i64, 64))),
            Some(_) => unsupported("invalid ConstantValue field attribute"),
            None => self.default_value(descriptor),
        })
    }

    /// The object a string or class literal is on this path: made at its first load, a string with its content.
    fn literal(&mut self, path: &mut Path, literal: Literal, class: &str) -> usize {
        if let Some(&o) = path.literals.get(&literal) {
            return o;
        }
        let o = match &literal {
            Literal::Str(units) => {
                let units = units.clone();
                self.string(path, &units)
            }
            Literal::Charset(field) if self.cp.charset_name_literal(field).is_some() => {
                self.alloc(path, &format!("sun/nio/cs/{field}"))
            }
            Literal::Class(_) | Literal::PrimitiveClass(_) | Literal::Loader { .. } | Literal::Logger(_) | Literal::Charset(_) | Literal::Locale(_) | Literal::Level(_) | Literal::Thread | Literal::EmptyMap => self.alloc(path, class),
            Literal::Truth(truth) => {
                let o = self.alloc(path, class);
                path.objects[o].fields.insert("value".into(), Val::I(self.b.constant(i64::from(*truth), 32)));
                o
            }
            Literal::CollectionsEmptyList | Literal::CollectionsEmptySet | Literal::HashSetPresent | Literal::JavaLangAccess(_) | Literal::RawMemory | Literal::BasicBase64Decoder | Literal::BasicBase64Encoder | Literal::Unsafe | Literal::LookupOf(_) | Literal::Runtime | Literal::IgnoringCase => self.alloc(path, class),
            Literal::LineSeparator => {
                let o = self.alloc(path, STRING);
                path.objects[o].limit = Some(runtime::LINE_SEPARATOR.into());
                o
            }
            Literal::EmptySuppressedArray | Literal::ListEmptyStorage(_) => {
                let o = self.alloc(path, class);
                let element = if literal == Literal::EmptySuppressedArray { throwables::THROWABLE } else { "java/lang/Object" };
                path.objects[o].array = Some(Array { element: Type::object(element), length: self.b.constant(0, 32), cells: Vec::new(), refs: Vec::new() });
                o
            }
            Literal::CachedIntegral(_, n) => {
                let o = self.alloc(path, class);
                let value = i64::from(*n);
                let word = if class == "java/lang/Long" { Val::J(self.b.constant(value, 64)) } else { Val::I(self.b.constant(value, 32)) };
                path.objects[o].fields.insert("value".into(), word);
                o
            }
            Literal::SmallMagnitude(n) => {
                let o = self.alloc(path, class);
                let cells: Vec<Bits> = if *n == 0 { Vec::new() } else { vec![self.b.constant(i64::from(*n), 32)] };
                path.objects[o].array = Some(Array { element: Type::Int, length: self.b.constant(cells.len() as i64, 32), cells, refs: Vec::new() });
                o
            }
            Literal::SmallInteger(n) => {
                let magnitude = self.literal(path, Literal::SmallMagnitude(n.unsigned_abs()), "[I");
                let o = self.alloc(path, class);
                let number = |n: i32| Val::I(self.b.constant(i64::from(n), 32));
                // The four it computes when first asked are not computed yet, or are what computing them gives.
                let fields = [("signum", number(n.signum())), ("mag", Val::R(Some(magnitude))), ("bitCountPlusOne", number(0)), ("bitLengthPlusOne", number(0)), ("lowestSetBitPlusTwo", number(0)), ("firstNonzeroIntNumPlusTwo", number(0))];
                path.objects[o].fields.extend(fields.map(|(name, value)| (name.to_string(), value)));
                o
            }
            Literal::SmallIntegers(positive) => {
                let sign = if *positive { 1 } else { -1 };
                let refs = std::iter::once(Val::R(None)).chain((1..=runtime::SMALL_INTEGERS).map(|n| Val::R(Some(self.literal(path, Literal::SmallInteger(sign * n), runtime::BIG_INTEGER))))).collect();
                let o = self.alloc(path, class);
                path.objects[o].array = Some(Array { element: Type::object(runtime::BIG_INTEGER), length: self.b.constant(i64::from(runtime::SMALL_INTEGERS) + 1, 32), cells: Vec::new(), refs });
                o
            }
            Literal::AsciiBoxes => {
                let class = "java/lang/Character";
                let refs = (0..=127).map(|i| Val::R(Some(self.literal(path, Literal::CachedIntegral(class, i), class)))).collect();
                let o = self.alloc(path, "[Ljava/lang/Character;");
                path.objects[o].array = Some(Array { element: Type::object(class), length: self.b.constant(128, 32), cells: Vec::new(), refs });
                o
            }
        };
        path.literals.insert(literal, o);
        o
    }

    /// A new String of these code units.
    fn string(&mut self, path: &mut Path, units: &[u16]) -> usize {
        let length = self.b.constant(units.len() as i64, 32);
        let cells = units.iter().map(|&u| self.b.constant(i64::from(u), 16)).collect();
        path.objects.push(Obj { array: Some(Array { element: Type::Char, length, cells, refs: Vec::new() }), ..Obj::new(STRING) });
        path.objects.len() - 1
    }

    /// The key the instance field `owner.name:descriptor` has in object `o`: its name, unless a subclass along the
    /// object's class declares the name again ([`ClassPath::field_key`]), as the interpreter keys it.
    fn field_key(&mut self, path: &Path, o: usize, owner: &str, name: &str, descriptor: &str) -> Result<String, Stop> {
        if Self::fixed_zone_object(path,o) {
            return unsupported(format!("the internal field {owner}.{name} is outside the qualified public fixed-offset zone operations"));
        }
        if name == "threadLocalHashCode" && path.objects[o].fields.contains_key(thread_locals::FRESH)
            && self.cp.resolve_field(owner, name, descriptor).as_deref() == Some("java/lang/ThreadLocal") {
            return unsupported("the VM-assigned internal hash of a fresh ThreadLocal key");
        }
        if path.objects[o].fields.contains_key(jar_resources::RESOURCE) {
            return unsupported(format!("the classpath resource does not supply its private field {name}"));
        }
        if path.objects[o].fields.contains_key(class_tables::TABLE) {
            return unsupported(format!("the class lookup table does not supply its internal field {name}"));
        }
        if path.objects[o].fields.contains_key(observed::WEAK_NULLS) {
            return unsupported(format!("the observed WeakHashMap does not supply its internal field {name}"));
        }
        if path.objects[o].fields.contains_key(observed::LOOKUP_MAP) {
            return unsupported(format!("the observed lookup table does not supply its internal field {name}"));
        }
        if path.objects[o].fields.contains_key(observed::ATOMIC_REF)
            && (owner, name, descriptor) != ("java/util/concurrent/atomic/AtomicReference", "value", "Ljava/lang/Object;") {
            return unsupported(format!("the observed atomic reference does not supply its internal field {name}"));
        }
        if owner == throwables::THROWABLE && name == "suppressedExceptions" && descriptor == "Ljava/util/List;" {
            return Ok(throwables::SUPPRESSED.into());
        }
        let class = &path.objects[o].class;
        // Observed enum constants carry their own fields and the two verified bootstrap getters.
        // A private field added by a JDK (for example its cached hash) has no observed value.
        if (self.is_observed(class) || self.observed.values().any(|o| o.joint_fields.as_ref().is_some_and(|m| m.contains_key(class)))) && self.cp.is_subtype(class, crate::observed::ENUM) {
            let declaring = self.cp.resolve_field(owner, name, descriptor).ok_or_else(|| Stop::Unsupported(format!("no field {}.{name}", owner.replace('/', "."))))?;
            if declaring == crate::observed::ENUM && !matches!((name, descriptor), ("name", "Ljava/lang/String;") | ("ordinal", "I")) {
                return unsupported(format!("reads or writes java.lang.Enum.{name}, outside the observed state of {}", class.replace('/', ".")));
            }
            return Ok(self.cp.field_key(class, &declaring, name));
        }
        // The active model's own bytecode can access representation fields absent from the JDK class.
        // A subclass declaring the same name still has a distinct field.
        if let Some(frame) = path.frames.last().filter(|f| f.class.name == owner && self.cp.runs_model(owner)) {
            if frame.class.fields.iter().any(|f| !f.is_static() && f.name == name && f.descriptor == descriptor) {
                return Ok(self.cp.field_key(class, owner, name));
            }
        }
        let hides = match self.hides.get(class) {
            Some(&h) => h,
            None => {
                let h = self.cp.hides_fields(class);
                self.hides.insert(class.clone(), h);
                h
            }
        };
        if !hides {
            return Ok(name.to_string());
        }
        let declaring = self.cp.resolve_field(owner, name, descriptor).ok_or_else(|| Stop::Unsupported(format!("no field {}.{name}", owner.replace('/', "."))))?;
        Ok(self.cp.field_key(class, &declaring, name))
    }

    fn default_value(&self, descriptor: &str) -> Result<Val, Stop> {
        Ok(match Type::parse(descriptor).map_err(|e| Stop::Unsupported(e.to_string()))? {
            Type::Long | Type::Double => Val::J(self.b.constant(0, 64)),
            Type::Object(_) | Type::Array(_) => Val::R(None),
            _ => Val::I(self.b.constant(0, 32)),
        })
    }

    fn get_static(&mut self, owner: &str, name: &str, descriptor: &str) -> Result<Val, Stop> {
        // A JDK constant javac did not inline (none in practice: these are compile-time constants).
        let known: Option<Val> = match (owner, name) {
            ("java/lang/Integer", "MAX_VALUE") => Some(Val::I(self.b.constant(i64::from(i32::MAX), 32))),
            ("java/lang/Integer", "MIN_VALUE") => Some(Val::I(self.b.constant(i64::from(i32::MIN), 32))),
            ("java/lang/Long", "MAX_VALUE") => Some(Val::J(self.b.constant(i64::MAX, 64))),
            ("java/lang/Long", "MIN_VALUE") => Some(Val::J(self.b.constant(i64::MIN, 64))),
            _ => None,
        };
        if let Some(v) = known {
            return Ok(v);
        }
        // An application constant with a ConstantValue attribute (a static final primitive initialised by a
        // literal); any other static is state the engine does not model.
        let Ok(Some(class)) = self.cp.bytecode(owner) else { return unsupported(format!("reads static field {}.{name}", owner.replace('/', "."))) };
        let Some(field) = class.field(name).filter(|f| f.is_static()) else { return unsupported(format!("reads static field {}.{name}", owner.replace('/', "."))) };
        let Some(attr) = field.attributes.iter().find(|a| a.name == "ConstantValue").filter(|a| a.data.len() == 2) else {
            return unsupported(format!("reads static field {}.{name}, which is not a compile-time constant", owner.replace('/', ".")));
        };
        let index = u16::from_be_bytes([attr.data[0], attr.data[1]]);
        Ok(match (class.pool.loadable(index), Type::parse(descriptor)) {
            (Ok(BootstrapArg::Int(v)), _) => Val::I(self.b.constant(i64::from(v), 32)),
            (Ok(BootstrapArg::Long(v)), _) => Val::J(self.b.constant(v, 64)),
            (Ok(BootstrapArg::Double(v)), Ok(Type::Double)) => Val::J(self.b.constant(v.to_bits() as i64, 64)),
            (Ok(BootstrapArg::Float(v)), Ok(Type::Float)) => Val::I(self.b.constant(i64::from(v.to_bits()), 32)),
            _ => return unsupported(format!("reads static field {}.{name}", owner.replace('/', "."))),
        })
    }

    fn pop_args(&self, path: &mut Path, count: usize) -> Result<Vec<Val>, Stop> {
        let mut args = Vec::with_capacity(count);
        for _ in 0..count {
            args.push(self.pop(path)?);
        }
        args.reverse();
        Ok(args)
    }

    /// An `invokestatic` of `member` from the class `caller`, its arguments on the stack: an application method or
    /// a model's is called, a JDK method the engine models is computed, and any other is a gap or refused. A
    /// lambda's call of the method it stands for comes here too ([`Engine::lambda_call`]).
    fn invoke_static(&mut self, path: &mut Path, caller: &str, member: &crate::classfile::MemberRef) -> Step {
        if let Some(step) = self.boundary(path, caller, member, None) { return step; }
        self.one_box_for_several(path, member, true);
        if let Some(step) = self.field_handle_factory(path, caller, member) { return step; }
        if let Some(step) = self.clock_instant(path, member) { return step; }
        if let Some(step) = self.platform_memory(path, member, None) { return step; }
        if let Some(step) = self.default_charset(path, member) { return step; }
        if caller == crate::harness::expr::CLAIM_CLASS && member.owner == crate::gap_contracts::INTRINSICS
            && matches!(member.name.as_str(), "anyInt" | "anyLong" | "anyBoolean") {
            self.record_integral_summary(path);
        }
        if let Some(provider) = self.cp.data_stream_access(caller, &path.frames.last().expect("a frame").method, member) {
            let access = self.literal(path, Literal::JavaLangAccess(provider.clone()), &provider);
            self.push(path, Val::R(Some(access)));
            self.advance(path);
            return Ok(None);
        }
        if caller == crate::models::CONCURRENT_MAP && member.owner == caller && member.name == "casTabAt"
            && member.descriptor == "([Ljava/util/concurrent/ConcurrentHashMap$Node;ILjava/util/concurrent/ConcurrentHashMap$Node;Ljava/util/concurrent/ConcurrentHashMap$Node;)Z"
            && !self.cp.runs_model(caller) && self.cp.known_concurrent_table() {
            return self.concurrent_slot_cas(path);
        }
        // The selected single-threaded image stores the reference with release ordering.
        // Its offset calculation is an ordinary array index only on this typed, in-bounds path.
        if caller == crate::models::CONCURRENT_MAP && member.owner == caller && member.name == "setTabAt"
            && member.descriptor == "([Ljava/util/concurrent/ConcurrentHashMap$Node;ILjava/util/concurrent/ConcurrentHashMap$Node;)V"
            && !self.cp.runs_model(caller) && self.cp.known_concurrent_table() {
            let stack = &path.frames.last().expect("a frame").stack;
            if let [.., Val::R(Some(o)), Val::I(index), Val::R(update)] = stack.as_slice() {
                let (o, index) = (*o, index.clone());
                let node = "java/util/concurrent/ConcurrentHashMap$Node";
                if path.objects[o].class == "[Ljava/util/concurrent/ConcurrentHashMap$Node;"
                    && update.is_none_or(|r| self.cp.is_subtype(&path.objects[r].class, node))
                    && self.table_index(path, o, &index)? {
                    return self.array_insn(path, &Insn::ArrayStore(ArrayKind::Ref));
                }
            }
            return unsupported("ConcurrentHashMap.setTabAt requires an in-bounds Node array slot and a compatible value");
        }
        if self.cp.concurrent_table_read(&member.owner, &member.name, &member.descriptor) {
            let stack = &path.frames.last().expect("a frame").stack;
            if let [.., Val::R(Some(o)), Val::I(index)] = stack.as_slice() {
                let (o, index) = (*o, index.clone());
                if path.objects[o].class == "[Ljava/util/concurrent/ConcurrentHashMap$Node;" && self.table_index(path, o, &index)? {
                    return self.array_insn(path, &Insn::ArrayLoad(ArrayKind::Ref));
                }
            }
            return unsupported("ConcurrentHashMap.tabAt requires an in-bounds index on a Node array");
        }
        let descriptor = MethodDescriptor::parse(&member.descriptor).map_err(|e| Stop::Unsupported(e.to_string()))?;
        if caller == "jdk/internal/util/Preconditions" && member.owner == caller && member.name == "outOfBoundsCheckIndex"
            && member.descriptor == "(Ljava/util/function/BiFunction;II)Ljava/lang/RuntimeException;" {
            let stack = &path.frames.last().expect("a frame").stack;
            let bound = path.statics.get(&("java/nio/Buffer".into(), "IOOBE_FORMATTER".into()));
            if matches!((stack.as_slice(), bound), ([.., Val::R(Some(actual)), Val::I(_), Val::I(_)], Some(Val::R(Some(known)))) if actual == known)
                && self.cp.plain_buffer_formatter() {
                // The image-qualified adapter discards the formatting result. Execute its real exception constructor.
                let loaded = self.cp.load("java/nio/Buffer$1").ok().flatten().filter(|l| l.origin == crate::classpath::Origin::Jdk).ok_or_else(|| Stop::Unsupported("missing NIO index formatter".into()))?;
                let body = loaded.class.method("apply", "(Ljava/lang/String;)Ljava/lang/IndexOutOfBoundsException;").cloned()
                    .ok_or_else(|| Stop::Unsupported("missing NIO index exception factory".into()))?;
                self.pop_args(path, 3)?;
                let r = self.alloc(path, &loaded.class.name);
                return self.enter_method(path, "java/nio/Buffer$1", loaded.class, body, vec![Val::R(Some(r)), Val::R(None)]);
            }
        }
        // Where a version of a pair begins ([`crate::pairing`]): it starts as if it ran alone. What a run can leave
        // for a later one is the static fields, the classes' initialization and the default locale, which the
        // engine holds in the path's statics; every other object is reached through them or through the call's
        // own arguments, which are each version's own. The pair's own class stays initialized.
        if self.previous.is_some() && caller == crate::pairing::CLASS && member.owner == crate::pairing::CLASS && (member.name.as_str(), member.descriptor.as_str()) == (crate::pairing::FRESH, "()V") {
            path.statics.clear();
            path.classes.retain(|c, _| c == crate::pairing::CLASS);
            // Nor is it past the other's summarized loops: a computed index into a large array is followed again
            // until it passes one of its own, so that its run is the other's where both run the same ([`ties`]).
            path.loose = false;
            path.summarized = Default::default();
            self.advance(path);
            return Ok(None);
        }
        if self.cp.enum_universe_lookup(&member.owner, &member.name, &member.descriptor) {
            return self.enum_universe(path);
        }
        if member.owner == "java/lang/Enum" && member.name == "valueOf"
            && member.descriptor == "(Ljava/lang/Class;Ljava/lang/String;)Ljava/lang/Enum;"
            && self.previous.is_none() && self.pure.is_none() && self.frame.is_none() && self.cp.enum_lookup_image() {
            return self.enum_by_name(path);
        }
        if self.cp.is_map_image(&path.frames.last().expect("a frame").class) {
            if let Some((cf, m)) = self.cp.map_image_method(&member.owner, &member.name, &member.descriptor).filter(|(_, m)| m.is_static()) {
                let args = self.pop_args(path, descriptor.params.len())?;
                return self.enter_method(path, &member.owner, cf, m, args);
            }
        }
        // A model only for JBMC's class path that the checker runs all the same ([`ClassPath::checker_runs`]:
        // `List.of`, `List.copyOf` and the immutable lists' helpers) is called as an application method, unless
        // no evidence record samples the call (`List.toArray`, for example), which is then the JDK call it names
        // ([`gaps::outside_the_list_records`]).
        let runs_model = !self.cp.is_application(&member.owner) && self.cp.checker_runs(&member.owner) && self.cp.checker_method(&member.owner, &member.name, &member.descriptor).is_some_and(|(cf, m)| self.cp.checker_runs(&cf.name) && m.code.is_some() && !gaps::outside_the_list_records(caller, &cf.name, &member.name, &member.descriptor));
        if runs_model || (self.cp.is_application(&member.owner) && member.owner != crate::gap_contracts::INTRINSICS) {
            // The class that declares the method is initialized first (JVMS §5.5), the arguments still on
            // the stack, so that the instruction can run again once its initializer returns.
            let declaring = if runs_model { self.cp.checker_method(&member.owner, &member.name, &member.descriptor).map(|(cf, _)| cf.name.clone()) } else { self.cp.bytecode_method(&member.owner, &member.name, &member.descriptor).map(|(cf, _)| cf.name.clone()) }.unwrap_or_else(|| member.owner.clone());
            if let Some(step) = self.initialise(path, &declaring) {
                return step;
            }
            if let Some(step) = self.zone_offset(path, member) {
                return step;
            }
            // A summary of the method, or the hypothesis of its own proof, in place of a call that is neither the
            // harness's nor the claim's ([`Summary`]).
            let summary = self.summaries.iter().find(|s| s.owner == member.owner && s.name == member.name && s.descriptor == member.descriptor).map(|s| s.stub.clone());
            // Not while any class is still being initialized: the lemma was proved of classes initialized, and a
            // final field it reads, of its method's class or of any other (a superclass whose initializer calls
            // it, a class its assumption reads), may not be written yet. The call then runs as written.
            let initialized = !path.classes.values().any(|s| *s == ClassState::InProgress);
            if let Some(stub) = summary.filter(|_| initialized && caller != crate::harness::expr::CLAIM_CLASS && caller != path.frames[0].class.name) {
                if let Some(step) = self.initialise(path, crate::harness::expr::CLAIM_CLASS) {
                    return step;
                }
                let args = self.pop_args(path, descriptor.params.len())?;
                return self.call(path, crate::harness::expr::CLAIM_CLASS, &stub, &member.descriptor, args);
            }
            // In a pair of versions, a call of a static method both share, as one function of both ([`ties`]).
            if let Some(step) = self.call_as_one_function(path, caller, member, &descriptor, None) {
                return step;
            }
            let args = self.pop_args(path, descriptor.params.len())?;
            return self.call(path, &member.owner, &member.name, &member.descriptor, args);
        }
        if member.owner == "java/util/Arrays" && member.name == "fill" && !member.interface
            && self.cp.bootstrap_method(&member.owner, &member.name, &member.descriptor).is_some_and(|(_, m)| m.is_static()) {
            return self.fill_array(path, &descriptor.params);
        }
        if arraycopy::is_call(&member.owner, &member.name, &member.descriptor) {
            return self.array_copy(path);
        }
        if caller == "java/nio/ByteOrder" && self.cp.state_image_class(caller).is_some()
            && (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str())
                == ("jdk/internal/misc/Unsafe", "getUnsafe", "()Ljdk/internal/misc/Unsafe;") {
            let frame = path.frames.last().expect("a frame");
            if frame.method == "<clinit>" && matches!(frame.code.insns.get(frame.at + 1), Some(Insn::InvokeVirtual(i)) if
                frame.class.pool.member(*i).is_ok_and(|m| m.owner == member.owner && m.name == "isBigEndian" && m.descriptor == "()Z")) {
                // These adjacent instructions in the bootstrap image observe precisely one machine bit.
                let value = path.statics.entry(("<VM>".into(), "isBigEndian".into())).or_insert_with(|| {
                    let bit = self.b.var(); Val::I(self.b.zext(&vec![bit], 32))
                }).clone();
                path.unbound_platform_value = Some("the VM's native byte order");
                self.push(path, value);
                self.advance(path);
                self.advance(path);
                return Ok(None);
            }
        }
        // The JDK's methods and the intrinsics take known references, but for a call that only stores the
        // reference ([`locale::takes_a_choice`]).
        if !locale::takes_a_choice(&member.owner, &member.name, &member.descriptor) {
            for depth in 0..descriptor.params.len() {
                if let Some(step) = self.concrete_ref(path, depth) {
                    return step;
                }
            }
        }
        let args = self.pop_args(path, descriptor.params.len())?;
        if let Some(step) = self.checked_range(path, member, &args) { return step; }
        if (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str()) == ("java/lang/Character", "toUpperCase", "(C)C")
            && self.cp.has_jdk() {
            if let [Val::I(c)] = args.as_slice() {
                let unit = self.b.trunc(c, 16);
                let ascii = self.b.ult(&unit, &self.b.constant(128, 16));
                let mut outside = path.cond.clone();
                outside.push(-ascii);
                // The selected JDK remains authoritative for all non-ASCII cases.
                if ascii == TRUE || (ascii != FALSE && !self.solve(&outside)?) {
                    let below = self.b.ult(&unit, &self.b.constant(97, 16));
                    let above = self.b.ult(&self.b.constant(122, 16), &unit);
                    let lower = self.b.and(-below, -above);
                    let mut result = unit;
                    result[5] = self.b.and(result[5], -lower);
                    self.push(path, Val::I(self.b.zext(&result, 32)));
                    self.advance(path);
                    return Ok(None);
                }
            }
        }
        if member.owner == byte_views::HANDLES && member.name == "arrayElementVarHandle"
            && member.descriptor == "(Ljava/lang/Class;)Ljava/lang/invoke/VarHandle;" && !member.interface
            && self.gap_mode == GapMode::Strict && self.contracts.is_empty() && self.cp.reference_array_handle_image() {
            return self.reference_array_handle(path, &args);
        }
        if member.owner == byte_views::HANDLES && member.name == "byteArrayViewVarHandle" && member.descriptor == byte_views::FACTORY
            && self.gap_mode == GapMode::Strict && self.contracts.is_empty() && self.cp.byte_array_view_image() {
            return self.byte_view_factory(path, &args);
        }
        if caller == "java/io/PrintWriter" && path.frames.last().is_some_and(|f| f.method == "<clinit>")
            && self.gap_mode == GapMode::Strict {
            if let Some(field) = self.cp.print_writer_access_field(member) {
                self.keeps(path, None, "registers the JDK PrintWriter access object")?;
                path.statics.insert((member.owner.clone(), field), args[0].clone());
                self.advance(path);
                return Ok(None);
            }
        }
        if caller == throwables::THROWABLE && member.owner == "java/util/Objects" && self.cp.throwable_image_method(&member.owner, &member.name, &member.descriptor).is_some() {
            return self.call(path, &member.owner, &member.name, &member.descriptor, args);
        }
        if member.owner == crate::gap_contracts::INTRINSICS {
            return self.intrinsic(path, &member.name, args);
        }
        // A JDK call that enters a model by the model's own method (`Arrays.stream`, [`crate::models::entry`]).
        if self.gap_mode == GapMode::Strict && member.owner == "java/util/Arrays" && member.name == "asList" {
            if let Some((cf, method)) = self.cp.library_image_method(&member.owner, &member.name, &member.descriptor) {
                return self.enter_method(path, &member.owner, cf, method, args);
            }
        }
        if let Some((class, method, entry)) = crate::models::entry(&member.owner, &member.name, &member.descriptor) {
            return self.call(path, class, method, entry, args);
        }
        // A JDK class the tool models (Character.digit, say) runs as bytecode here too, so that the
        // engine and the interpreter that replays its witnesses agree on it.
        if self.cp.model(&member.owner).is_some() && self.cp.bytecode_method(&member.owner, &member.name, &member.descriptor).is_some_and(|(_, m)| m.code.is_some()) {
            return self.call(path, &member.owner, &member.name, &member.descriptor, args);
        }
        // `String.valueOf(Object)` of a String is the String itself (its `toString()` is itself), and of null the
        // interned "null". On an exact application object the JDK body dispatches to its real
        // toString implementation, including overrides on individual enum constants.
        if (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str()) == (STRING, "valueOf", "(Ljava/lang/Object;)Ljava/lang/String;") {
            if let [Val::R(object)] = args.as_slice() {
                let value = match *object {
                    Some(o) if path.objects[o].class == STRING => Some(o),
                    Some(o) if self.application_string_callback(path, o)
                        || (self.gap_mode == GapMode::Strict && !path.objects[o].assumed && !path.objects[o].unknown
                            && (path.objects[o].class == strings::BUILDER
                                || (self.cp.state_image_class(&path.objects[o].class).is_some()
                                    && self.cp.checker_method(&path.objects[o].class, "toString", "()Ljava/lang/String;")
                                        .is_some_and(|(cf, m)| self.cp.checker_runs(&cf.name) && m.code.is_some())))) => {
                        if let Some((cf, m)) = self.cp.library_image_method(STRING, "valueOf", &member.descriptor) {
                            return self.enter_method(path, STRING, cf, m, args);
                        }
                        None
                    }
                    Some(o) if path.objects[o].class == "java/lang/Character" && path.objects[o].fields.contains_key("value")
                        && self.cp.numeric_image_method("java/lang/Character", "toString", "()Ljava/lang/String;").is_some() => {
                        return self.call(path, "java/lang/Character", "toString", "()Ljava/lang/String;", vec![Val::R(Some(o))]);
                    }
                    None => Some(self.literal(path, Literal::Str("null".encode_utf16().collect()), STRING)),
                    Some(_) => None,
                };
                if let Some(value) = value {
                    self.push(path, Val::R(Some(value)));
                    self.advance(path);
                    return Ok(None);
                }
            }
        }
        let treatment = gaps::jdk_static_call(&member.owner, &member.name, &member.descriptor);
        if let JdkCall::Gap(kind) = treatment {
            let gap = Gap { kind, owner: member.owner.clone(), name: member.name.clone(), descriptor: member.descriptor.clone() };
            if let Some(Closure { how: Closing::Stub { method, descriptor: stub, .. }, .. }) = self.contracts.get(&gap).cloned() {
                self.apply(path, gap);
                return self.call(path, crate::gap_contracts::CLASS, &method, &stub, args);
            }
        }
        if self.gap_mode == GapMode::Strict && !member.interface
            && crate::legacy_text::form_method(&member.owner, &member.name, &member.descriptor)
            && self.cp.legacy_text()
        {
            if let Some(step) = self.form_text(path, &args, member.name == "encode") { return step; }
        }
        if member.owner == "java/util/Base64" {
            let singleton = match (member.name.as_str(), member.descriptor.as_str()) {
                ("getDecoder", "()Ljava/util/Base64$Decoder;") => Some((Literal::BasicBase64Decoder, "java/util/Base64$Decoder")),
                ("getEncoder", "()Ljava/util/Base64$Encoder;") => Some((Literal::BasicBase64Encoder, "java/util/Base64$Encoder")),
                _ => None,
            };
            if let Some((key, class)) = singleton.filter(|_| self.cp.basic_base64()) {
                let object = self.literal(path, key, class);
                self.push(path, Val::R(Some(object)));
                self.advance(path);
                return Ok(None);
            }
        }
        if (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str())
            == ("java/lang/Boolean", "parseBoolean", "(Ljava/lang/String;)Z") {
            let parsed = match args.as_slice() {
                [Val::R(None)] => Some(false),
                [Val::R(Some(o))] => self.constant_units(path, *o).and_then(|units| {
                    units.iter().all(|&c| c < 128).then(|| units.iter().map(|&c| (c as u8).to_ascii_lowercase()).eq(b"true".iter().copied()))
                }),
                _ => None,
            };
            if let Some(value) = parsed {
                self.push(path, Val::I(self.b.constant(i64::from(value), 32)));
                self.advance(path);
                return Ok(None);
            }
        }
        if self.cp.platform_native(member) || path.frames.last().is_some_and(|f| runtime::enum_identity_read(caller, &f.method, member)) {
            let value = match (member.name.as_str(), args.as_slice()) {
                // Read a fresh word even when the previous read was in the same method.
                // Wall time may jump in either direction. A platform-dependent witness must qualify.
                ("currentTimeMillis", []) => {
                    path.unbound_platform_value = Some("a JVM wall-clock reading");
                    Val::J(self.b.fresh(64))
                }
                ("identityHashCode", [Val::R(None)]) => Val::I(self.b.constant(0, 32)),
                ("identityHashCode", [Val::R(Some(o))]) => self.identity_hash(path, *o),
                _ => return unsupported("the JVM identity hash needs a resolved reference"),
            };
            self.push(path, value);
            self.advance(path);
            return Ok(None);
        }
        if self.cp.collection_static(&member.owner, &member.name, &member.descriptor) && self.cp.library_image_method(&member.owner, &member.name, &member.descriptor).is_some() {
            return self.call(path, &member.owner, &member.name, &member.descriptor, args);
        }
        if caller == STRING && member.owner == "java/lang/StringConcatHelper" {
            if let Some(step) = self.concat_strings(path, member, &args) { return step; }
        }
        if let Some(step) = self.image_list_static(path, caller, member, &args) { return step; }
        if let Some(step) = self.fixed_zone_factory(path, member, &args) { return step; }
        if let Some(step) = self.utc_calendar_factory(path, member, &args) { return step; }
        if self.cp.numeric_image_method(&member.owner, &member.name, &member.descriptor).is_some() {
            if let Some(class) = runtime::cached_wrapper(&member.owner, &member.name, &member.descriptor) {
                if let [Val::I(word) | Val::J(word)] = args.as_slice() {
                    if let Some(step) = self.cached_integral(path, class, word) { return step; }
                }
            }
            return self.call(path, &member.owner, &member.name, &member.descriptor, args);
        }
        match treatment {
            JdkCall::Exact => self.call_jdk_static(path, &member.owner, &member.name, &member.descriptor, &descriptor, args),
            JdkCall::Refused => unsupported(format!("{}.{}{}", member.owner.replace('/', "."), member.name, member.descriptor)),
            // proof-03's rule for the same call did not apply where purity or a frame is checked: neither does this one.
            JdkCall::Gap(kind) => match if self.pure.is_none() && self.frame.is_none() { self.format_string(path, member, &args) } else { None } {
                Some(step) => step,
                None => Ok(self.meet(path, kind, &member.owner, &member.name, &member.descriptor)),
            },
        }
    }

    /// At this point a reference choice was split on the original call stack. The
    /// erased argument is cast to the instantiated type before it can be unboxed. A primitive becomes a box.
    fn adapt_lambda_value(&mut self, path: &mut Path, value: Val, from: &Type, to: &Type) -> Result<Val, Step> {
        let (primitive, value) = if from.is_reference() {
            let Val::R(reference) = value else { return Err(unsupported("non-reference lambda argument")); };
            for ty in [from, to].into_iter().filter(|t| t.is_reference()) {
                if let Some(r) = reference {
                    let required = class_of(ty);
                    if !path.objects[r].is_instance(self.cp, &required) {
                        if path.objects[r].assumed { return Err(self.of_unknown_class(path, r, "a method reference cast")); }
                        return Err(self.raise(path, "java/lang/ClassCastException"));
                    }
                }
            }
            if to.is_reference() { return Ok(value); }
            let Some(r) = reference else { return Err(self.raise(path, "java/lang/NullPointerException")); };
            let Some(source) = from.class_name().and_then(Type::for_wrapper) else {
                return Err(unsupported("unboxing a method reference without an exact wrapper descriptor"));
            };
            let Some(v) = path.objects[r].fields.get("value").cloned() else {
                return Err(unsupported("unboxing a method reference without its wrapper's value field"));
            };
            (source, v)
        } else { (from.clone(), value) };
        if to.is_reference() {
            if let Some(boxed) = self.boxed_as(path, &value, &primitive, to) { return boxed.map_err(Err); }
        }
        if !primitive.widens_to(to) {
            return Err(unsupported(format!("method reference conversion from {} to {}", primitive.java_name(), to.java_name())));
        }
        let kind = |t: &Type| match t { Type::Long => Kind::Long, Type::Float => Kind::Float,
            Type::Double => Kind::Double, _ => Kind::Int };
        let (source, dest) = (kind(&primitive), kind(to));
        let word = match value {
            Val::I(w) if matches!(source, Kind::Int | Kind::Float) => w,
            Val::J(w) if matches!(source, Kind::Long | Kind::Double) => w,
            _ => return Err(unsupported("primitive method reference operand has the wrong stack width")),
        };
        if source == dest { return Ok(if matches!(dest, Kind::Long | Kind::Double) { Val::J(word) } else { Val::I(word) }); }
        if source == Kind::Int && dest == Kind::Long { return Ok(Val::J(self.b.sext(&word, 64))); }
        self.convert_word(path, word, source, dest).map_err(Err)
    }

    /// The call of a lambda's object `o` (at `receiver_at` on the stack, the call's arguments above it) by its
    /// interface's method, of descriptor `called`: the object is replaced by the values it captured, and the
    /// method it stands for is invoked as the instruction for its kind would (JVMS §5.4.3.5), so that an
    /// application method runs, a JDK method is modelled, a gap or refused, as anywhere else. The class of a
    /// static method is initialized first, the stack still as the interface call left it, since the instruction
    /// runs again once an initializer returns. The erased call checks its instantiated argument types. A void
    /// interface discards the normal result. An int implementation of an Integer-valued SAM invokes Integer.valueOf.
    fn lambda_call(&mut self, path: &mut Path, caller: &str, o: usize, receiver_at: usize, lambda: &Lambda, called: &MethodDescriptor) -> Step {
        let target = &lambda.handle.member;
        let Ok(mut takes) = MethodDescriptor::parse(&target.descriptor) else { return unsupported("a lambda's method with no descriptor") };
        let kind = lambda.handle.kind;
        let returns = match kind {
            8 => Type::Object(target.owner.clone()),
            _ => takes.ret.clone(),
        };
        // An instance method takes its receiver first, among the captured values or the call's arguments.
        if matches!(kind, 5 | 7 | 9) {
            takes.params.insert(0, Type::Object(target.owner.clone()));
        }
        if !matches!(kind, 5..=9) || takes.params.len() != lambda.captured + called.params.len() || lambda.instantiated.params.len() != called.params.len() {
            return unsupported(format!("a lambda that stands for {}.{} in a way the engine does not run (method handle kind {kind})", target.owner.replace('/', "."), target.name));
        }
        // Erasure may change reference types. Primitive specializations retain
        // their exact SAM descriptor independently of the implementation's type.
        let compatible_sam = |erased: &Type, concrete: &Type| erased == concrete || erased.is_reference() && concrete.is_reference();
        if !called.params.iter().zip(&lambda.instantiated.params).all(|(a, b)| compatible_sam(a, b))
            || !compatible_sam(&called.ret, &lambda.instantiated.ret) {
            return unsupported("incompatible erased and instantiated method reference types");
        }
        let box_int = returns == Type::Int && lambda.instantiated.ret.class_name()
            .is_some_and(|c| self.cp.is_subtype("java/lang/Integer", c));
        // Each reference argument is known before the call is made of it: its cast below reads its class, and
        // the method called may need it known, which it could no longer ask of this instruction once the
        // receiver is gone from the stack (a split runs the instruction again). A method of the application takes one of
        // several objects as it is, where each of them passes the casts: a boxed number that no one reads is one path, not
        // one for each value the box may have.
        let whichever = kind == 6 && self.cp.is_application(&target.owner);
        let arguments = path.frames.last().expect("a frame").stack[receiver_at + 1..].to_vec();
        let types: Vec<(&Type, &Type)> = lambda.instantiated.params.iter().zip(&takes.params[lambda.captured..]).collect();
        let passes: Vec<bool> = arguments.iter().zip(&types).map(|(v, (from, to))| {
            whichever && from.is_reference() && to.is_reference() && v.options().is_some_and(|options| options.iter().filter_map(|(_, t)| *t).all(|o| {
                let object = &path.objects[o];
                !object.assumed && object.is_instance(self.cp, &class_of(from)) && object.is_instance(self.cp, &class_of(to))
            }))
        }).collect();
        for (depth, _) in passes.iter().rev().enumerate().filter(|(_, passes)| !**passes) {
            if let Some(step) = self.concrete_ref(path, depth) {
                return step;
            }
        }
        let mut adapted = Vec::with_capacity(arguments.len());
        for ((v, (from, to)), passes) in arguments.into_iter().zip(types).zip(passes) {
            if passes {
                adapted.push(v);
                continue;
            }
            match self.adapt_lambda_value(path, v, from, to) {
                Ok(v) => adapted.push(v), Err(step) => return step,
            }
        }
        if kind == 6 || kind == 8 {
            let declaring = self.cp.bytecode_method(&target.owner, &target.name, &target.descriptor).map(|(cf, _)| cf.name.clone()).unwrap_or_else(|| target.owner.clone());
            if let Some(step) = self.initialise(path, &declaring) { return step; }
        }
        // A box that can be one of several is an argument like any other to a method that is entered here. One that is
        // answered here could ask which it is, with the call's own stack gone.
        if !(kind == 6 && self.cp.is_application(&target.owner)) && adapted.iter().any(|v| matches!(v, Val::C(_))) {
            return unsupported("a method reference that boxes a number for a method of the JDK or of an object");
        }
        let captured: Vec<Val> = (0..lambda.captured).map(|i| path.objects[o].fields.get(&captured_key(i)).cloned().ok_or_else(|| Stop::Unsupported("a lambda with a captured value missing".into()))).collect::<Result<_, _>>()?;
        // Resolve the capture on the intact SAM call. Each path substitutes the chosen
        // object in the closure and all its aliases before adapting the stack.
        if !(kind == 6 && self.cp.is_application(&target.owner)) {
            if let Some(Val::C(options)) = captured.iter().find(|v| matches!(v, Val::C(_))) {
                return self.split_choice(path, options);
            }
        }
        let made = (kind == 8).then(|| self.alloc(path, &target.owner));
        let frame = path.frames.last_mut().expect("a frame");
        if box_int {
            frame.lambda_return = LambdaReturn::BoxInt;
        } else if returns != Type::Void && called.ret == Type::Void {
            frame.lambda_return = LambdaReturn::Discard;
        } else if returns != lambda.instantiated.ret {
            frame.lambda_return = LambdaReturn::Adapt(returns, lambda.instantiated.ret.clone());
        }
        let stack = &mut frame.stack;
        let mut replaced: Vec<Val> = Vec::new();
        if let Some(r) = made {
            // `new`, `dup`: the object stays under the constructor's receiver and is the call's result.
            replaced.extend([Val::R(Some(r)), Val::R(Some(r))]);
        }
        replaced.extend(captured);
        replaced.extend(adapted);
        stack.splice(receiver_at.., replaced);
        match kind {
            6 => self.invoke_static(path, caller, target),
            _ => self.invoke_instance(path, caller, matches!(kind, 7 | 8), target),
        }
    }

    /// A call without arguments on a reference to one of several objects ([`Choice`]) that all run the same method, one
    /// that does nothing but return a field of its receiver: the field of whichever object it is, as a `getfield` on
    /// the reference gives it. A path per object would leave each with another object in the field the reference came
    /// from, which is as many states at a loop's head as a boxed number has values there. `None` where the call may be
    /// more than its bytecode (a contract, a scope, a pair of versions, a method proved for its callers).
    fn getter_of_any(&mut self, path: &mut Path, special: bool, member: &crate::classfile::MemberRef, descriptor: &MethodDescriptor) -> Option<Step> {
        let plain = !special && descriptor.params.is_empty() && !self.scope.active() && self.previous.is_none() && self.pure.is_none() && self.frame.is_none();
        if !plain || self.effects.iter().any(|e| e.name == member.name) || self.stand_ins.iter().any(|s| s.name == member.name) || self.contracts.keys().any(|gap| gap.name == member.name) {
            return None;
        }
        let Some(Val::C(choice)) = path.frames.last()?.stack.last().cloned() else { return None };
        let mut run: Option<(Rc<ClassFile>, crate::classfile::Method)> = None;
        for o in choice.0.iter().filter_map(|(_, t)| *t) {
            let object = &path.objects[o];
            if object.assumed || object.unknown || object.lambda.is_some() || object.regex.is_some() || object.is_array() {
                return None;
            }
            let (cf, method) = if runtime::boxes(&object.class) {
                self.cp.numeric_image_method(&object.class, &member.name, &member.descriptor).filter(|_| object.fields.contains_key("value"))?
            } else {
                self.cp.checker_method(&object.class, &member.name, &member.descriptor).filter(|(cf, _)| self.cp.is_application(&cf.name))?
            };
            if run.as_ref().is_some_and(|(other, _)| other.name != cf.name) {
                return None;
            }
            run = Some((cf, method));
        }
        let (cf, method) = run?;
        if method.is_static() || method.is_abstract() {
            return None;
        }
        let code = self.code(&cf, &method.name, &method.descriptor).ok()?;
        let [Insn::Load(Kind::Ref, 0), Insn::GetField(index), Insn::Return(Some(_))] = code.insns[..] else { return None };
        let field = cf.pool.member(index).ok()?;
        // A result narrower than the field would be cut by the return.
        let reference = |descriptor: &str| descriptor.starts_with(['L', '[']);
        let returned = member.descriptor.strip_prefix("()")?;
        if returned != field.descriptor && !(reference(returned) && reference(&field.descriptor)) {
            return None;
        }
        path.frames.last_mut()?.stack.pop();
        Some(self.get_field(path, &choice, &field.owner, &field.name, &field.descriptor))
    }

    /// An `invokespecial`, `invokevirtual` or `invokeinterface` of `member` from the class `caller`, the receiver
    /// and the arguments on the stack.
    fn invoke_instance(&mut self, path: &mut Path, caller: &str, special: bool, member: &crate::classfile::MemberRef) -> Step {
        let descriptor = MethodDescriptor::parse(&member.descriptor).map_err(|e| Stop::Unsupported(e.to_string()))?;
        if !special { self.one_box_for_several(path, member, false); }
        // The receiver is dispatched on, so it is known first; so are the arguments of a call that is not
        // into the application, whose models and contracts take known references.
        if let Some(step) = self.getter_of_any(path, special, member, &descriptor) {
            return step;
        }
        if let Some(step) = self.concrete_ref(path, descriptor.params.len()) {
            return step;
        }
        let Some(receiver_at) = path.frames.last().expect("a frame").stack.len().checked_sub(1 + descriptor.params.len()) else {
            let top = path.frames.last().expect("a frame");
            return unsupported(format!("a call of {}.{} in {}.{} with fewer values on the stack than it takes", member.owner.replace('/', "."), member.name, top.class.name.replace('/', "."), top.method));
        };
        if let Some(step) = self.boundary(path, caller, member, Some(receiver_at)) { return step; }
        if let Val::Handle(handle) = path.frames.last().expect("a frame").stack[receiver_at] {
            return match handle {
                ArrayHandle::ByteView(view) => self.byte_view_access(path, view, member, receiver_at, special),
                ArrayHandle::ObjectElements => self.reference_array_access(path, member, &descriptor, receiver_at, special),
                ArrayHandle::Field(handle) => self.field_handle_access(path, handle, member, &descriptor, receiver_at),
            };
        }
        // A lambda's object, called by its interface's method: the method it stands for runs ([`Lambda`]).
        if let Val::R(Some(o)) = path.frames.last().expect("a frame").stack[receiver_at] {
            if let Some(lambda) = path.objects[o].lambda.clone().filter(|l| !special && l.name == member.name && l.sam_descriptor == member.descriptor) {
                return self.lambda_call(path, caller, o, receiver_at, &lambda, &descriptor);
            }
        }
        if let Val::R(Some(o)) = path.frames.last().expect("a frame").stack[receiver_at] {
            let owner = if special { member.owner.clone() } else { path.objects[o].class.clone() };
            let application = self.cp.checker_method(&owner, &member.name, &member.descriptor).is_some_and(|(cf, m)| self.cp.checker_runs(&cf.name) && m.code.is_some() && !gaps::outside_the_list_records(caller, &cf.name, &member.name, &member.descriptor));
            if !application {
                for depth in 0..descriptor.params.len() {
                    if let Some(step) = self.concrete_ref(path, depth) {
                        return step;
                    }
                }
            }
        }
        // In a pair of versions, a call of an application method both share on a receiver no one reads after it, as
        // one function of both ([`ties`]).
        if let Val::R(Some(o)) = path.frames.last().expect("a frame").stack[receiver_at] {
            let owner = if special { member.owner.clone() } else { path.objects[o].class.clone() };
            if self.cp.is_application(&owner) {
                if let Some(step) = self.call_as_one_function(path, caller, member, &descriptor, Some((o, &owner))) {
                    return step;
                }
            }
        }
        let unmodelled = gaps::unmodelled_instance_call(self.cp, &member.owner, &member.name, &member.descriptor);
        let contracted = matches!(&unmodelled, JdkCall::Gap(kind) if self.contracts.contains_key(&Gap { kind: *kind, owner: member.owner.clone(), name: member.name.clone(), descriptor: member.descriptor.clone() }));
        if !contracted && !special && caller == "java/nio/ByteBuffer" && member.owner == caller && member.name == "putBuffer"
            && member.descriptor == "(ILjava/nio/ByteBuffer;II)V" && self.cp.heap_buffer_copy() {
            let frame = path.frames.last().expect("a frame");
            if frame.method == "put" && matches!(frame.code.descriptor.as_str(),
                "(Ljava/nio/ByteBuffer;)Ljava/nio/ByteBuffer;" | "(ILjava/nio/ByteBuffer;II)Ljava/nio/ByteBuffer;") {
                return self.heap_byte_buffer_copy(path, receiver_at);
            }
        }
        if !contracted && !special && member.owner == byte_views::RAW && ClassPath::heap_buffer_owner(caller) {
            let accessor = path.literals.get(&Literal::RawMemory).copied();
            if accessor.is_some_and(|a| matches!(path.frames.last().expect("a frame").stack[receiver_at], Val::R(Some(o)) if o == a)) {
                return self.raw_word_access(path, member, receiver_at);
            }
        }
        let args = self.pop_args(path, descriptor.params.len())?;
        let receiver = self.pop_ref(path)?;
        let o = match self.null_check(path, receiver) {
            Ok(o) => o.expect("checked"),
            Err(step) => return step,
        };
        if path.objects[o].fields.contains_key(jar_resources::RESOURCE) {
            return self.resource_call(path, o, member, &args, special);
        }
        if path.objects[o].fields.contains_key(class_tables::TABLE) {
            return self.class_table_call(path, o, member, &args, special);
        }
        if path.objects[o].fields.contains_key(observed::WEAK_NULLS) {
            return self.null_valued_weak_map_call(path, o, special, member, &args);
        }
        if path.objects[o].fields.contains_key(observed::LOOKUP_MAP) {
            return self.captured_lookup(path, o, special, member, &args);
        }
        if path.objects[o].fields.contains_key(observed::ATOMIC_REF) {
            if !special && self.cp.is_subtype(&path.objects[o].class, &member.owner) {
                if let Some((cf, method)) = self.cp.atomic_reference_accessor(&member.name, &member.descriptor) {
                    let mut full = vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path, &member.owner, cf, method, full);
                }
            }
            return unsupported(format!("AtomicReference.{}{} is outside the captured value accessors", member.name, member.descriptor));
        }
        let special = special;
        // A virtual call on an object whose class the engine does not know: an override of that class may run.
        if !special && path.objects[o].assumed {
            return self.of_unknown_class(path, o, &format!("a call of {}.{}{}", member.owner.replace('/', "."), member.name, member.descriptor));
        }
        // An array's `clone`: a new array of the same class, length and elements (JLS §10.7).
        if !special && member.name == "clone" && member.descriptor == "()Ljava/lang/Object;" && path.objects[o].is_array() {
            // The copy's cells are the array's: a read of them is one of the array.
            if path.objects[o].given {
                self.reads(path, || "reads an array that was there before the call (clone)".into())?;
            }
            let copy = Obj { array: path.objects[o].array.clone(), unknown: path.objects[o].unknown, content: path.objects[o].content, fill: path.objects[o].fill.clone(), ..Obj::new(&path.objects[o].class) };
            path.objects.push(copy);
            let r = path.objects.len() - 1;
            self.push(path, Val::R(Some(r)));
            self.advance(path);
            return Ok(None);
        }
        // What `String.CASE_INSENSITIVE_ORDER` says of two Strings is what `compareToIgnoreCase` does.
        if let (false, strings::IGNORING_CASE, "compare", [Val::R(one), Val::R(two)]) = (special, path.objects[o].class.as_str(), member.name.as_str(), args.as_slice()) {
            return self.compare_ignoring_case(path, *one, *two);
        }
        // A String method the engine models on the content it holds, whichever type the call names: a
        // String's `equals` and `hashCode` are its own when a map calls them on a key it holds as an Object.
        if !special && path.objects[o].class == STRING {
            if let Some(step) = self.string_method(path, o, &member.name, &member.descriptor, &args) {
                return step;
            }
        }
        // A contract given for the call stands in place of the engine's own model of it ([`gaps::modelled_jdk_call`]):
        // the call is then the gap it is to a checker with no such model, closed as the contract says.
        if !contracted {
            if special {
                if let Some(step) = self.class_set_constructor(path, o, member, &args) { return step; }
                if let Some(step) = self.string_buffer_copy(path, o, member, &args) { return step; }
            }
            if !special {
                if let Some(step) = self.app_resources(path, o, member, &args) { return step; }
            }
            if let Some(step) = self.object_hash(path, o, special, member) { return step; }
            if let Some(step) = self.fresh_thread_local(path, o, special, member, &args) { return step; }
            if let Some(step) = self.field_handle_call(path, caller, o, member, &args) { return step; }
            if let Some(step) = self.platform_memory(path, member, Some(o)) { return step; }
            // A hash collision between two Spring entry references reaches their
            // inherited Object.equals. An override still dispatches to its own body.
            if member.name == "equals" && member.descriptor == "(Ljava/lang/Object;)Z"
                && !path.objects[o].given && !path.objects[o].assumed && !path.objects[o].unknown
                && (special && member.owner == "java/lang/Object" || !special
                    && self.cp.find_method(&path.objects[o].class, &member.name, &member.descriptor)
                        .is_some_and(|(cf, _)| cf.name == "java/lang/Object")) {
                if let Some((cf, method)) = self.cp.library_image_method("java/lang/Object", "equals", &member.descriptor) {
                    let mut full = vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path, "java/lang/Object", cf, method, full);
                }
            }
            if special && member.owner == STRING && member.name == "<init>"
                && matches!(member.descriptor.as_str(), "([BLjava/nio/charset/Charset;)V" | "([BIILjava/nio/charset/Charset;)V") {
                if let Some(step) = self.decode_bytes(path, o, &args) { return step; }
            }
            if matches!((member.owner.as_str(), member.name.as_str(), member.descriptor.as_str()),
                ("jdk/internal/access/JavaLangAccess", "decodeASCII" | "uncheckedDecodeASCII", "([BI[CII)I")
                | ("jdk/internal/access/JavaLangAccess", "encodeASCII" | "uncheckedEncodeASCII", "([CI[BII)I"))
                && matches!(path.statics.get(&("sun/nio/cs/UTF_8".into(), "JLA".into())), Some(Val::R(Some(r))) if *r == o) {
                if let Some((cf, method)) = self.cp.find_method(&path.objects[o].class, &member.name, &member.descriptor) {
                    let mut full = vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path, &member.owner, cf, method, full);
                }
            }
            if !special {
                if let Some(step) = self.basic_base64_call(path, o, member, &args) { return step; }
            }
            if let Some(step) = self.image_map_call(path, o, special, member, &args) { return step; }
            if let Some(step) = self.atomic_array_call(path, o, member, &args, special) { return step; }
            if !path.objects[o].assumed && !path.objects[o].given {
                const QUEUE: &str = "java/lang/ref/ReferenceQueue";
                const COUNTER: &str = "java/util/concurrent/atomic/AtomicInteger";
                const FRESH_COUNTER: &str = "<JDK.freshAtomicInteger>";
                if !special && member.owner == COUNTER && member.name == "incrementAndGet" && member.descriptor == "()I"
                    && path.objects[o].fields.contains_key(FRESH_COUNTER) && self.cp.atomic_integer_increment() {
                    self.keeps(path, Some(o), "increments an atomic integer")?;
                    if self.there_before(path, o) { self.reads(path, || "reads an atomic integer before its increment".into())?; }
                    let old = path.objects[o].fields.get("value").cloned().unwrap_or_else(|| Val::I(self.b.constant(0, 32)));
                    let Val::I(old) = old else { return unsupported("unexpected AtomicInteger value field"); };
                    let value = Val::I(self.b.add(&old, &self.b.constant(1, 32)));
                    path.objects[o].fields.insert("value".into(), value.clone());
                    self.push(path, value);
                    self.advance(path);
                    return Ok(None);
                }
                if !special && path.objects[o].fields.contains_key(reference_queues::FRESH_QUEUE) && member.owner == QUEUE
                    && member.name == "poll" && member.descriptor == "()Ljava/lang/ref/Reference;" {
                    return self.poll_reference_queue(path, o);
                }
                if path.objects[o].fields.contains_key(runtime::REGISTERED_QUEUE) && member.name == "get"
                    && member.descriptor == "()Ljava/lang/Object;" {
                    if let Some(step) = self.soft_reference_get(path, o, &member.owner, special) { return step; }
                }
                if member.owner == "java/util/concurrent/atomic/AtomicReference" && path.objects[o].class == member.owner
                    && !path.objects[o].unknown {
                    if let Some((cf, method)) = self.cp.fresh_atomic_method(&member.name, &member.descriptor, special) {
                        let mut full = vec![Val::R(Some(o))];
                        full.extend(args);
                        return self.enter_method(path, &member.owner, cf, method, full);
                    }
                }
                if let Some((cf,method)) = self.cp.fresh_state_method(&path.objects[o].class, &member.owner, &member.name, &member.descriptor, special) {
                    if special && member.owner == COUNTER && member.name == "<init>" {
                        path.objects[o].fields.insert(FRESH_COUNTER.into(), Val::I(self.b.constant(1, 32)));
                    }
                    if special && member.owner == "java/lang/ref/Reference" {
                        self.register_reference(path, o, &args[1]);
                    }
                    if special && member.owner == QUEUE && member.name == "<init>" {
                        path.objects[o].fields.insert(reference_queues::FRESH_QUEUE.into(), Val::I(self.b.constant(1, 32)));
                    }
                    if special && member.owner == runtime::REENTRANT_LOCK {
                        // The original constructor initializes sync. The existing single-thread
                        // lock operations also keep their public hold-count observation.
                        path.objects[o].fields.insert(runtime::HOLD_COUNT.into(), Val::I(self.b.constant(0, 32)));
                    }
                    let owner=cf.name.clone();
                    let mut full=vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path,&owner,cf,method,full);
                }
                if let Some((cf, method)) = self.cp.linked_queue_method(&path.objects[o].class, &member.owner, &member.name, &member.descriptor, special) {
                    let mut full = vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path, &member.owner, cf, method, full);
                }
            }
            if (ClassPath::heap_buffer_class(&path.objects[o].class) || path.objects[o].class == "java/nio/StringCharBuffer")
                && !path.objects[o].assumed && !path.objects[o].given
                // A char buffer is a CharSequence, and is called as one by code that reads any.
                && (ClassPath::heap_buffer_owner(&member.owner) || member.owner == "java/lang/CharSequence") {
                let target = if special { member.owner.clone() } else {
                    self.cp.find_method(&path.objects[o].class, &member.name, &member.descriptor)
                        .map(|(cf, _)| cf.name.clone()).unwrap_or_default()
                };
                if let Some((cf, method)) = self.cp.heap_buffer_method(&target, &member.name, &member.descriptor) {
                    let mut full = vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path, &target, cf, method, full);
                }
            }
            if runtime::sequential_lock_call(runtime::REENTRANT_LOCK, &member.name, &member.descriptor) {
                let lock = &path.objects[o];
                let lookup = if special { &member.owner } else { &lock.class };
                let direct = lock.class == runtime::REENTRANT_LOCK && member.owner == runtime::REENTRANT_LOCK;
                let inherited = member.name != "<init>" && !lock.given && !lock.unknown && lock.fields.contains_key(runtime::HOLD_COUNT)
                    && self.cp.find_method(lookup, &member.name, &member.descriptor).is_some_and(|(cf, _)| cf.name == runtime::REENTRANT_LOCK);
                if direct || inherited { return self.sequential_lock(path, o, &member.name); }
            }
            if special && self.gap_mode == GapMode::Strict && (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str()) == ("java/lang/Object", "clone", "()Ljava/lang/Object;")
                && !path.objects[o].assumed && !path.objects[o].unknown && self.cp.application_object(&path.objects[o].class) {
                let class = path.objects[o].class.clone();
                if !self.cp.is_subtype(&class, "java/lang/Cloneable") { return self.raise(path, "java/lang/CloneNotSupportedException"); }
                if self.there_before(path, o) { self.reads(path, || "Object.clone reads all fields of its receiver".into())?; }
                let copy = self.alloc(path, &class);
                path.objects[copy].fields = path.objects[o].fields.clone();
                path.objects[copy].fields.remove("<JVM.identityHashCode>");
                self.push(path, Val::R(Some(copy)));
                self.advance(path);
                return Ok(None);
            }
            if special && member.owner == STRING && member.name == "<init>" {
                match (member.descriptor.as_str(), args.as_slice()) {
                    ("([CII)V", [Val::R(source), Val::I(offset), Val::I(count)]) =>
                        return self.initialize_string_range(path, o, *source, offset, count, None),
                    ("([BIII)V", [Val::R(source), Val::I(high), Val::I(offset), Val::I(count)]) =>
                        return self.initialize_string_range(path, o, *source, offset, count, Some(high)),
                    ("([C)V" | "(Ljava/lang/String;)V", [Val::R(source)]) =>
                        return self.initialize_string(path, o, *source, &member.descriptor),
                    _ => {}
                }
            }
            if special && member.name == "<init>" && member.owner == "java/lang/StringIndexOutOfBoundsException"
                && path.objects[o].class == member.owner {
                if let Some((cf, method)) = self.cp.string_range_constructor(&member.owner, &member.descriptor) {
                    let mut full = vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path, &member.owner, cf, method, full);
                }
            }
            if !special {
                if let Some((cf, method)) = self.cp.image_default_method(&path.objects[o].class, &member.name, &member.descriptor) {
                    let mut full = vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path, &member.owner, cf, method, full);
                }
            }
            if let Some(step) = self.image_list_call(path, o, special, member, &args) { return step; }
            if !special {
                if let Some(step) = self.utc_calendar_method(path, o, member, &args) { return step; }
            }
            // Only a box whose value was initialized by its constructor or the JVM cache.
            let wrapper = path.objects[o].class.as_str();
            if !special && runtime::boxes(wrapper) && path.objects[o].fields.contains_key("value")
                && self.cp.numeric_image_method(wrapper, &member.name, &member.descriptor).is_some_and(|(_, m)| !m.is_static()) {
                let wrapper = wrapper.to_owned();
                let mut full = vec![Val::R(Some(o))];
                full.extend(args);
                return self.call(path, &wrapper, &member.name, &member.descriptor, full);
            }
            // Only the selected JDK implementation on an exact receiver whose magnitude
            // or unscaled value was installed by its constructor. A subclass keeps its dispatch.
            let object = &path.objects[o];
            // BigInteger's digit parser also runs on 'this' inside its constructor,
            // before the constructor publishes the magnitude it is computing.
            let parsing_digits = member.owner == "java/math/BigInteger" && member.name == "parseInt" && member.descriptor == "([CII)I"
                && path.frames.last().is_some_and(|f| f.class.name == member.owner && f.method == "<init>"
                    && matches!(f.locals.first(), Some(Some(Val::R(Some(this)))) if *this == o));
            if object.class == member.owner && (object.initialized_big_number() || parsing_digits) && member.name != "<init>" {
                if let Some((cf, method)) = self.cp.numeric_image_method(&member.owner, &member.name, &member.descriptor) {
                    if matches!(member.name.as_str(), "equals" | "compareTo" | "compareMagnitude") {
                        if let [Val::R(Some(other))] = args.as_slice() {
                            let arg = &path.objects[*other];
                            if arg.unknown || arg.assumed || (self.cp.is_subtype(&arg.class, &member.owner) && !arg.initialized_big_number()) {
                                return unsupported("big-number comparison needs the constructed argument's fields");
                            }
                        }
                    }
                    let mut full = vec![Val::R(Some(o))];
                    full.extend(args);
                    return self.enter_method(path, &member.owner, cf, method, full);
                }
            }
            if !special && path.objects[o].class == runtime::BOOLEAN && member.name == "equals" && member.descriptor == "(Ljava/lang/Object;)Z" {
                if let Some(step) = self.boolean_equals(path, o, &args) { return step; }
            }
            if special && member.name == "<init>"
                && self.cp.numeric_image_method(&member.owner, &member.name, &member.descriptor).is_some() {
                let mut full = vec![Val::R(Some(o))];
                full.extend(args);
                return self.call(path, &member.owner, &member.name, &member.descriptor, full);
            }
            // A StringBuilder's constructors and methods on the content it holds ([`strings`]).
            if let Some(step) = self.builder_method(path, o, special, &member.owner, &member.name, &member.descriptor, &args) {
                return step;
            }
            // A class literal's name and loader ([`runtime`]).
            if !special {
                if path.objects[o].class == STRING && member.owner == STRING && member.name == "contains" {
                    if let Some((cf, method)) = self.cp.library_image_method(STRING, "contains", &member.descriptor) {
                        let mut full = vec![Val::R(Some(o))];
                        full.extend(args);
                        return self.enter_method(path, STRING, cf, method, full);
                    }
                }
                if path.objects[o].class == STRING
                    && matches!(caller, "java/io/Writer" | "java/io/StringWriter" | "java/io/PrintWriter")
                    && (member.name.as_str(), member.descriptor.as_str()) == ("subSequence", "(II)Ljava/lang/CharSequence;")
                {
                    if let Some(s) = path.objects[o].content().cloned() {
                        return self.string_method_on_content(path, o, &s, "substring", "(II)Ljava/lang/String;", &args);
                    }
                }
                if let Some(step) = self.generic_interface_call(path, o, member, &args) { return step; }
                if let Some(step) = self.loader_method(path, o, &member.owner, &member.name, &member.descriptor, &args) { return step; }
                if let Some(step) = self.reflection_method(path, o, member, &args) { return step; }
            }
            if let Some(step) = self.class_method(path, o, &member.owner, &member.name, &member.descriptor) {
                return step;
            }
            // Whether a class is another's or below it, of two class literals ([`runtime`]).
            if let Some(step) = self.class_relation(path, o, &member.name, &member.descriptor, &args) {
                return step;
            }
            // Whether a Logger logs a level, and what logging a line at one does ([`runtime`]).
            if let Some(step) = self.logging_method(path, o, special, &member.owner, &member.name, &member.descriptor, &args) {
                return step;
            }
            // A constructor that takes a capacity alone ([`runtime::capacity_constructor`]).
            if let (true, [Val::I(capacity)]) = (special && member.name == "<init>" && runtime::capacity_constructor(&member.owner, &member.descriptor) && !self.cp.checker_runs(&member.owner), args.as_slice()) {
                let negative = self.b.negative(capacity);
                return self.branch_throw_or(path, negative, "java/lang/IllegalArgumentException", |engine, path| engine.advance(path));
            }
        }
        // A Pattern's `matcher` and a Matcher's `matches`, of a Pattern the engine holds the pieces of ([`regex`]).
        if let Some(step) = self.regex_method(path, o, &member.name, &member.descriptor, &args) {
            return step;
        }
        // On any other Class object (a JDK class's loader, a class no literal names) it is the JDK call: of a
        // primitive result (`isArray`, `isAssignableFrom`) one no assumption makes up a value for.
        if !contracted && runtime::models_instance(&member.owner, &member.name, &member.descriptor) {
            let kind = if matches!(descriptor.ret, Type::Object(_) | Type::Array(_)) { GapKind::JdkReferenceMethod } else { GapKind::JdkPrimitiveMethod };
            if let Some(end) = self.meet(path, kind, &member.owner, &member.name, &member.descriptor) {
                return Ok(Some(end));
            }
            if let Type::Object(name) = &descriptor.ret {
                let r = self.assumed(path, name);
                self.push(path, Val::R(Some(r)));
            }
            self.advance(path);
            return Ok(None);
        }
        let owner = if special { member.owner.clone() } else { path.objects[o].class.clone() };
        // An application method, or one of `java.lang.Enum`'s or the immutable lists', which their models run
        // ([`ClassPath::checker_runs`]); a list model's method no evidence record samples is the JDK call it
        // names, called from outside the models ([`gaps::outside_the_list_records`]).
        if let Some((cf, m)) = self.cp.checker_method(&owner, &member.name, &member.descriptor).filter(|(cf, _)| self.cp.checker_runs(&cf.name) && !gaps::outside_the_list_records(caller, &cf.name, &member.name, &member.descriptor)) {
            if m.code.is_some() {
                let mut full = vec![Val::R(Some(o))];
                full.extend(args);
                // A checked effect contract of the method, in place of a call that is neither the harness's nor the
                // claim's, on a receiver and object arguments of exactly the classes it was proved of ([`Effect`]): a
                // subclass's object may read what the proof's never had, and an override is another method.
                let initialized = path.classes.get(&cf.name) != Some(&ClassState::InProgress);
                // Each object argument too, a String aside (a final class), is null or of exactly its parameter's
                // class, as the proof's were: an argument of a subclass may override what the method calls on it.
                let exact_arguments = descriptor.params.iter().zip(&full[1..]).all(|(ty, v)| match ty {
                    Type::Object(class) if class != "java/lang/String" => v.options().is_some_and(|options| options.iter().all(|(_, t)| t.map_or(true, |a| path.objects[a].class == *class && !path.objects[a].assumed))),
                    _ => true,
                });
                let effect = self.effects.iter().find(|e| e.owner == cf.name && e.name == member.name && e.descriptor == member.descriptor && path.objects[o].class == e.owner && !path.objects[o].assumed && exact_arguments).map(|e| (e.stub.clone(), e.stub_descriptor.clone()));
                // A stand-in of the method for a receiver of exactly its class, from anything but the stand-in's
                // own class, which calls the method as written ([`StandIn`]).
                let stand_in = self.stand_ins.iter().find(|s| s.owner == cf.name && s.name == member.name && s.descriptor == member.descriptor && path.objects[o].class == s.receiver && !path.objects[o].assumed && caller != s.class).cloned();
                if let Some(s) = stand_in {
                    let depth = path.frames.last().expect("a frame").stack.len();
                    path.frames.last_mut().expect("a frame").stack.extend(full.iter().cloned());
                    if let Some(step) = self.initialise(path, &s.class) {
                        return step;
                    }
                    path.frames.last_mut().expect("a frame").stack.truncate(depth);
                    self.assumed.insert(s.assumption.clone());
                    return self.call(path, &s.class, &s.method, &s.method_descriptor, full);
                }
                if let Some((stub, stub_descriptor)) = effect.filter(|_| initialized && caller != crate::harness::expr::CLAIM_CLASS && path.frames.len() > 1) {
                    // The instruction runs again once the claim's class is initialized: its operands are on the
                    // stack while it is.
                    let depth = path.frames.last().expect("a frame").stack.len();
                    path.frames.last_mut().expect("a frame").stack.extend(full.iter().cloned());
                    if let Some(step) = self.initialise(path, crate::harness::expr::CLAIM_CLASS) {
                        return step;
                    }
                    path.frames.last_mut().expect("a frame").stack.truncate(depth);
                    return self.call(path, crate::harness::expr::CLAIM_CLASS, &stub, &stub_descriptor, full);
                }
                return self.call(path, &cf.name, &member.name, &member.descriptor, full);
            }
        }
        // A JDK method on an opaque object: reproduced exactly (an exception's constructor), a gap, or, with
        // a floating-point or array result, refused. Under assume, a constructor does nothing, a void method
        // nothing, and a method that returns an object returns a new one; one that returns a primitive has
        // no approximation, and is refused there too.
        // A builder's call that its model did not take (the builder's content is not the engine's) is the call
        // it is to a checker with no such model.
        // So is a logging call its model did not take (a Logger the engine did not make, a record that could write
        // elsewhere when it is formatted).
        // An exception's message and cause, kept from the JDK's constructor that set them ([`throwables`]).
        if !contracted {
            if let Some(step) = self.throwable_method(path, o, special, member, &args) {
                return step;
            }
        }
        match if contracted || (member.name == "getComponentType" && member.descriptor == "()Ljava/lang/Class;") || strings::models_builder(&member.owner, &member.name, &member.descriptor) || runtime::models_logging(&member.owner, &member.name, &member.descriptor) { unmodelled } else { gaps::jdk_instance_call(self.cp, &member.owner, &member.name, &member.descriptor) } {
            JdkCall::Exact => {}
            JdkCall::Gap(kind) => {
                // What the call does to a builder is the contract's or the assumption's to say: the engine holds
                // its content no longer, and a later call it models on that content is refused by name.
                if path.objects[o].class == strings::BUILDER {
                    path.objects[o].array = None;
                }
                let gap = Gap { kind, owner: member.owner.clone(), name: member.name.clone(), descriptor: member.descriptor.clone() };
                // The object such a call constructs, or the new one assume takes it to return, is of a class whose
                // model this check runs: the model's methods would read fields that no constructor of it wrote, a
                // state the model never makes, so its values could only be made up (a JDK `ArrayDeque.clone()`
                // would be empty). A constructor's contract writes no field of the model either.
                let unwritten = match (kind, &descriptor.ret) {
                    (GapKind::JdkConstructor, _) => Some(member.owner.clone()),
                    (_, Type::Object(name)) => Some(name.clone()),
                    _ => None,
                }
                .filter(|class| !self.cp.is_application(class) && self.cp.checker_runs(class));
                let contract = self.contracts.get(&gap).cloned();
                if let Some(class) = unwritten.as_ref().filter(|_| contract.is_some() && kind == GapKind::JdkConstructor) {
                    return unsupported(format!("{}.{}{} under a contract, on an object of {}, whose model this check runs: the contract writes none of the model's fields, which its methods read", member.owner.replace('/', "."), member.name, member.descriptor, class.replace('/', ".")));
                }
                if let Some(Closure { how: Closing::Stub { method, descriptor: stub, receiver }, .. }) = contract {
                    // A contract closes the gap: its method of the generated class runs in place of the call.
                    self.apply(path, gap);
                    let mut full = Vec::new();
                    if receiver {
                        full.push(Val::R(Some(o)));
                    }
                    full.extend(args);
                    return self.call(path, crate::gap_contracts::CLASS, &method, &stub, full);
                }
                if let Some(end) = self.meet(path, kind, &member.owner, &member.name, &member.descriptor) {
                    return Ok(Some(end));
                }
                if let Some(class) = unwritten {
                    let made = if kind == GapKind::JdkConstructor { "constructs" } else { "returns" };
                    return unsupported(format!("{}.{}{} under --gaps assume: the object it {made} is of {}, whose model this check runs, and the model's methods would read fields no constructor of it wrote, so their values could only be made up", member.owner.replace('/', "."), member.name, member.descriptor, class.replace('/', ".")));
                }
                if let Type::Object(name) = &descriptor.ret {
                    let r = self.assumed(path, name);
                    self.push(path, Val::R(Some(r)));
                }
            }
            JdkCall::Refused => return unsupported(format!("{}.{} on an object the engine does not model", member.owner.replace('/', "."), member.name)),
        }
        self.advance(path);
        Ok(None)
    }

    /// Enters a bytecode method with the arguments in its locals.
    fn call(&mut self, path: &mut Path, owner: &str, name: &str, descriptor: &str, args: Vec<Val>) -> Step {
        let (cf, m) = self.cp.throwable_image_method(owner, name, descriptor)
            .or_else(|| self.cp.library_image_method(owner, name, descriptor).filter(|_| !self.cp.runs_model(owner)))
            .or_else(|| self.cp.checker_method(owner, name, descriptor))
            .or_else(|| self.cp.numeric_image_method(owner, name, descriptor))
            .ok_or_else(|| Stop::Unsupported(format!("method not found: {}.{name}{descriptor}", owner.replace('/', "."))))?;
        self.enter_method(path, owner, cf, m, args)
    }

    fn enter_method(&mut self, path: &mut Path, owner: &str, cf: Rc<ClassFile>, m: crate::classfile::Method, mut args: Vec<Val>) -> Step {
        let (name, descriptor) = (m.name.as_str(), m.descriptor.as_str());
        if m.is_abstract() {
            return unsupported(format!("{}.{name} is abstract", cf.name.replace('/', ".")));
        }
        if cf.name == crate::models::CONCURRENT_MAP && self.cp.runs_model(&cf.name) && matches!(name, "get" | "putIfAbsent") {
            let keys = args.get(1).and_then(Val::options);
            if !keys.is_some_and(|keys| keys.iter().all(|(_, key)| key.is_none_or(|o| path.objects[o].class == STRING))) {
                return unsupported(format!("ConcurrentHashMap.{name} with a key outside the single-threaded String-key model"));
            }
        }
        if path.frames.len() >= 64 {
            return unsupported("calls nested deeper than 64 (unbounded recursion?)");
        }
        if path.frames.len() == 1 && name != "<clinit>" {
            // The harness's guard is behind the path. The inputs it leaves are tried where they are few.
            let words: Vec<Bits> = self.params.iter().filter(|(_, t, _)| !matches!(t, Type::Float | Type::Double)).map(|(_, _, word)| word.clone()).collect();
            let inputs = self.b.list(&path.cond, &words).filter(|_| words.len() == self.params.len() && self.arrays.is_empty() && self.string_arrays.is_empty() && self.object_arrays.is_empty()
                // proof-03's texts of any length are inputs that no list of the parameters holds.
                && self.texts.is_empty());
            if let Some(inputs) = inputs {
                // No two paths take one input, so there are not too many of them to be kept apart.
                self.merge_after = self.merge_after.max(self.paths + 2 * inputs as u64);
            } else {
                self.b.draw(&path.cond, &words);
                self.ask_together_first(path);
            }
            self.settle_parameters(path, &mut args);
        }
        let code = self.code(&cf, name, descriptor)?;
        let mut locals: Vec<Option<Val>> = Vec::with_capacity(code.max_locals);
        for a in args {
            let wide = a.category() == 2;
            locals.push(Some(a));
            if wide {
                locals.push(None);
            }
        }
        locals.resize(code.max_locals.max(locals.len()), None);
        // What is there when the harness calls the method was there before the call; and so was what is there
        // when it calls the lemma's assumption, before that.
        if path.frames.len() == 1 && (owner == crate::harness::expr::CLAIM_CLASS && self.pure.is_some() || self.pure.as_ref().is_some_and(|(o, n, d)| o == owner && n == name && d == descriptor)) {
            path.objects.iter_mut().for_each(|o| o.given = true);
        }
        // And, in a lemma's proof, what is there when a class initializer starts: a caller may initialize the
        // class later than the proof does, after changing what was there ([`Engine::in_lemma`]).
        if name == "<clinit>" && self.pure.is_some() && !self.own_induction {
            path.objects.iter_mut().for_each(|o| o.given = true);
        }
        // What is there when the harness calls a framed method was there before the call, and the receiver and the
        // object arguments are its inputs, whose fields the harness reads after it: every other such object is one
        // the write set leaves.
        if path.frames.len() == 1 && self.frame.as_ref().is_some_and(|(o, n, d)| o == owner && n == name && d == descriptor) {
            // An array argument is no input: the harness reads no array's cells after the call.
            let inputs: Vec<usize> = locals.iter().flatten().filter_map(Val::options).flat_map(|options| options.into_iter().filter_map(|(_, t)| t)).collect();
            for (i, o) in path.objects.iter_mut().enumerate() {
                o.given = o.array.is_some() || !inputs.contains(&i);
                o.before = true;
            }
        }
        // A model run on request is what the result then rests on.
        if let Some(model) = crate::models::on_request(&cf.name).filter(|_| self.cp.runs_model(&cf.name) && !self.cp.is_application(&cf.name)) {
            self.assume_model(model);
        }
        let mut frame = Frame::new(cf.clone(), name.to_string(), code, locals);
        frame.in_initializer = path.frames.last().is_some_and(|caller| caller.in_initializer);
        path.frames.push(frame);
        Ok(None)
    }

    fn assume_model(&mut self, model: &str) {
        let text = crate::models::requested_assumption(model);
        if self.assumed.insert(text.clone()) {
            self.assumption_ids.insert(text, format!("jdk-model:{}", model.replace('/', ".")));
        }
    }

    /// Whether the path is inside the method the check proves a summary of ([`Options::pure`]), called by the
    /// harness. A summary states the method's result and nothing else, so the proof of one also shows that the
    /// method changes nothing a caller could see, and that its result does not depend on which objects its
    /// arguments are: inside it, a write to a static field, to an object that was there before the call
    /// ([`Obj::given`]) or to its array, the initialization of a class that has an initializer, and a comparison by
    /// identity of such an object that is no literal, each end the run with no verdict ([`Engine::keeps`],
    /// [`Engine::compares`]).
    fn in_summary(&self, path: &Path) -> bool {
        self.pure.as_ref().is_some_and(|(owner, name, _)| path.frames.get(1).is_some_and(|f| f.class.name == *owner && f.method == *name))
    }

    /// Whether the path is inside the method whose call a stated write set frames ([`Options::frame`]), called by
    /// the harness.
    fn in_frame(&self, path: &Path) -> bool {
        self.frame.as_ref().is_some_and(|(owner, name, _)| path.frames.get(1).is_some_and(|f| f.class.name == *owner && f.method == *name))
    }

    /// Whether the path is inside the method proved as an effect contract ([`Options::closed_frame`]), called by the
    /// harness: an effect contract stands in for the method's calls, wherever they are made, by the writes it states,
    /// so what the method writes may depend on nothing a caller can change before it calls. Inside it a read of
    /// what was there before the call ([`Obj::before`]: the receiver and the object arguments too, whose fields the
    /// proof took from their constructors run in the harness's state, and a caller may have set since or made in
    /// another state, a final field included), of a static field that is not final
    /// or a constant (a final one is what its initializer made of the state it ran in), or of the default locale, and
    /// a comparison by identity of such an object, each end the run with no verdict
    /// ([`Engine::reads`], [`Engine::compares`]).
    fn in_closed_frame(&self, path: &Path) -> bool {
        self.closed_frame && self.in_frame(path)
    }

    /// Whether the object `o` was there before the call that the path's lemma or effect contract is about: before the
    /// summarized method was entered ([`Obj::given`]), or before the framed one ([`Obj::before`]).
    fn there_before(&self, path: &Path, o: usize) -> bool {
        if self.in_closed_frame(path) {
            path.objects[o].before
        } else {
            path.objects[o].given
        }
    }

    /// Refuses, inside a summarized method, a write to the object `o` when it was there before the call (`None`:
    /// to a static field).
    /// Inside a framed method ([`Engine::in_frame`]), the same write is refused where it is to a static field or to
    /// an object that was there before the call and is none of its inputs: the write set names fields of the
    /// receiver and the object parameters only.
    fn keeps(&self, path: &Path, o: Option<usize>, what: &str) -> Result<(), Stop> {
        if self.in_summary(path) && o.map_or(true, |o| path.objects[o].given) {
            let (owner, name, _) = self.pure.as_ref().expect("in a summary");
            return unsupported(format!("{}.{name} {what}, {}", owner.replace('/', "."), self.result_only()));
        }
        if self.in_frame(path) && o.map_or(true, |o| path.objects[o].given) {
            let (owner, name, _) = self.frame.as_ref().expect("in a frame");
            let what = if o.is_some() { format!("{what} and none of its inputs") } else { what.to_string() };
            return unsupported(format!("{}.{name} {what}, outside its write set: a write set names fields of the receiver and the object parameters, and the method may write nothing else that was there before the call", owner.replace('/', ".")));
        }
        Ok(())
    }

    /// Refuses, inside a framed method ([`Engine::in_frame`]), the initialization of a class with an initializer:
    /// the static state it makes would be new to the call, and a write to it allowed, where a caller that had
    /// initialized the class before would see that write.
    fn initializes_in_frame(&self, path: &Path, class: &str) -> Result<(), Stop> {
        if self.in_frame(path) {
            let (owner, name, _) = self.frame.as_ref().expect("in a frame");
            return unsupported(format!("{}.{name} initializes the class {}, outside its write set: what the initializer makes would be new to the call, where a caller that initialized the class before has it already, and the method may write nothing that was there before the call but the fields its write set names", owner.replace('/', "."), class.replace('/', ".")));
        }
        Ok(())
    }

    /// Why a method that does more than return is refused: what would stand in for its calls states a result.
    fn result_only(&self) -> &'static str {
        if self.own_induction {
            "and the induction hypothesis states the result of its calls of itself only: it is not a method proved by induction on a measure (--decreases)"
        } else {
            "and a summary of it would state its result only: it is not a method a summary can stand in for"
        }
    }

    /// Whether the path is where a lemma must read nothing a caller can change: inside the method the check proves
    /// a summary of, or inside the lemma's own assumption or assertion, which the harness calls in the claim's
    /// class and the summary evaluates again at each call it stands in for, in the state that call is made in, or
    /// inside a class initializer the proof runs (the method's class and its superclasses, which the harness
    /// initializes, or a class the assumption uses): the lemma may read a final static field such an initializer
    /// writes, and a caller may initialize the class after changing what the initializer reads (a static field,
    /// an object, the default locale), so that the field is not what it was in the proof.
    /// Never in a proof by induction alone ([`Options::own_induction`]).
    fn in_lemma(&self, path: &Path) -> bool {
        self.pure.is_some() && !self.own_induction && (self.in_summary(path) || path.frames.get(1).is_some_and(|f| f.class.name == crate::harness::expr::CLAIM_CLASS) || self.initializer(path).is_some())
    }

    /// The class whose initializer the path is innermost in, if any.
    fn initializer<'p>(&self, path: &'p Path) -> Option<&'p str> {
        path.frames.iter().rev().find(|f| f.method == "<clinit>").map(|f| f.class.name.as_str())
    }

    /// Refuses, in a lemma's proof ([`Engine::in_lemma`]), a read of what a caller can change before it calls: a
    /// static field that is not final, a field that is not final or a cell of an object that was there before the
    /// call ([`Obj::given`]: with arguments that are primitives and Strings, one a static field leads to), the
    /// default locale. The lemma is proved from the state the harness starts in and its summary is used at every
    /// call, whatever was written before it, so a result or a statement that depends on such a read is no
    /// function of the arguments.
    fn reads(&self, path: &Path, what: impl FnOnce() -> String) -> Result<(), Stop> {
        if self.in_closed_frame(path) {
            let (owner, name, _) = self.frame.as_ref().expect("in a frame");
            return unsupported(format!("{}.{name} {}, which a caller can change before it calls, and an effect contract states what the method writes as a function of its arguments alone: it is not a method an effect contract can stand in for", owner.replace('/', "."), what()));
        }
        if self.in_lemma(path) {
            let (owner, name, _) = self.pure.as_ref().expect("in a lemma");
            if !self.in_summary(path) {
                if let Some(class) = self.initializer(path) {
                    return unsupported(format!("the initializer of {}, which the proof of the lemma about {}.{name} runs, {}, which a caller can change before it initializes the class, and a summary would state the method's result as one of its arguments only, whatever the final static fields that initializer writes then hold: it is not a method a summary can stand in for", class.replace('/', "."), owner.replace('/', "."), what()));
                }
            }
            let reader = if self.in_summary(path) { format!("{}.{name}", owner.replace('/', ".")) } else { format!("the lemma about {}.{name}, in its assumption or its assertion,", owner.replace('/', ".")) };
            return unsupported(format!("{reader} {}, which a caller can change before it calls, and a summary would state the method's result as one of its arguments only: it is not a method a summary can stand in for", what()));
        }
        Ok(())
    }

    /// Whether the field `name` of `owner` (or of the class it inherits it from) is final; a field not found is
    /// taken not to be.
    fn final_field(&self, owner: &str, name: &str, descriptor: &str) -> bool {
        let declaring = self.cp.resolve_field(owner, name, descriptor).unwrap_or_else(|| owner.to_string());
        matches!(self.cp.load(&declaring), Ok(Some(loaded)) if loaded.class.field(name).is_some_and(|f| f.is_final()))
    }

    /// Whether the static field `name` of `declaring` is a compile-time constant: final, with a `ConstantValue`
    /// attribute, so that no initializer computes it.
    fn constant_field(&self, declaring: &str, name: &str) -> bool {
        self.cp.checker_class(declaring).and_then(|cf| cf.field(name).filter(|f| f.is_static() && f.is_final()).map(|f| f.attributes.iter().any(|a| a.name == "ConstantValue"))).unwrap_or(false)
    }

    /// Refuses, inside a summarized method, a comparison by identity of a reference that may be an object that was
    /// there before the call, a literal aside (which is the same object whoever calls).
    fn compares(&self, path: &Path, v: &Val) -> Result<(), Stop> {
        if !self.in_summary(path) && !self.in_closed_frame(path) {
            return Ok(());
        }
        let given = |o: usize| self.there_before(path, o) && !path.literals.values().any(|&l| l == o);
        let may_be_given = v.options().is_some_and(|options| options.iter().filter_map(|(_, t)| *t).any(|o| given(o) || path.objects[o].same.iter().any(|(_, t)| given(*t))));
        if may_be_given && self.in_closed_frame(path) {
            let (owner, name, _) = self.frame.as_ref().expect("in a frame");
            return unsupported(format!("{}.{name} compares an object that was there before the call by identity (==), so what it writes may depend on which objects a caller passes: it is not a method an effect contract can stand in for", owner.replace('/', ".")));
        }
        if may_be_given {
            let (owner, name, _) = self.pure.as_ref().expect("in a summary");
            let stands_in = if self.own_induction { "it is not a method proved by induction on a measure (--decreases)" } else { "it is not a method a summary can stand in for" };
            return unsupported(format!("{}.{name} compares an object it was given by identity (==), so its result may depend on which objects its arguments are: {stands_in}", owner.replace('/', ".")));
        }
        Ok(())
    }

    /// [`hold`] on a path.
    fn hold(&mut self, conditions: &[Lit], what: &str, words: &[&Bits], holds: impl Fn(&[i64]) -> bool) {
        hold(&mut self.b, conditions, what, words, holds);
    }

    /// The same for what is noted of words for every path.
    fn hold_notes(&mut self) {
        if self.b.checks {
            let notes = [self.notes_of_divisors(), self.rounds.notes()].into_iter().flatten().collect();
            if let Some(wrong) = self.b.wrong_note().or_else(|| self.b.wrong_one(notes)) {
                panic!("{wrong}");
            }
        }
    }

    fn compare(&mut self, cond: Cond, x: &Bits, y: &Bits) -> Lit {
        match cond {
            Cond::Eq => self.b.eq(x, y),
            Cond::Ne => -self.b.eq(x, y),
            Cond::Lt => self.b.slt(x, y),
            Cond::Ge => -self.b.slt(x, y),
            Cond::Gt => self.b.slt(y, x),
            Cond::Le => -self.b.slt(y, x),
        }
    }

    /// A choice the JVM made when it started (its byte order, whether assertions are on) kept as the value that code
    /// stores by it: `if L; push x; goto M; L: push y; M: …`, as javac writes `$assertionsDisabled = !enabled` and
    /// `NATIVE_ORDER = big ? BIG_ENDIAN : LITTLE_ENDIAN`. A path that split here would run everything after it twice, and
    /// most code only stores the choice. Where some of it does depend on it, the path splits there.
    fn keeps_platform_choice(&mut self, path: &mut Path, c: Lit, then: usize) -> bool {
        let frame = path.frames.last().expect("a frame");
        let (at, code, pool) = (frame.at, &frame.code, &frame.class.pool);
        let Some([fallen, Insn::Goto(end), jumped]) = code.insns.get(at + 1..at + 4) else { return false };
        if then != at + 3 || code.index.get(end) != Some(&(at + 4)) {
            return false;
        }
        let by_the_jvm = |((owner, name), value): (&(String, String), &Val)| (owner == "<VM>" || name.starts_with("<VM.")) && matches!(value, Val::I(bits) if bits[0].abs() == c.abs());
        if !path.statics.iter().any(by_the_jvm) {
            return false;
        }
        let pushed = |insn: &Insn| match insn {
            Insn::IConst(n) => Some(Val::I(self.b.constant(i64::from(*n), 32))),
            // A field the path has written, of a class that is initialized, where nothing forbids reading it.
            Insn::GetStatic(field) => {
                let field = pool.member(*field).ok().filter(|m| matches!(path.classes.get(&m.owner), Some(ClassState::Done | ClassState::InProgress)))?;
                self.check_static_field_read(path, &field.owner, &field.name, &field.descriptor).ok()?;
                path.statics.get(&(field.owner.clone(), field.name.clone())).cloned()
            }
            _ => None,
        };
        let (Some(fallen), Some(jumped)) = (pushed(fallen), pushed(jumped)) else { return false };
        let Some(value) = choose(&mut self.b, c, &jumped, &fallen) else { return false };
        self.push(path, value);
        path.frames.last_mut().expect("a frame").at = at + 4;
        true
    }

    /// Run a branch's jump on that branch alone. In particular, a back edge can
    /// finish an induction step while the fall-through still reaches an assertion.
    /// next_path settles a deferred branch before jump uses any of its models.
    fn queue_jump(&mut self, mut branch: Path, target: u32) {
        branch.due = Some(Box::new(loops::Due::Jump(target)));
        self.pending.push(branch);
    }

    fn conditional(&mut self, path: &mut Path, c: Lit, target: u32) -> Step {
        let frame = path.frames.last().expect("a frame");
        let then = *frame.code.index.get(&target).ok_or_else(|| Stop::Unsupported(format!("jump to no instruction at pc {target}")))?;
        let (fall, backward) = (frame.at + 1, then <= frame.at);
        if self.keeps_platform_choice(path, c, then) {
            return Ok(None);
        }
        if backward {
            // Count the back edge on the side that takes it; `jump` does the counting once the side is chosen.
            match self.sides(path, c)? {
                Sides::Both { then_models, else_models } => {
                    let mut twin = self.split(path, c, then_models, else_models, false);
                    twin.frames.last_mut().expect("a frame").at = fall;
                    self.pending.push(twin);
                    return self.jump(path, target);
                }
                Sides::Then => {
                    path.cond.push(c);
                    return self.jump(path, target);
                }
                Sides::Else => {
                    path.cond.push(-c);
                    path.frames.last_mut().expect("a frame").at = fall;
                    return Ok(None);
                }
                Sides::Undecided { model_takes_then: true } => {
                    let mut twin = self.split_undecided(path, c, true);
                    twin.frames.last_mut().expect("a frame").at = fall;
                    self.pending.push(twin);
                    return self.jump(path, target);
                }
                Sides::Undecided { model_takes_then: false } => {
                    let twin = self.split_undecided(path, c, false);
                    self.queue_jump(twin, target);
                    path.frames.last_mut().expect("a frame").at = fall;
                    return Ok(None);
                }
            }
        }
        self.branch(path, c, then, fall)
    }

    /// A switch: each case in turn is a branch on `key == case`, the matching twin jumping to its target and the
    /// path going on to the next case; the last falls to the default.
    fn switch(&mut self, path: &mut Path, key: Bits, cases: &[(i32, u32)], default: u32) -> Step {
        for &(value, target) in cases {
            let k = self.b.constant(i64::from(value), 32);
            let c = self.b.eq(&key, &k);
            match self.sides(path, c)? {
                Sides::Both { then_models, else_models } => {
                    let twin = self.split(path, c, then_models, else_models, true);
                    self.queue_jump(twin, target);
                }
                Sides::Then => {
                    path.cond.push(c);
                    return self.jump(path, target);
                }
                Sides::Else => path.cond.push(-c),
                Sides::Undecided { model_takes_then: true } => {
                    // The twin takes the other cases: it runs the switch again, with this case decided against.
                    let mut twin = self.split_undecided(path, c, true);
                    twin.frames.last_mut().expect("a frame").stack.push(Val::I(key.clone()));
                    self.pending.push(twin);
                    return self.jump(path, target);
                }
                Sides::Undecided { model_takes_then: false } => {
                    let twin = self.split_undecided(path, c, false);
                    self.queue_jump(twin, target);
                }
            }
        }
        self.jump(path, default)
    }

    fn arith(&mut self, path: &mut Path, op: ArithOp, kind: Kind) -> Step {
        let width = match kind {
            Kind::Int => 32,
            Kind::Long => 64,
            _ => return unsupported(format!("floating point arithmetic {kind:?} {op:?}")),
        };
        let wrap = |b: Bits| if width == 64 { Val::J(b) } else { Val::I(b) };
        if op == ArithOp::Neg {
            let x = if width == 64 { self.pop_long(path)? } else { self.pop_int(path)? };
            let r = self.b.neg(&x);
            self.push(path, wrap(r));
            self.advance(path);
            return Ok(None);
        }
        // Shift amounts are ints whatever the shifted value's width.
        let y = if width == 64 && !matches!(op, ArithOp::Shl | ArithOp::Shr | ArithOp::Ushr) { self.pop_long(path)? } else { self.pop_int(path)? };
        let x = if width == 64 { self.pop_long(path)? } else { self.pop_int(path)? };
        let r = match op {
            ArithOp::Add => self.b.add(&x, &y),
            ArithOp::Sub => {
                self.subtracted(path, &x, &y);
                self.b.sub(&x, &y)
            }
            ArithOp::Mul => match self.multiplied_back(path, &x, &y)? {
                Some(product) => product,
                None => self.b.mul_lazy(&x, &y),
            },
            ArithOp::Div | ArithOp::Rem => {
                let zero = self.b.is_zero(&y);
                let known = match self.b.constant_value(&y) {
                    Some(d) if d != 0 => Some(self.divided_by(path, &x, d)?),
                    _ => self.divided_by_few(path, &x, &y)?,
                };
                let (q, r) = known.unwrap_or_else(|| self.b.sdivrem_lazy(&x, &y));
                if let Some(d) = self.b.constant_value(&y).filter(|d| *d > 1 && d.count_ones() == 1) {
                    self.halved(&q, &x, &self.b.constant(d.trailing_zeros().into(), 32));
                }
                let result = if op == ArithOp::Div { q } else { r };
                self.hold(&path.cond, "a division", &[&result, &x, &y], |v| v[2] == 0 || v[0] == computed(op, width, v[1], v[2]));
                self.b.note_few(&path.cond, &result);
                let value = wrap(result);
                return self.branch_throw(path, zero, "java/lang/ArithmeticException", value);
            }
            ArithOp::Shl => self.b.shl(&x, &y),
            ArithOp::Shr | ArithOp::Ushr => match self.reciprocal_quotient(path, &x, &y, op == ArithOp::Shr)? {
                Some(quotient) => quotient,
                None => {
                    let r = if op == ArithOp::Shr { self.b.shr(&x, &y) } else { self.b.ushr(&x, &y) };
                    self.shifted(&r, &x, &y, op == ArithOp::Shr);
                    r
                }
            },
            ArithOp::And => self.b.and_bits(&x, &y),
            ArithOp::Or => self.b.or_bits(&x, &y),
            ArithOp::Xor => self.b.xor_bits(&x, &y),
            ArithOp::Neg => unreachable!(),
        };
        let r = if matches!(op, ArithOp::Add | ArithOp::Sub | ArithOp::Or) { self.read_back(path, r)? } else { r };
        let r = if matches!(op, ArithOp::Add | ArithOp::Sub) { self.b.at_every_position(&path.cond, &r).unwrap_or(r) } else { r };
        self.hold(&path.cond, "a result", &[&r, &x, &y], |v| v[0] == computed(op, width, v[1], v[2]));
        self.push(path, wrap(r));
        self.advance(path);
        Ok(None)
    }

    /// The JDK's static methods the engine models: the arithmetic of `Math` and the integer wrappers from their one
    /// table ([`integers`]), which the gap scan reads too, and the models over references, strings and the runtime.
    fn call_jdk_static(&mut self, path: &mut Path, owner: &str, name: &str, descriptor: &str, parsed: &MethodDescriptor, args: Vec<Val>) -> Step {
        if floating::models_static(owner, name, descriptor) {
            return self.floating_static(path, owner, name, &args);
        }
        // The JVM's own objects ([`runtime`]): a class by name, a logger. Where the arguments are not ones it
        // answers for, the call is the gap it was.
        // ASCII character classification and conversion of a code point to UTF-16 units.
        if strings::models_static(owner, name, descriptor) {
            if let ("toChars", [Val::I(ch)]) = (name, args.as_slice()) {
                return self.to_chars(path, ch);
            }
            return self.ascii_character_class(path, name, &args);
        }
        if runtime::models_static(owner, name, descriptor) || regex::models_static(owner, name, descriptor) || bytes::models_static(owner, name, descriptor) || locale::models_static(owner, name, descriptor) {
            let modelled = if runtime::models_static(owner, name, descriptor) {
                self.runtime_static(path, owner, name, &args)
            } else if locale::models_static(owner, name, descriptor) {
                self.locale_static(path, name, &args)
            } else if bytes::models_static(owner, name, descriptor) {
                self.bytes_static(path, owner, name, descriptor, &args)
            } else {
                self.regex_static(path, owner, name, &args)
            };
            return match modelled {
                Some(step) => step,
                None => {
                    if let Some(end) = self.meet(path, GapKind::JdkStaticMethod, owner, name, descriptor) {
                        return Ok(Some(end));
                    }
                    if let Type::Object(class) = &parsed.ret {
                        let r = self.assumed(path, class);
                        self.push(path, Val::R(Some(r)));
                    }
                    self.advance(path);
                    Ok(None)
                }
            };
        }
        // The models over references ([`models_jdk_reference_static`]), whose arguments are known objects or null.
        match (owner, name, args.as_slice()) {
            // The object itself, or a NullPointerException; the message of the second form is one no proof observes.
            ("java/util/Objects", "requireNonNull", [Val::R(object), ..]) => {
                if object.is_none() {
                    return self.raise(path, "java/lang/NullPointerException");
                }
                self.push(path, Val::R(*object));
                self.advance(path);
                return Ok(None);
            }
            // A regex that is a constant of the plain form ([`crate::jdk_facts::plain_regex`]) compiles: a new
            // Pattern, an object with no content, whose methods are the JDK calls they were. Any other regex is the
            // gap the call was, since whether it compiles is the JDK's parser's to say.
            ("java/util/regex/Pattern", "compile", [Val::R(regex)]) => {
                let Some(o) = *regex else { return self.raise(path, "java/lang/NullPointerException") };
                // A String the engine holds as a regular expression ([`regex`]) compiles to its pieces.
                if let Some(step) = self.compile_source(path, o) {
                    return step;
                }
                let units = path.objects[o].content().and_then(|s| {
                    let length = usize::try_from(self.b.constant_value(&s.length)?).ok()?;
                    s.cells.get(..length)?.iter().map(|c| self.b.constant_value(c).map(|u| u as u16)).collect::<Option<Vec<u16>>>()
                });
                if !units.is_some_and(|u| crate::jdk_facts::plain_regex(&u)) {
                    return Ok(self.meet(path, GapKind::JdkStaticMethod, owner, name, descriptor));
                }
                let r = self.alloc(path, "java/util/regex/Pattern");
                self.push(path, Val::R(Some(r)));
                self.advance(path);
                return Ok(None);
            }
            _ => {}
        }
        let bits = |v: &Val| match v {
            Val::I(b) | Val::J(b) => Some(b.clone()),
            Val::R(_) | Val::C(_) | Val::Unobserved(_) | Val::Handle(_) => None,
        };
        let a: Vec<Bits> = match args.iter().map(bits).collect::<Option<Vec<_>>>() {
            Some(a) => a,
            None => return unsupported(format!("{}.{name}{descriptor}", owner.replace('/', "."))),
        };
        let wrap = |b: Bits| if b.len() == 64 { Val::J(b) } else { Val::I(b) };
        let Some(method) = integers::method(owner, name, descriptor) else {
            return unsupported(format!("{}.{name}{descriptor}", owner.replace('/', ".")));
        };
        if let (integers::Method::FloorDiv | integers::Method::FloorMod, Some(d)) = (method, a.get(1).and_then(|d| self.b.constant_value(d)).filter(|&d| d > 1)) {
            if let Some((quotient, left)) = self.floor_of_sum(path, &a[0], d)? {
                let value = if method == integers::Method::FloorDiv { quotient } else { left };
                self.hold(&path.cond, "a floor", &[&value, &a[0]], |v| v[0] == if method == integers::Method::FloorDiv { v[1].div_euclid(d) } else { v[1].rem_euclid(d) });
                self.b.note_few(&path.cond, &value);
                let value = if parsed.ret == Type::Long { value } else { self.b.trunc(&value, 32) };
                self.push(path, wrap(value));
                self.advance(path);
                return Ok(None);
            }
        }
        let (value, overflow) = method.circuit(&mut self.b, &a, parsed.ret != Type::Long);
        if overflow != FALSE {
            return self.branch_throw(path, overflow, "java/lang/ArithmeticException", wrap(value));
        }
        self.push(path, wrap(value));
        self.advance(path);
        Ok(None)
    }
}

/// The environment variable that has a release build check its steps as a debug build does ([`hold`]), where it is `1`. It reaches
/// the checks that a proof driver or a job runs, as the solver's does ([`sat::ENV`]).
pub const STEPS_ENV: &str = "JVMCONTRACT_CHECK_STEPS";

/// Whether steps are checked in this process.
fn checks_steps() -> bool {
    static ASKED: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    cfg!(debug_assertions) || *ASKED.get_or_init(|| std::env::var_os(STEPS_ENV).is_some_and(|said| said == "1"))
}

/// Where steps are checked, stops if what a rule gave on the path of these conditions is not so at one of the inputs that were
/// listed or drawn for the claim and take the path. `holds` says it of the words' values there. A wrong rule is found this
/// way whatever the claim is, and where the answer happens to be right.
fn hold(b: &mut Blaster, conditions: &[Lit], what: &str, words: &[&Bits], holds: impl Fn(&[i64]) -> bool) {
    if b.checks {
        if let Some(values) = b.refuted(conditions, words, holds) {
            panic!("{what} is wrong on a path where the words are {values:?}");
        }
    }
}

/// What the JVM computes of two ints or longs. A divisor is not zero.
fn computed(op: ArithOp, width: usize, x: i64, y: i64) -> i64 {
    macro_rules! of {
        ($signed:ty, $unsigned:ty) => {{
            let (x, y, by) = (x as $signed, y as $signed, y as u32);
            i64::from(match op {
                ArithOp::Add => x.wrapping_add(y),
                ArithOp::Sub => x.wrapping_sub(y),
                ArithOp::Mul => x.wrapping_mul(y),
                ArithOp::Div => x.wrapping_div(y),
                ArithOp::Rem => x.wrapping_rem(y),
                ArithOp::Shl => x.wrapping_shl(by),
                ArithOp::Shr => x.wrapping_shr(by),
                ArithOp::Ushr => (x as $unsigned).wrapping_shr(by) as $signed,
                ArithOp::And => x & y,
                ArithOp::Or => x | y,
                ArithOp::Xor => x ^ y,
                ArithOp::Neg => x.wrapping_neg(),
            })
        }};
    }
    if width == 32 { of!(i32, u32) } else { of!(i64, u64) }
}

/// Whether the engine models the String method `owner.name(descriptor)` on a String whose content it holds
/// ([`Engine::string_method`]); the engine and the gap scan share it.
pub fn models_string_method(owner: &str, name: &str, descriptor: &str) -> bool {
    owner == STRING && (matches!((name, descriptor), ("length", "()I") | ("isEmpty", "()Z") | ("charAt", "(I)C") | ("equals", "(Ljava/lang/Object;)Z") | ("hashCode", "()I") | ("startsWith", "(Ljava/lang/String;)Z") | ("toString", "()Ljava/lang/String;")) || strings::models(name, descriptor) || locale::models_string(name, descriptor) || regex::models_string(name, descriptor) || bytes::models_string(name, descriptor) || crate::models::entry(STRING, name, descriptor).is_some())
}

/// Whether [`Engine::call_jdk_static`] models the static call `owner.name(descriptor)` over integers and booleans, by
/// the table the engine runs it from ([`integers`]): such a call is reproduced exactly, and no gap.
pub fn models_jdk_static(owner: &str, name: &str, descriptor: &str) -> bool {
    integers::method(owner, name, descriptor).is_some()
}

/// Whether [`Engine::call_jdk_static`] models the static call `owner.name(descriptor)` over references:
/// `Objects.requireNonNull` of an object, with or without a message, and `Pattern.compile` of a regex (where it is a
/// constant of the plain form, [`crate::jdk_facts::plain_regex`]; on any other the engine meets the call as the gap it
/// was, where it runs it); or where its arguments let it be, the gap it was elsewhere: the calls of [`runtime`],
/// [`regex`], [`bytes`] and [`locale`], and ASCII character classification ([`strings`]).
pub fn models_jdk_reference_static(owner: &str, name: &str, descriptor: &str) -> bool {
    matches!(
        (owner, name, descriptor),
        ("java/util/Objects", "requireNonNull", "(Ljava/lang/Object;)Ljava/lang/Object;" | "(Ljava/lang/Object;Ljava/lang/String;)Ljava/lang/Object;") | ("java/util/regex/Pattern", "compile", "(Ljava/lang/String;)Ljava/util/regex/Pattern;")
    ) || runtime::models_static(owner, name, descriptor)
        || strings::models_static(owner, name, descriptor)
        || regex::models_static(owner, name, descriptor)
        || bytes::models_static(owner, name, descriptor)
        || locale::models_static(owner, name, descriptor)
        || crate::models::entry(owner, name, descriptor).is_some()
}

impl Blaster {
    /// The solver by name alone, as [`Outcome::solver`] gives it: the first word of its signature (`CaDiCaL`).
    fn signature(&self) -> String {
        self.solver_signature().split_whitespace().next().unwrap_or_default().to_string()
    }

    /// A cell of an array of `element`s as the value a load pushes: extended to an int, without sign for a
    /// boolean or a char and with it for a byte or a short, or left a long.
    fn extend_cell(&self, element: &Type, cell: &Bits) -> Bits {
        match element {
            Type::Boolean | Type::Char => self.zext(cell, 32),
            Type::Byte | Type::Short => self.sext(cell, 32),
            _ => cell.clone(),
        }
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use crate::classfile::flags;
    use crate::classfile::writer::{ClassWriter, CodeBuilder, MethodWriter};

    /// A path under these conditions, with nothing on it.
    fn path_on(cond: Vec<Lit>) -> Path {
        Path { frames: Vec::new(), cond, models: Vec::new(), undecided: false, resumed: false, objects: Vec::new(), literals: BTreeMap::new(), classes: BTreeMap::new(), unheld_statics: Default::default(), statics: BTreeMap::new(), probing: None, unbound_platform_value: None, loose: false, summarized: Default::default(), calls: Default::default(), decided: Vec::new(), returned: false, due: None }
    }

    // guards: esc-a609bd0c7ff8400290fd221788e8a302
    #[test]
    fn a_join_cannot_give_two_live_objects_one_loop_allocation_number() {
        let key = Obj::new("java/lang/ThreadLocal");
        let first = Path {
            frames: Vec::new(), cond: Vec::new(), models: Vec::new(), undecided: false, resumed: false, objects: vec![key],
            literals: BTreeMap::new(), classes: BTreeMap::new(), unheld_statics: Default::default(),
            statics: BTreeMap::from([(("Caller".into(), "key".into()), Val::R(Some(0)))]),
            probing: None, due: None, unbound_platform_value: None, loose: false, summarized: Default::default(), calls: Default::default(),
            ..path_on(Vec::new())
        };
        let mut second = first.clone();
        assert_eq!(align(&first, &second), Some(vec![0]));
        second.objects[0].fields.insert(thread_locals::BINDING.into(), Val::R(None));
        assert!(align(&first, &second).is_none());
        assert!(align(&second, &first).is_none());
        // Different keys really are different allocations and can coexist.
        second.objects[0].made = Obj::new("java/lang/ThreadLocal").made;
        assert_eq!(align(&first, &second), Some(vec![1]));
    }

    /// A call's record names its result by the object's number ([`ties::Call`]), and a later call of the same code
    /// on equal inputs takes that object's cells or the object itself. When a merge drops the objects the state
    /// no longer reaches and numbers the rest again ([`collect`]), the record follows: a result still reached is
    /// named by its new number, and one let go of is no longer the record's, since its number may be another
    /// object's now. Before, the records kept the old numbers: the first named the array that moved into its place.
    #[test]
    fn a_calls_record_names_its_result_by_the_number_a_merge_gives_it() {
        let mut path = path_on(Vec::new());
        path.objects = vec![Obj::new("[B"), Obj::new("[I"), Obj::new("[B")];
        // The state reaches the third object alone; the first was a call's result and nothing holds it now.
        path.statics.insert(("app/A".into(), "kept".into()), Val::R(Some(2)));
        path.calls = Rc::new(vec![ties::Call::returning(1, Val::R(Some(0))), ties::Call::returning(2, Val::R(Some(2)))]);
        collect(&mut path);
        assert_eq!(path.objects.len(), 1);
        assert!(path.calls[0].result.is_none(), "a result let go of: {:?}", path.calls[0].result);
        assert!(matches!(path.calls[1].result, Some(Val::R(Some(0)))), "a result reached, by its new number: {:?}", path.calls[1].result);
    }

    #[test]
    fn absorb_preserves_each_predecessors_opaque_string_result() {
        let mut b = Blaster::new();
        let guard = b.fresh(1)[0];
        let predecessor = |condition, first, second, branch_call| {
            let mut string = Obj::new(STRING);
            string.limit = Some(ties::ONE_FUNCTION_RESULT.into());
            let mut path = Path {
                objects: vec![string.clone(), string],
                statics: BTreeMap::from([
                    (("app/Caller".into(), "a".into()), Val::R(Some(first))),
                    (("app/Caller".into(), "b".into()), Val::R(Some(second))),
                ]),
                calls: Rc::new(vec![
                    ties::Call::returning(1, Val::R(Some(0))), ties::Call::returning(2, Val::R(Some(1))),
                    ties::Call::returning(branch_call, Val::R(Some(0))),
                ]),
                ..path_on(vec![condition])
            };
            collect(&mut path);
            path
        };
        // Both calls precede the fork. The caller swaps its two live roots on only one branch,
        // so collection assigns opposite object numbers to the same two call results.
        let mut left = predecessor(guard, 0, 1, 3);
        let right = predecessor(-guard, 1, 0, 4);
        assert!(same_shape(&left, &right));
        Engine::absorb(&mut b, &mut left, &right);
        assert_eq!(left.calls.iter().map(|c| c.id).collect::<Vec<_>>(), vec![1, 2]);
        let choices = |i: usize| left.calls[i].result.as_ref().unwrap().options().unwrap();
        assert_eq!(choices(0), vec![(guard, Some(0)), (-guard, Some(1))]);
        assert_eq!(choices(1), vec![(-guard, Some(0)), (guard, Some(1))]);
    }

    /// Two paths both decide that a position is below ten, one as it is below five and the other as three times it is below
    /// thirty. What they join under says the same. It stays on the merged path, which is told apart from the next one by it.
    #[test]
    fn a_joined_condition_is_not_left_out_for_one_that_follows_from_it() {
        let mut b = Blaster::new();
        b.defer();
        let (day, guard) = b.cycled(64, &bits::Shape { units: Vec::new(), size: 1461, offset: 0 }, (i64::MIN.into(), i64::MAX.into()));
        let day = b.cycled_literals()[day.len()..].to_vec();
        let [three, five, ten, fifteen, twenty, thirty] = [3, 5, 10, 15, 20, 30].map(|n| b.constant(n, 64));
        let [below_five, below_ten, below_twenty] = [five, ten, twenty].map(|n| b.slt(&day, &n));
        let thrice = b.mul(&day, &three);
        let below_thirty = b.slt(&thrice, &thirty);
        assert_ne!(below_thirty, below_ten);
        let path = |conditions: &[Lit], decided: &[Lit]| Path { decided: decided.to_vec(), ..path_on([&guard, conditions].concat()) };
        let mut merged = path(&[below_five, below_ten], &[below_ten]);
        Engine::absorb(&mut b, &mut merged, &path(&[-below_five, below_thirty, below_ten], &[below_ten]));
        assert_eq!(merged.decided, vec![below_ten]);
        Engine::absorb(&mut b, &mut merged, &path(&[-below_ten, -below_twenty], &[]));
        let between = b.eq(&day, &fifteen);
        assert!(b.at_all(&merged.cond, -between), "neither path is at the fifteenth day");
        assert!(!b.at_all(&merged.cond, below_ten) && !b.at_all(&merged.cond, -below_twenty));
    }

    /// The module's table says what the engine does with every instruction the decoder gives (each opcode decoded
    /// on its own, its operands zero), and the gap table of [`gaps`] has a row for every kind of gap: a new
    /// instruction or kind fails here until the tables say how it is treated.
    #[test]
    fn the_module_docs_say_what_the_engine_does_with_every_instruction() {
        let docs = |source: &str| source.lines().take_while(|l| l.starts_with("//!")).collect::<Vec<_>>().join("\n");
        let engine = docs(include_str!("mod.rs"));
        let table = engine.split("| Instructions | Treatment |").nth(1).expect("the table of instructions");
        let row = |insn: &Insn| -> &'static str {
            let float = |k: &Kind| matches!(k, Kind::Float | Kind::Double);
            match insn {
                Insn::Nop => "`nop`",
                Insn::AConstNull => "`aconst_null`",
                Insn::IConst(_) => "`iconst`",
                Insn::LConst(_) => "`lconst`",
                Insn::FConst(_) => "`fconst`",
                Insn::DConst(_) => "`dconst`",
                Insn::Ldc(_) => "`ldc` of an int or a long",
                Insn::Load(k, _) | Insn::Store(k, _) | Insn::Return(Some(k)) if float(k) => "floating-point loads",
                Insn::Arith(_, k) if float(k) => "floating point arithmetic",
                Insn::Convert(k, n) if float(k) || matches!(n, Narrow::To(t) if float(t)) => "floating point",
                Insn::Load(..) => "`iload`",
                Insn::Store(..) => "`istore`",
                Insn::ArrayLoad(ArrayKind::Ref) | Insn::ArrayStore(ArrayKind::Ref) => "`aaload`/`aastore`",
                Insn::ArrayLoad(ArrayKind::Float | ArrayKind::Double) | Insn::ArrayStore(ArrayKind::Float | ArrayKind::Double) => "array cells",
                Insn::ArrayLoad(_) => "`iaload` … `saload`",
                Insn::ArrayStore(_) => "`iastore` … `sastore`",
                Insn::Pop => "`pop`",
                Insn::Pop2 => "`pop2`",
                Insn::Dup => "`dup`",
                Insn::DupX1 => "`dup_x1`",
                Insn::DupX2 => "`dup_x2`",
                Insn::Dup2 => "`dup2`",
                Insn::Dup2X1 => "`dup2_x1`",
                Insn::Dup2X2 => "`dup2_x2`",
                Insn::Swap => "`swap`",
                Insn::Arith(..) => "`iadd` … `lxor`",
                Insn::IInc(..) => "`iinc`",
                Insn::Convert(..) => "`i2l`",
                Insn::Cmp(c) if c.kind == Kind::Long => "`lcmp`",
                Insn::Cmp(_) => "`fcmpl`",
                Insn::If(..) => "`ifeq`",
                Insn::IfICmp(..) => "`if_icmpeq`",
                Insn::IfACmp(..) => "`if_acmpeq`/`if_acmpne`",
                Insn::IfNull(_) => "`ifnull`",
                Insn::IfNonNull(_) => "`ifnonnull`",
                Insn::Goto(_) => "`goto`",
                Insn::Jsr(_) | Insn::Ret(_) => "`jsr`/`ret`",
                Insn::TableSwitch { .. } => "`tableswitch`",
                Insn::LookupSwitch { .. } => "`lookupswitch`",
                Insn::Return(_) => "`ireturn` … `return`",
                Insn::GetStatic(_) => "`getstatic`",
                Insn::PutStatic(_) => "`putstatic`",
                Insn::GetField(_) => "`getfield`",
                Insn::PutField(_) => "`putfield`",
                Insn::InvokeVirtual(_) => "`invokevirtual`",
                Insn::InvokeSpecial(_) => "`invokespecial`",
                Insn::InvokeStatic(_) => "`invokestatic`",
                Insn::InvokeInterface(_) => "`invokeinterface`",
                Insn::InvokeDynamic(_) => "`invokedynamic` string concatenation",
                Insn::New(_) => "`new`",
                Insn::NewArray(_) => "`newarray`",
                Insn::ANewArray(_) => "`anewarray`",
                Insn::ArrayLength => "`arraylength`",
                Insn::AThrow => "`athrow`",
                Insn::CheckCast(_) => "`checkcast`",
                Insn::InstanceOf(_) => "`instanceof`",
                Insn::MonitorEnter => "`monitorenter`",
                Insn::MonitorExit => "`monitorexit`",
                Insn::MultiANewArray(..) => "`multianewarray`",
            }
        };
        let mut decoded = 0;
        for op in 0u8..=255 {
            let mut bytes = vec![op];
            bytes.resize(32, 0);
            let Ok(insns) = crate::classfile::bytecode::decode(&bytes) else { continue };
            let insn = &insns[0].1;
            decoded += 1;
            assert!(table.contains(row(insn)), "opcode {op:#04x} ({insn:?}): the module's table has no row with {}", row(insn));
        }
        assert!(decoded >= 200, "every opcode of the JVM decodes, {decoded} did");
        for row in ["implemented", "modelled", "gap", "refused"] {
            assert!(table.contains(&format!("| {row}")), "a row of what is {row}");
        }
        let kinds = docs(include_str!("gaps.rs"));
        for kind in GapKind::ALL {
            assert!(kinds.contains(&format!("| `{}` |", kind.name())), "the gap table has a row for {}", kind.name());
            assert!(table.contains(&format!("`{}`", kind.name())), "the instruction table says where a {} gap is met", kind.name());
        }
    }

    /// A harness-shaped class: `static void check(int a, int b)` whose body `build` writes, failing by throwing an
    /// `AssertionError` at the label `fail`.
    pub(crate) fn harness(descriptor: &str, build: impl FnOnce(&mut CodeBuilder, &mut ClassWriter, crate::classfile::writer::Label)) -> ClassPath {
        let mut writer = ClassWriter::new("Check");
        writer.default_constructor();
        let mut code = CodeBuilder::new();
        code.max_locals = 8;
        code.max_stack = 8;
        let fail = code.label();
        build(&mut code, &mut writer, fail);
        code.return_(None);
        code.bind(fail);
        let error = writer.pool.class("java/lang/AssertionError");
        let init = writer.pool.method_ref("java/lang/AssertionError", "<init>", "()V");
        code.op_u16(0xbb, error);
        code.op(0x59);
        code.op_u16(0xb7, init);
        code.op(0xbf);
        writer.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: "check".into(), descriptor: descriptor.into(), code: Some(code) });
        let dir = tempfile::tempdir().unwrap();
        std::fs::write(dir.path().join("Check.class"), writer.to_bytes()).unwrap();
        let mut cp = ClassPath::new();
        cp.add(dir.path()).unwrap();
        std::mem::forget(dir);
        cp
    }

    pub(super) fn run(cp: &ClassPath) -> Outcome {
        check(cp, "Check", "check", &Options::default()).unwrap()
    }

    #[test]
    fn big_integer_factory_allocations_and_cache_reads_follow_the_selected_jdk() {
        let distinct = |n| harness("()V", |code, writer, fail| {
            let value = writer.pool.long(n);
            let factory = writer.pool.method_ref("java/math/BigInteger", "valueOf", "(J)Ljava/math/BigInteger;");
            code.ldc2(value);
            code.op_u16(0xb8, factory);
            code.op(0x59); // dup
            code.if_null(fail);
            code.ldc2(value);
            code.op_u16(0xb8, factory);
            let different = code.label();
            code.if_acmpne(different);
            code.goto(fail);
            code.bind(different);
        });
        let without_image = run(&distinct(1_000_000_000));
        assert_eq!(without_image.verdict, Verdict::Unverifiable);
        assert!(without_image.problem.unwrap().contains("BigInteger.valueOf"));
        for n in [1_000_000_000, i64::MIN, 0, 1, -1] {
            let cp = distinct(n).with_default_jdk();
            if !cp.has_jdk() { return; }
            let result = run(&cp);
            if n == 1_000_000_000 || n == i64::MIN {
                assert_eq!(result.verdict, Verdict::Verified, "{n}: {:?}", result.problem);
            } else {
                assert_eq!(result.verdict, Verdict::Unverifiable, "{n}: cached objects can be identical");
                assert!(result.problem.as_deref().is_some_and(|p| p.contains("static field java.math.BigInteger.")), "{n}: {:?}", result.problem);
            }
        }
    }

    /// `a[0] = 1; b[0] = 2; a[0] == 1`, which holds unless `a` and `b` are one array, over arrays of length 1 at
    /// least: a parameter that may be the same array as another is a choice between its own and the other's.
    #[test]
    fn array_parameters_that_may_be_one_array_are_a_choice_and_the_witness_says_which() {
        let cp = harness("([I[I)V", |code, _, fail| {
            let skip = code.label();
            for a in [0, 1] {
                code.load(Kind::Ref, a);
                code.op(0xbe); // arraylength
                code.if_zero(Cond::Eq, skip);
            }
            for (a, v) in [(0, 1), (1, 2)] {
                code.load(Kind::Ref, a);
                code.iconst(0);
                code.iconst(v);
                code.op(0x4f); // iastore
            }
            code.load(Kind::Ref, 0);
            code.iconst(0);
            code.op(0x2e); // iaload
            code.iconst(1);
            code.if_icmp(Cond::Ne, fail);
            code.bind(skip);
        });
        let distinct = run(&cp);
        assert_eq!(distinct.verdict, Verdict::Verified, "{:?}", distinct.problem);
        for merge_after in [0, u64::MAX] {
            let parameters = Parameters { may_alias: vec![vec![0, 1]], ..Parameters::default() };
            let out = check(&cp, "Check", "check", &Options { parameters, merge_after, ..Options::default() }).unwrap();
            assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
            assert_eq!(out.raw_same, BTreeMap::from([(1, 0)]), "b is a's array");
            assert_eq!(out.raw_arrays[&1], out.raw_arrays[&0], "and has its elements");
        }
    }

    /// `a.length >= 0`, which an array parameter that may be null refutes with a `NullPointerException` the
    /// harness doesn't catch: the engine says so, and with the null checked first, the claim holds.
    #[test]
    fn an_array_parameter_that_may_be_null_is_null_on_some_path() {
        let length = |guarded: bool| {
            harness("([I)V", move |code, _, fail| {
                let done = code.label();
                if guarded {
                    code.load(Kind::Ref, 0);
                    code.if_null(done);
                }
                code.load(Kind::Ref, 0);
                code.op(0xbe); // arraylength
                code.if_zero(Cond::Lt, fail);
                code.bind(done);
            })
        };
        let nullable = |cp: &ClassPath| check(cp, "Check", "check", &Options { parameters: Parameters { nullable: vec![0], ..Parameters::default() }, ..Options::default() }).unwrap();
        assert_eq!(run(&length(false)).verdict, Verdict::Verified, "never null by default");
        let unguarded = nullable(&length(false));
        assert_eq!(unguarded.verdict, Verdict::Unverifiable);
        assert!(unguarded.problem.as_deref().unwrap_or("").contains("NullPointerException"), "{:?}", unguarded.problem);
        assert_eq!(nullable(&length(true)).verdict, Verdict::Verified);
        // A null that fails the claim is the witness's.
        let fails_on_null = harness("([I)V", |code, _, fail| {
            code.load(Kind::Ref, 0);
            code.if_null(fail);
        });
        let out = nullable(&fails_on_null);
        assert_eq!(out.verdict, Verdict::Violation);
        assert_eq!(out.raw_arrays[&0], None);
        assert!(out.raw_same.is_empty());
    }

    #[test]
    fn a_tautology_is_verified_and_a_falsifiable_claim_refuted_with_its_input() {
        // a + b == b + a
        let cp = harness("(II)V", |code, _, fail| {
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x60); // iadd
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 0);
            code.op(0x60);
            code.if_icmp(Cond::Ne, fail);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!(out.solves, 0, "both sides are the same gates, so the comparison folds to a constant and no solver call is needed");

        // a * 2 == a + a holds; a * a >= 0 does not (overflow), and the input that breaks it is reported.
        let cp = harness("(I)V", |code, _, fail| {
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 0);
            code.op(0x68); // imul
            code.if_zero(Cond::Lt, fail);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        let a: i32 = out.raw_inputs[&0].parse().unwrap();
        assert!(a.wrapping_mul(a) < 0, "{a}");
    }

    #[test]
    fn a_branch_costs_one_solver_call_and_a_condition_taken_before_none() {
        // `if (a >= b) return; if (a >= b) fail; return`: the first branch asks the solver about the one side
        // the path's model does not take, and the second is on the literal the path already took.
        let cp = harness("(II)V", |code, _, fail| {
            let done = code.label();
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.if_icmp(Cond::Ge, done);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.if_icmp(Cond::Ge, fail);
            code.bind(done);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!((out.paths, out.solves), (2, 1));

        // Two independent branches: four paths, and three solver calls (one per branch point explored), where
        // asking about both sides of each would take six.
        let cp = harness("(II)V", |code, _, _| {
            let second = code.label();
            let done = code.label();
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.if_icmp(Cond::Lt, second);
            code.bind(second);
            code.load(Kind::Int, 0);
            code.iconst(5);
            code.if_icmp(Cond::Lt, done);
            code.bind(done);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!((out.paths, out.merges, out.solves), (4, 0, 3));

        // Merged from the start, the two paths through the first branch are one again at the join after it, so
        // the second is explored once, on the merged path, and its two paths are one at the end: three paths, two
        // merges and two solver calls.
        let out = check(&cp, "Check", "check", &Options { merge_after: 0, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!((out.paths, out.merges, out.solves), (3, 2, 2));
    }

    #[test]
    fn paths_are_merged_at_a_join_and_a_violation_through_one_is_found_with_its_input() {
        // `x = a < b ? a : b; if (x != a) fail`: the two assignments meet at the comparison, which runs once on the
        // merged path; the violation on it needs the else side of the first branch, and the solver names an input
        // that takes it. The merged path goes to the failure itself, so its twin (the return) is never run.
        let cp = harness("(II)V", |code, _, fail| {
            let else_ = code.label();
            let join = code.label();
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.if_icmp(Cond::Ge, else_);
            code.load(Kind::Int, 0);
            code.store(Kind::Int, 2);
            code.goto(join);
            code.bind(else_);
            code.load(Kind::Int, 1);
            code.store(Kind::Int, 2);
            code.bind(join);
            code.load(Kind::Int, 2);
            code.load(Kind::Int, 0);
            code.if_icmp(Cond::Ne, fail);
        });
        let merged = Options { merge_after: 0, ..Options::default() };
        let out = check(&cp, "Check", "check", &merged).unwrap();
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        assert_eq!((out.paths, out.merges), (2, 1), "{}", out.summary());
        let (a, b): (i64, i64) = (out.raw_inputs[&0].parse().unwrap(), out.raw_inputs[&1].parse().unwrap());
        assert!(a > b, "{a} {b}");
        assert_eq!(out.stage.as_deref(), Some("[0:20]"));

        // Eight independent branches in a row (`if ((a >>> i & 1) != 0) b += 1` for each bit i): nine paths
        // merged, not 256, and the claim after them still holds.
        let cp = harness("(II)V", |code, _, fail| {
            for i in 0..8u8 {
                let join = code.label();
                code.load(Kind::Int, 0);
                code.iconst(i as i32);
                code.op(0x7c);
                code.iconst(1);
                code.op(0x7e);
                code.if_zero(Cond::Eq, join);
                code.load(Kind::Int, 1);
                code.iconst(1);
                code.op(0x60);
                code.store(Kind::Int, 1);
                code.bind(join);
            }
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 0);
            code.if_icmp(Cond::Ne, fail);
        });
        let out = check(&cp, "Check", "check", &merged).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!((out.paths, out.merges), (9, 8), "{}", out.summary());
        // Unmerged until the budget: every path on its own.
        let out = check(&cp, "Check", "check", &Options { merge_after: 1000, ..Options::default() }).unwrap();
        assert_eq!((out.verdict, out.paths, out.merges), (Verdict::Verified, 256, 0), "{}", out.summary());
        // With the budget inside the search, the paths explored after it are merged: fewer than 256, more than 9.
        let out = check(&cp, "Check", "check", &Options { merge_after: 16, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert!(out.paths > 9 && out.paths < 256 && out.merges > 0, "{}", out.summary());
    }

    #[test]
    fn division_by_zero_is_an_exception_path_and_handlers_catch_by_class() {
        // a / b throws ArithmeticException exactly when b == 0 (the handler asserts b == 0, the normal path
        // b != 0), and on a concrete input the quotient is what it should be.
        let cp = harness("(II)V", |code, writer, fail| {
            let try_start = code.label();
            let try_end = code.label();
            let handler = code.label();
            let ok = code.label();
            let not_seven = code.label();
            code.bind(try_start);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c); // idiv
            code.store(Kind::Int, 2);
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Eq, fail); // returned although b == 0: impossible
            code.load(Kind::Int, 0);
            code.iconst(7);
            code.if_icmp(Cond::Ne, not_seven);
            code.load(Kind::Int, 1);
            code.iconst(2);
            code.if_icmp(Cond::Ne, not_seven);
            code.load(Kind::Int, 2);
            code.iconst(3);
            code.if_icmp(Cond::Ne, fail); // 7 / 2 != 3: impossible
            code.bind(not_seven);
            code.bind(try_end);
            code.goto(ok);
            code.bind(handler);
            code.op(0x57); // pop
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Ne, fail); // thrown although b != 0: impossible
            code.bind(ok);
            let arithmetic = writer.pool.class("java/lang/ArithmeticException");
            code.handler(try_start, try_end, handler, Some(arithmetic));
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);

        // The quotient of 7 / 2 claimed to be 4: refuted, and the input named is 7 and 2.
        let cp = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 0);
            code.iconst(7);
            code.if_icmp(Cond::Ne, ok);
            code.load(Kind::Int, 1);
            code.iconst(2);
            code.if_icmp(Cond::Ne, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c);
            code.iconst(4);
            code.if_icmp(Cond::Ne, fail);
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        assert_eq!((out.raw_inputs[&0].as_str(), out.raw_inputs[&1].as_str()), ("7", "2"));

        // Without a handler the exception leaves the harness, which the engine does not judge.
        let cp = harness("(II)V", |code, _, fail| {
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c);
            code.op(0x57);
            code.iconst(1);
            code.if_zero(Cond::Eq, fail);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Unverifiable);
        assert!(out.problem.unwrap().contains("uncaught java.lang.ArithmeticException"));
    }

    #[test]
    fn a_violating_input_is_taken_from_the_first_stage_that_has_one() {
        // a * a >= 0 fails only from 46341 up: nothing in [0:20], the second stage has it.
        let cp = harness("(I)V", |code, _, fail| {
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 0);
            code.op(0x68); // imul
            code.if_zero(Cond::Lt, fail);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        assert_eq!(out.stage.as_deref(), Some("[-100000:100000]"));
        let a: i32 = out.raw_inputs[&0].parse().unwrap();
        assert!(a.wrapping_mul(a) < 0 && a.abs() <= 100_000, "{a}");

        // a != 5000000 fails on one input only, outside every stage.
        let cp = harness("(I)V", |code, writer, fail| {
            code.load(Kind::Int, 0);
            let big = writer.pool.integer(5_000_000);
            code.ldc(big);
            code.if_icmp(Cond::Eq, fail);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        assert_eq!(out.stage, None);
        assert_eq!(out.raw_inputs[&0], "5000000");

        // The path explored first (the jump, a < 0) fails only at -7000000; the other fails at 3. The search
        // goes on past the first violating path and reports the small input, from the first stage.
        let cp = harness("(I)V", |code, writer, fail| {
            let negative = code.label();
            let done = code.label();
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Lt, negative);
            code.load(Kind::Int, 0);
            code.iconst(3);
            code.if_icmp(Cond::Eq, fail);
            code.goto(done);
            code.bind(negative);
            code.load(Kind::Int, 0);
            let big = writer.pool.integer(-7_000_000);
            code.ldc(big);
            code.if_icmp(Cond::Eq, fail);
            code.bind(done);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        assert_eq!(out.stage.as_deref(), Some("[0:20]"));
        assert_eq!(out.raw_inputs[&0], "3");
        assert!(out.paths >= 2, "{}", out.paths);

        // A long parameter is staged too, and a boolean is in every stage.
        let cp = harness("(JZ)V", |code, _, fail| {
            code.load(Kind::Int, 2);
            code.if_zero(Cond::Eq, fail);
            code.load(Kind::Long, 0);
            code.op(0x09); // lconst_0
            code.op(0x94); // lcmp
            code.if_zero(Cond::Le, fail);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        assert_eq!(out.stage.as_deref(), Some("[0:20]"));
        let a: i64 = out.raw_inputs[&0].parse().unwrap();
        assert!((0..=20).contains(&a), "{a}");
    }

    /// After the first violation the search for a smaller witness is bounded by the solver's work and the paths
    /// run, not by the clock: on a solver as slow as a loaded machine's, the witness is the one a fast solver gives.
    #[test]
    fn the_search_for_a_smaller_witness_does_not_depend_on_the_clock() {
        // The path explored first (a < 0) fails only at -7000000, outside every stage. The other runs past eight
        // branches, each a solver call, before it fails at 3, in the first stage.
        let cp = harness("(I)V", |code, writer, fail| {
            let negative = code.label();
            let done = code.label();
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Lt, negative);
            for k in 1..=8 {
                code.load(Kind::Int, 0);
                let c = writer.pool.integer(1000 + k);
                code.ldc(c);
                code.if_icmp(Cond::Eq, done);
            }
            code.load(Kind::Int, 0);
            code.iconst(3);
            code.if_icmp(Cond::Eq, fail);
            code.goto(done);
            code.bind(negative);
            code.load(Kind::Int, 0);
            let big = writer.pool.integer(-7_000_000);
            code.ldc(big);
            code.if_icmp(Cond::Eq, fail);
            code.bind(done);
        });
        let fast = run(&cp);
        assert_eq!(fast.verdict, Verdict::Violation, "{:?}", fast.problem);
        assert_eq!((fast.stage.as_deref(), fast.raw_inputs[&0].as_str()), (Some("[0:20]"), "3"));
        let slow = check(&cp, "Check", "check", &Options { solver: sat::Slow::boxed, ..Options::default() }).unwrap();
        assert_eq!(slow.verdict, Verdict::Violation, "{:?}", slow.problem);
        assert_eq!((slow.stage.as_deref(), slow.raw_inputs[&0].as_str(), slow.paths), (Some("[0:20]"), "3", fast.paths));
    }

    #[test]
    fn the_stages_are_jbmcs() {
        let spelled: Vec<Option<String>> = STAGES.iter().map(|(lo, hi)| Some(format!("[{lo}:{hi}]"))).chain(std::iter::once(None)).collect();
        let jbmc: Vec<Option<String>> = crate::equivalence::STAGES.iter().map(|s| s.map(str::to_string)).collect();
        assert_eq!(spelled, jbmc);
    }

    #[test]
    fn loops_are_unwound_up_to_the_bound() {
        // for (i = 0; i < n; i++) {}  then assert i == n: fine within the bound, beyond it no verdict.
        let cp = harness("(I)V", |code, _, fail| {
            let top = code.label();
            let done = code.label();
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 0);
            code.if_icmp(Cond::Ge, done);
            code.iinc(1, 1);
            code.goto(top);
            code.bind(done);
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 0);
            code.if_icmp(Cond::Lt, fail);
        });
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
        assert!(out.problem.unwrap().contains("not fully unwound"));

        // With an invariant looked for, the loop's further iterations are covered: `i` is at least 4 from then
        // on, and where the loop is left it is not below `n`.
        let out = check(&cp, "Check", "check", &Options { unwind: 4, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!(out.loops, ["Check.check at pc 3"]);
        assert!(out.assumed.is_empty(), "i grows: the loop ends: {:?}", out.assumed);

        // Where the question about all that may hold at its head together gets no answer, each is asked about by itself.
        let apart = check(&cp, "Check", "check", &Options { unwind: 4, solver: sat::Brief::boxed, ..Options::default() }).unwrap();
        assert_eq!((apart.verdict, &apart.loops), (Verdict::Verified, &out.loops), "{:?}", apart.problem);
        assert!(apart.solves > out.solves, "{} calls, {} together", apart.solves, out.solves);
    }

    /// The one exhausted loop of a run of `check()` at `--unwind 4` with no invariant looked for: its trip count, the
    /// bound that covers it, and the reason the run gave.
    fn exhausted_at_4(cp: &ClassPath) -> (Option<u64>, Option<u32>, String) {
        let out = check(cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
        assert_eq!(out.exhausted.len(), 1, "{:?}", out.exhausted);
        assert_eq!((out.exhausted[0].class.as_str(), out.exhausted[0].method.as_str(), out.exhausted[0].unwind), ("Check", "check", 4));
        (out.exhausted[0].trips, out.exhausted[0].covering_unwind, out.problem.unwrap())
    }

    #[test]
    fn an_exhausted_unwinding_names_its_trip_count_and_the_bound_that_covers_it() {
        // for (i = 62; i <= 126; i++) {}: a static initializer's table loop (Commons Codec #455), tested at its head.
        let counted = |from: i32, leave: Cond, limit: i32, step: i8| {
            harness("(I)V", move |code, _, _| {
                let (top, done) = (code.label(), code.label());
                code.iconst(from);
                code.store(Kind::Int, 1);
                code.bind(top);
                code.load(Kind::Int, 1);
                code.iconst(limit);
                code.if_icmp(leave, done);
                code.iinc(1, step);
                code.goto(top);
                code.bind(done);
            })
        };
        let cp = counted(62, Cond::Gt, 126, 1);
        let (trips, covering, problem) = exhausted_at_4(&cp);
        assert_eq!((trips, covering), (Some(65), Some(65)));
        assert!(problem.starts_with("a loop was not fully unwound with --unwind 4 (Check.check at pc "), "{problem}");
        assert!(problem.ends_with("; the loop goes round 65 times: --unwind 65 covers it)"), "{problem}");
        assert_eq!(crate::jbmc::Ending::of_native(Verdict::Unverifiable, Some(&problem)), crate::jbmc::Ending::UnwindingFailure);
        // The offered bound is exact: the loop is unwound in full under it, and not under one less.
        let out = check(&cp, "Check", "check", &Options { unwind: 65, invariants: false, ..Options::default() }).unwrap();
        assert_eq!((out.verdict, out.exhausted.len()), (Verdict::Verified, 0), "{:?}", out.problem);
        let out = check(&cp, "Check", "check", &Options { unwind: 64, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Unverifiable);
        assert_eq!(out.exhausted[0].covering_unwind, Some(65));
        // Counting down by 3 from 100 while it is positive: 34 times.
        assert_eq!(exhausted_at_4(&counted(100, Cond::Le, 0, -3)).0, Some(34));
        // for (int i = 0; i < 70L; i++) {}: an int counter widened against a long.
        let cp = harness("()V", |code, writer, _| {
            let limit = writer.pool.long(70);
            let (top, done) = (code.label(), code.label());
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.op(0x85); // i2l
            code.ldc2(limit);
            code.op(0x94); // lcmp
            code.if_zero(Cond::Ge, done);
            code.iinc(1, 1);
            code.goto(top);
            code.bind(done);
        });
        assert_eq!(exhausted_at_4(&cp).0, Some(70));
        // for (int i = 0; i < 40000; i++) {}: a limit too large for the instruction.
        let cp = harness("()V", |code, writer, _| {
            let limit = writer.pool.integer(40_000);
            let (top, done) = (code.label(), code.label());
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.ldc(limit);
            code.if_icmp(Cond::Ge, done);
            code.iinc(1, 1);
            code.goto(top);
            code.bind(done);
        });
        assert_eq!(exhausted_at_4(&cp).0, Some(40_000));
        // The limit is the parameter: no constant, and nothing is offered or said.
        let cp = harness("(I)V", |code, _, _| {
            let (top, done) = (code.label(), code.label());
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 0);
            code.if_icmp(Cond::Ge, done);
            code.iinc(1, 1);
            code.goto(top);
            code.bind(done);
        });
        let (trips, covering, problem) = exhausted_at_4(&cp);
        assert_eq!((trips, covering), (None, None));
        assert!(!problem.contains("covers it"), "{problem}");
        // The limit is a local the loop does not write and an array's length, each a constant in the state: 9 and 12.
        let cp = harness("(I)V", |code, _, _| {
            let (top, done) = (code.label(), code.label());
            code.iconst(9);
            code.store(Kind::Int, 2);
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 2);
            code.if_icmp(Cond::Ge, done);
            code.iinc(1, 1);
            code.goto(top);
            code.bind(done);
        });
        assert_eq!(exhausted_at_4(&cp).0, Some(9));
        let cp = harness("(I)V", |code, _, _| {
            let (top, done) = (code.label(), code.label());
            code.iconst(12);
            code.op_u8(0xbc, 10); // newarray int
            code.store(Kind::Ref, 2);
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.load(Kind::Ref, 2);
            code.op(0xbe); // arraylength
            code.if_icmp(Cond::Ge, done);
            code.iinc(1, 1);
            code.goto(top);
            code.bind(done);
        });
        assert_eq!(exhausted_at_4(&cp).0, Some(12));
        // do { i++; } while (i < 20): tested at its end, 20 times round on 19 back edges.
        let cp = harness("(I)V", |code, _, _| {
            let top = code.label();
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(top);
            code.op(0x00); // nop: the body
            code.iinc(1, 1);
            code.load(Kind::Int, 1);
            code.iconst(20);
            code.if_icmp(Cond::Lt, top);
        });
        let (trips, covering, _) = exhausted_at_4(&cp);
        assert_eq!((trips, covering), (Some(20), Some(19)));
        let out = check(&cp, "Check", "check", &Options { unwind: 19, invariants: false, ..Options::default() }).unwrap();
        assert_eq!((out.verdict, out.exhausted.len()), (Verdict::Verified, 0), "{:?}", out.problem);
        // The counter is stepped only on one way round (if (p > 0) i++): how often the loop goes round is not the
        // counter's to say, and nothing is offered.
        let cp = harness("(I)V", |code, _, _| {
            let (top, done, skip) = (code.label(), code.label(), code.label());
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(top);
            code.load(Kind::Int, 1);
            code.iconst(20);
            code.if_icmp(Cond::Ge, done);
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Le, skip);
            code.iinc(1, 1);
            code.bind(skip);
            code.goto(top);
            code.bind(done);
        });
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert!(out.exhausted.iter().all(|e| e.trips.is_none() && e.covering_unwind.is_none()), "{:?}", out.exhausted);
    }

    #[test]
    fn a_reason_past_an_exhausted_unwinding_begins_with_the_loop_and_one_met_before_it_does_not() {
        let table = Exhausted { class: "p.C".into(), method: "<clinit>".into(), pc: 38, line: Some(74), unwind: 32, trips: Some(65), covering_unwind: Some(65) };
        let open = Exhausted { class: "p.C".into(), method: "fill".into(), pc: 9, line: None, unwind: 32, trips: None, covering_unwind: None };
        assert_eq!(past_exhausted("the gap".into(), &[], true), "the gap");
        let first = past_exhausted("the tool's own checker met 1 gap".into(), std::slice::from_ref(&table), true);
        assert_eq!(first, "the unwinding of 1 loop was exhausted at --unwind 32, and that is the first stop: p.C.<clinit> (line 74, pc 38), which goes round 65 times: --unwind 65 covers it. Past the bound the checker goes on from an invariant of the further iterations, under which what the loop writes is any value, and only on such a path the tool's own checker met 1 gap. Run it again with --unwind 65 before closing anything else: with every iteration unwound, what follows may not be reached");
        assert_eq!(crate::jbmc::Ending::of_native(Verdict::Unverifiable, Some(&first)), crate::jbmc::Ending::UnwindingFailure);
        // Two loops, one with no constant count: no single bound covers both, and none is offered for the run.
        let both = past_exhausted("the tool's own checker met 1 gap".into(), &[table.clone(), open.clone()], true);
        assert!(both.starts_with("the unwinding of 2 loops was exhausted at --unwind 32, and that is the first stop: p.C.<clinit> (line 74, pc 38), which goes round 65 times: --unwind 65 covers it; p.C.fill (pc 9), for which no bound is offered: "), "{both}");
        assert!(both.ends_with("A larger --unwind follows more iterations exactly, and what follows may not be reached then"), "{both}");
        assert_eq!(covering_unwind(&[table.clone(), open]), None);
        assert_eq!(covering_unwind(&[table.clone(), Exhausted { covering_unwind: Some(128), trips: Some(128), ..table.clone() }]), Some(128));
        // A gap met where no unwinding had run out is the stop, and the run's ending stays a gap's.
        let after = past_exhausted("the tool's own checker met 1 gap".into(), &[table], false);
        assert!(after.starts_with("the tool's own checker met 1 gap. Apart from that, the unwinding of 1 loop was exhausted at --unwind 32: p.C.<clinit> (line 74, pc 38)"), "{after}");
        assert_eq!(crate::jbmc::Ending::of_native(Verdict::Unverifiable, Some(&after)), crate::jbmc::Ending::NoVerdict);
    }

    /// `for (i = 0; i < outer; i++) for (j = 0; j < inner(i); j++) s++;`, with `i` in slot 1, `j` in slot 2 and `s`
    /// in slot 3, each loop tested at its top and closed by a `goto` back to it.
    fn nested_loops(code: &mut CodeBuilder, outer: impl FnOnce(&mut CodeBuilder), inner: impl FnOnce(&mut CodeBuilder)) {
        let (top, done, inner_top, inner_done) = (code.label(), code.label(), code.label(), code.label());
        code.iconst(0);
        code.store(Kind::Int, 1);
        code.iconst(0);
        code.store(Kind::Int, 3);
        code.bind(top);
        code.load(Kind::Int, 1);
        outer(code);
        code.if_icmp(Cond::Ge, done);
        code.iconst(0);
        code.store(Kind::Int, 2);
        code.bind(inner_top);
        code.load(Kind::Int, 2);
        inner(code);
        code.if_icmp(Cond::Ge, inner_done);
        code.iinc(3, 1);
        code.iinc(2, 1);
        code.goto(inner_top);
        code.bind(inner_done);
        code.iinc(1, 1);
        code.goto(top);
        code.bind(done);
    }

    // guards: esc-05b817e7e264445c96a33524d1917b96
    #[test]
    fn an_inner_loop_is_unwound_per_entry_of_it() {
        // VF-011: 4 iterations of an outer loop, each running an inner loop 3 times, are within --unwind 4, although
        // the inner back edge is taken 12 times on the path.
        let cp = harness("()V", |code, _, fail| {
            nested_loops(code, |code| code.iconst(4), |code| code.iconst(3));
            code.load(Kind::Int, 3);
            code.iconst(12);
            code.if_icmp(Cond::Ne, fail);
        });
        let out = check(&cp, "Check", "check", &Options { unwind: 4, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        // And by the count alone. Since loops past the bound can be covered by an invariant, the answer above no longer
        // shows how the rounds were counted: with the count over the whole path it stayed the same.
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);

        // Example 052's shape: a sum over i < k inside a loop over k < n, for every n up to 5, so 10 inner
        // iterations at most and fewer than 5 on each entry. 2 s == n (n - 1).
        let cp = harness("(I)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Lt, ok);
            code.load(Kind::Int, 0);
            code.iconst(5);
            code.if_icmp(Cond::Gt, ok);
            nested_loops(code, |code| code.load(Kind::Int, 0), |code| code.load(Kind::Int, 1));
            code.load(Kind::Int, 3);
            code.iconst(1);
            code.op(0x78); // ishl
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 0);
            code.iconst(1);
            code.op(0x64); // isub
            code.op(0x68); // imul
            code.if_icmp(Cond::Ne, fail);
            code.bind(ok);
        });
        let out = check(&cp, "Check", "check", &Options { unwind: 5, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);

        // The count still bounds each entry: an inner loop of 5 iterations is beyond --unwind 4.
        let cp = harness("()V", |code, _, _| nested_loops(code, |code| code.iconst(2), |code| code.iconst(5)));
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
        assert!(out.problem.unwrap().contains("not fully unwound"));

        // One entry alone is enough for that: no second entry is needed to pass the bound.
        let cp = harness("()V", |code, _, _| nested_loops(code, |code| code.iconst(1), |code| code.iconst(5)));
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
        assert!(out.problem.unwrap().contains("not fully unwound"));

        // Starting the count again does not end the counting. The inner loop runs 3 + (i << by) times: with by = 1
        // that is 3 times on the first entry, which is within the bound, and 5 times on the second, which is not.
        let rounds = |code: &mut CodeBuilder, by: i32| {
            code.iconst(3);
            code.load(Kind::Int, 1);
            code.iconst(by);
            code.op(0x78); // ishl
            code.op(0x60); // iadd
        };
        let cp = harness("()V", |code, _, _| nested_loops(code, |code| code.iconst(2), |code| rounds(code, 1)));
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
        assert!(out.problem.unwrap().contains("not fully unwound"));

        // With by = 0 the two entries have 3 and 4 rounds. Both are within the bound, and the sum is 7.
        let cp = harness("()V", |code, _, fail| {
            nested_loops(code, |code| code.iconst(2), |code| rounds(code, 0));
            code.load(Kind::Int, 3);
            code.iconst(7);
            code.if_icmp(Cond::Ne, fail);
        });
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        // The sum is not taken on trust: 8 is refuted.
        let cp = harness("()V", |code, _, fail| {
            nested_loops(code, |code| code.iconst(2), |code| rounds(code, 0));
            code.load(Kind::Int, 3);
            code.iconst(8);
            code.if_icmp(Cond::Ne, fail);
        });
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
    }

    #[test]
    fn a_loop_entered_again_by_an_outer_back_edge_is_bounded_by_the_outer_count() {
        // The inner loop starts afresh on each of the outer loop's iterations, but the outer loop's 5 are beyond
        // --unwind 4, so the path still ends with no verdict.
        let cp = harness("()V", |code, _, _| nested_loops(code, |code| code.iconst(5), |code| code.iconst(1)));
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
        assert!(out.problem.unwrap().contains("not fully unwound"));

        // Two loops that overlap, neither inside the other: a: if (x >= 100) goto out; b: x++; if (x % 2 == 0)
        // goto a; goto b. Each back edge to a starts b's count again, but nothing starts a's again, so the path
        // still ends, at a's fifth back edge.
        let cp = harness("()V", |code, _, _| {
            let (a, b, out) = (code.label(), code.label(), code.label());
            code.iconst(0);
            code.store(Kind::Int, 1);
            code.bind(a);
            code.load(Kind::Int, 1);
            code.iconst(100);
            code.if_icmp(Cond::Ge, out);
            code.bind(b);
            code.iinc(1, 1);
            code.load(Kind::Int, 1);
            code.iconst(2);
            code.op(0x70); // irem
            code.if_zero(Cond::Eq, a); // back to a, leaving b's loop
            code.goto(b); // back to b, after a's head
            code.bind(out);
        });
        let out = check(&cp, "Check", "check", &Options { unwind: 4, invariants: false, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
        assert!(out.problem.unwrap().contains("not fully unwound"));
    }

    #[test]
    fn a_loop_is_unwound_per_call_of_its_method() {
        // count() runs a loop 3 times; four calls of it in a row are within --unwind 4.
        let cp = harness("()V", |code, writer, fail| {
            let mut callee = CodeBuilder::new();
            callee.max_locals = 2;
            callee.max_stack = 2;
            let (top, done) = (callee.label(), callee.label());
            callee.iconst(0);
            callee.store(Kind::Int, 0);
            callee.bind(top);
            callee.load(Kind::Int, 0);
            callee.iconst(3);
            callee.if_icmp(Cond::Ge, done);
            callee.iinc(0, 1);
            callee.goto(top);
            callee.bind(done);
            callee.load(Kind::Int, 0);
            callee.return_(Some(Kind::Int));
            writer.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: "count".into(), descriptor: "()I".into(), code: Some(callee) });
            let count = writer.pool.method_ref("Check", "count", "()I");
            for _ in 0..4 {
                code.op_u16(0xb8, count);
            }
            for _ in 0..3 {
                code.op(0x60); // iadd
            }
            code.iconst(12);
            code.if_icmp(Cond::Ne, fail);
        });
        let out = check(&cp, "Check", "check", &Options { unwind: 4, ..Options::default() }).unwrap();
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
    }

    #[test]
    fn a_division_is_built_in_full_only_when_the_solver_gets_it_wrong() {
        // x % y < y for x >= 0 and y > 0: what holds of every remainder proves it, with no division circuit.
        let cp = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Lt, ok);
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Le, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x70); // irem
            code.load(Kind::Int, 1);
            code.if_icmp(Cond::Ge, fail);
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!((out.divisions, out.refined), (1, 0), "{}", out.summary());

        // x / y == 3 claimed impossible: refuted with an input whose real quotient is 3, the circuit built if the
        // solver's first guess was not a real division.
        let cp = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Eq, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c); // idiv
            code.iconst(3);
            code.if_icmp(Cond::Eq, fail);
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        let (x, y): (i32, i32) = (out.raw_inputs[&0].parse().unwrap(), out.raw_inputs[&1].parse().unwrap());
        assert_eq!(x.wrapping_div(y), 3, "{x} / {y}");
        assert!(out.refined <= 1, "{}", out.summary());
        assert!(out.summary().contains(&format!("{} of 1 divisions and 0 of 0 multiplications built in full", out.refined)));
    }

    /// A run that writes its solver calls is the same run, and the transcript holds every clause and call it made,
    /// which give the same answers when run again ([`transcript`]).
    #[test]
    fn a_transcript_holds_every_clause_and_call_and_replays_with_the_same_answers() {
        // x / y == 3 claimed impossible, behind two branches: refuted, after calls on both branches and the
        // division's facts, perhaps its circuit too.
        let cp = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Eq, ok);
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Lt, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c); // idiv
            code.iconst(3);
            code.if_icmp(Cond::Eq, fail);
            code.bind(ok);
        });
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("deeper/check.icnf");
        let plain = run(&cp);
        let recorded = check(&cp, "Check", "check", &Options { transcript: Some(path.clone()), ..Options::default() }).unwrap();
        let same = |o: &Outcome| (o.verdict, o.paths, o.solves, o.clauses, o.variables, o.raw_inputs.clone(), o.refined);
        assert_eq!(same(&recorded), same(&plain));
        assert_eq!((plain.transcript.as_ref(), recorded.transcript.as_ref()), (None, Some(&path)));
        assert!(recorded.summary().ends_with(&format!("; solver calls written to {}", path.display())), "{}", recorded.summary());

        let text = std::fs::read_to_string(&path).unwrap();
        assert!(text.starts_with(&format!("c jvmcontract {}: the own checker's solver calls, in order", env!("CARGO_PKG_VERSION"))), "{text}");
        assert!(text.contains(&format!("\nc solver: {}\n", solver_signature())), "{text}");
        assert!(text.contains("\nc check: Check.check(II)V\nc options: unwind 16, max array length 8, max paths 200000, merge after 512, timeout 600.000 s, gaps strict\np inccnf\n1 0\n"), "{text}");
        let replay = transcript::replay(&path, None).unwrap();
        let boundary = recorded.call_boundary.as_ref().unwrap();
        assert_eq!(boundary.len() as u64, recorded.solves);
        let issued: String = replay.calls.iter().map(|call| match call.recorded {
            "sat" => 'S', "unsat" => 'U', _ => '?',
        }).collect();
        assert_eq!(boundary.replace('F', ""), issued);
        assert!(replay.calls.len() >= 2 && replay.calls.len() as u64 <= recorded.solves, "{} calls of {}", replay.calls.len(), recorded.solves);
        assert_eq!(replay.clauses, recorded.clauses);
        assert_eq!(replay.variables, recorded.variables);
        assert_eq!((replay.contradictions, replay.undecided, replay.decided), (0, 0, 0), "{}", replay.summary());
        assert!(replay.calls.iter().all(|c| c.limit.is_some_and(|l| l > 0.0 && l <= 600.0)), "{:?}", replay.calls);
        assert_eq!(replay.calls.last().map(|c| c.recorded), Some("sat"), "the violation's input is the last model asked for");
        assert_eq!(replay.ending, Some(format!("end: {} clauses, {} calls; Violation", recorded.clauses, replay.calls.len())));

        // One that cannot be written stops the run before it starts, since it was asked for.
        let blocked = dir.path().join("file");
        std::fs::write(&blocked, "").unwrap();
        let e = check(&cp, "Check", "check", &Options { transcript: Some(blocked.join("x.icnf")), ..Options::default() }).unwrap_err();
        assert!(e.to_string().starts_with("cannot write the transcript"), "{e}");
    }


    // guards: esc-71fe72b58b9b40f79df987f325ab2ac2
    #[test]
    fn a_covered_jump_cannot_end_its_sibling_branch() {
        for switch in [false, true] {
            // do {} while (x == 1); throw new AssertionError();
            let cp = harness("(I)V", |code, _, fail| {
                let head = code.label();
                code.bind(head);
                code.load(Kind::Int, 0);
                if switch {
                    // lookupswitch with a direct back edge, default to the next instruction.
                    let at = code.pc() as i32;
                    code.op(0xab);
                    while code.pc() % 4 != 0 { code.op(0); }
                    for word in [code.pc() as i32 + 16 - at, 1, 1, -at] {
                        for byte in word.to_be_bytes() { code.op(byte); }
                    }
                } else {
                    code.iconst(1);
                    code.if_icmp(Cond::Eq, head);
                }
                code.goto(fail);
            });
            for solver in [sat::Brief::no_probes as fn() -> Box<dyn sat::Sat>, sat::cadical] {
                let past = Past::FromEntry(std::sync::Arc::new([("Check".into(), "check".into(), 0)].into()));
                let out = check(&cp, "Check", "check", &Options { solver, past, unwind: 1, ..Options::default() }).unwrap();
                assert_eq!(out.verdict, Verdict::Violation, "switch={switch}: {:?}", out.problem);
                assert_eq!(out.raw_inputs[&0], "0");
            }
        }
    }

    #[test]
    fn the_engine_gives_its_solver_nothing_but_clauses_limits_and_calls() {
        // The same refuted division as the transcript's test, on a solver behind the interface that logs what it is
        // given: the outcome is the plain run's, and the clauses and calls it saw are the outcome's and the
        // transcript's, in the same order.
        let cp = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Eq, ok);
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Lt, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c); // idiv
            code.iconst(3);
            code.if_icmp(Cond::Eq, fail);
            code.bind(ok);
        });
        let plain = run(&cp);
        sat::Logged::take();
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("logged.icnf");
        let logged = check(&cp, "Check", "check", &Options { solver: sat::Logged::boxed, transcript: Some(path.clone()), ..Options::default() }).unwrap();
        let events = sat::Logged::take();
        let same = |o: &Outcome| (o.verdict, o.paths, o.solves, o.clauses, o.variables, o.raw_inputs.clone(), o.refined);
        assert_eq!(same(&logged), same(&plain));

        let clauses: Vec<&Vec<Lit>> = events.iter().filter_map(|e| if let sat::Event::Clause(c) = e { Some(c) } else { None }).collect();
        let calls: Vec<(&Vec<Lit>, Option<bool>)> = events.iter().filter_map(|e| if let sat::Event::Solve(a, r) = e { Some((a, *r)) } else { None }).collect();
        assert_eq!(clauses.len() as u64, logged.clauses);
        assert_eq!(clauses.first().map(|c| c.as_slice()), Some(&[TRUE][..]), "the constant first");
        assert!(calls.len() >= 2 && calls.len() as u64 <= logged.solves, "{} calls of {}", calls.len(), logged.solves);
        // Every call is made under the limit last set, and the limit is within the check's budget; a branch probe is
        // limited by conflicts as well, at least the floor's (VF-010), and every other call is not.
        let mut limit = None;
        for e in &events {
            match e {
                sat::Event::Limit(l) => limit = *l,
                sat::Event::Solve(..) => assert!(limit.is_some_and(|l| l > 0.0 && l <= 600.0), "{events:?}"),
                sat::Event::Clause(_) | sat::Event::WorkLimit(_) => {}
            }
        }
        let work_limits = |events: &[sat::Event]| {
            let mut work = None;
            events.iter().filter_map(|e| match e {
                sat::Event::WorkLimit(w) => {
                    work = *w;
                    None
                }
                sat::Event::Solve(..) => Some(work),
                _ => None,
            }).collect::<Vec<_>>()
        };
        let probes = work_limits(&events);
        assert!(probes.contains(&Some(PROBE_CONFLICTS)) && probes.contains(&None), "{probes:?}");

        // The transcript names the solver the check ran on, and holds what that solver was given.
        let text = std::fs::read_to_string(&path).unwrap();
        assert!(text.contains(&format!("\nc solver: logged {}\n", solver_signature())), "{text}");
        let replay = transcript::replay_on(&mut sat::Cadical::new(), &path, None).unwrap();
        assert_eq!(replay.clauses, logged.clauses);
        assert_eq!(replay.calls.iter().map(|c| c.recorded).collect::<Vec<_>>(), calls.iter().map(|(_, r)| transcript::answer_name(*r)).collect::<Vec<_>>());
        assert_eq!(replay.calls.iter().map(|c| c.assumptions).collect::<Vec<_>>(), calls.iter().map(|(a, _)| a.len()).collect::<Vec<_>>());
        assert_eq!(replay.contradictions, 0, "{}", replay.summary());

        // A replay goes through the interface too: on the logged solver it gives the same clauses and calls again.
        let again = transcript::replay_on(&mut *sat::Logged::boxed(), &path, None).unwrap();
        assert_eq!(again.solver, format!("logged {}", solver_signature()));
        let replayed = sat::Logged::take();
        assert_eq!(replayed.iter().filter(|e| matches!(e, sat::Event::Clause(_))).cloned().collect::<Vec<_>>(), events.iter().filter(|e| matches!(e, sat::Event::Clause(_))).cloned().collect::<Vec<_>>());
        assert_eq!(replayed.iter().filter_map(|e| if let sat::Event::Solve(a, r) = e { Some((a.clone(), *r)) } else { None }).collect::<Vec<_>>(), calls.iter().map(|(a, r)| ((*a).clone(), *r)).collect::<Vec<_>>());
        // The transcript holds each probe's conflict limit, and the replay gives it again.
        assert_eq!(work_limits(&replayed), probes);
    }

    #[test]
    fn a_check_on_bitwuzla_decides_as_on_cadical_and_replays_cadicals_calls() {
        // Bitwuzla given the engine's clauses (Phase 6c's SAT-only comparison), and given its terms (the word-level
        // prototype), when it is installed here. Its models may differ from CaDiCaL's, and so the lemmas and the
        // input found, but not the verdicts.
        if let Err(e) = bitwuzla::available() {
            eprintln!("skipped: {}", e.0);
            return;
        }
        let division = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Eq, ok);
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Lt, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c); // idiv
            code.iconst(3);
            code.if_icmp(Cond::Eq, fail);
            code.bind(ok);
        });
        let product = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.iconst(8);
            code.if_icmp(Cond::Ne, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x68); // imul
            code.load(Kind::Int, 0);
            code.iconst(3);
            code.op(0x78); // ishl
            code.if_icmp(Cond::Ne, fail);
            code.bind(ok);
        });
        let dir = tempfile::tempdir().unwrap();
        for (name, cp, expected) in [("division", &division, Verdict::Violation), ("product", &product, Verdict::Verified)] {
            let cadical_path = dir.path().join(format!("{name}-cadical.icnf"));
            let bitwuzla_path = dir.path().join(format!("{name}-bitwuzla.icnf"));
            let on_cadical = check(cp, "Check", "check", &Options { solver: sat::cadical, transcript: Some(cadical_path.clone()), ..Options::default() }).unwrap();
            let on_bitwuzla = check(cp, "Check", "check", &Options { solver: bitwuzla::boxed, transcript: Some(bitwuzla_path.clone()), ..Options::default() }).unwrap();
            assert_eq!(on_cadical.verdict, expected, "{name}: {}", on_cadical.summary());
            assert_eq!(on_bitwuzla.verdict, expected, "{name}: {}", on_bitwuzla.summary());
            assert_eq!((on_cadical.solver.as_str(), on_bitwuzla.solver.as_str()), ("CaDiCaL", "Bitwuzla"));
            if expected == Verdict::Violation {
                // The input Bitwuzla's model gives is a violation too: x >= 0, y != 0 and x / y == 3.
                let (x, y): (i32, i32) = (on_bitwuzla.raw_inputs[&0].parse().unwrap(), on_bitwuzla.raw_inputs[&1].parse().unwrap());
                assert!(x >= 0 && y != 0 && x.wrapping_div(y) == 3, "{x} / {y}");
            }
            // Each transcript names its solver, and CaDiCaL's calls, replayed on Bitwuzla, get CaDiCaL's answers.
            let text = std::fs::read_to_string(&bitwuzla_path).unwrap();
            assert!(text.contains("\nc solver: Bitwuzla 0.8.2 "), "{text}");
            let replay = transcript::replay_on(&mut bitwuzla::Bitwuzla::new().unwrap(), &cadical_path, None).unwrap();
            assert_eq!(replay.clauses, on_cadical.clauses);
            assert_eq!(replay.contradictions, 0, "{name}: {}", replay.summary());
            assert!(replay.solver.starts_with("Bitwuzla 0.8.2 "), "{}", replay.solver);
            // Given terms: the same verdict, a real input, the operations as terms and no lemma, and no transcript,
            // since there are no clauses to record.
            let on_terms = check(cp, "Check", "check", &Options { solver: bitwuzla::boxed_words, ..Options::default() }).unwrap();
            assert_eq!(on_terms.verdict, expected, "{name}: {}", on_terms.summary());
            assert_eq!(on_terms.clauses, 1, "{name}: only the constant's unit clause");
            assert_eq!((on_terms.divisions, on_terms.multiplications), (0, 0), "{name}: {}", on_terms.summary());
            if expected == Verdict::Violation {
                let (x, y): (i32, i32) = (on_terms.raw_inputs[&0].parse().unwrap(), on_terms.raw_inputs[&1].parse().unwrap());
                assert!(x >= 0 && y != 0 && x.wrapping_div(y) == 3, "{x} / {y}");
            }
            let refused = check(cp, "Check", "check", &Options { solver: bitwuzla::boxed_words, transcript: Some(dir.path().join("terms.icnf")), ..Options::default() }).unwrap_err();
            assert!(refused.0.contains("it records clauses"), "{}", refused.0);
        }
    }

    #[test]
    fn portable_finite_words_solves_bounded_domains_refuses_limits_honestly_and_reconstructs_cadical() {
        fn fw_default() -> Box<dyn sat::Sat> { sat::named("finite-words").unwrap()() }
        fn fw_small_inputs() -> Box<dyn sat::Sat> { sat::named("finite-words:inputs=12").unwrap()() }
        fn fw_small_nodes() -> Box<dyn sat::Sat> { sat::named("finite-words:nodes=16").unwrap()() }
        fn cf_default() -> Box<dyn sat::Sat> { sat::named("cadical-finite").unwrap()() }
        fn cf_small_inputs() -> Box<dyn sat::Sat> { sat::named("cadical-finite:inputs=12").unwrap()() }
        fn cf_small_nodes() -> Box<dyn sat::Sat> { sat::named("cadical-finite:nodes=16").unwrap()() }

        let division = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Eq, ok);
            code.load(Kind::Int, 0);
            code.if_zero(Cond::Lt, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c); // idiv
            code.iconst(3);
            code.if_icmp(Cond::Eq, fail);
            code.bind(ok);
        });
        let product = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.iconst(8);
            code.if_icmp(Cond::Ne, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x68); // imul
            code.load(Kind::Int, 0);
            code.iconst(3);
            code.op(0x78); // ishl
            code.if_icmp(Cond::Ne, fail);
            code.bind(ok);
        });

        let mut bounded = Parameters::default();
        bounded.int_intervals.insert(0, (0, 191));
        bounded.int_intervals.insert(1, (0, 191));

        // Within 16 free input bits (8 + 8), diagram-only finite-words decides both without any external solver.
        for (name, cp, expected) in [("division", &division, Verdict::Violation), ("product", &product, Verdict::Verified)] {
            let out = check(cp, "Check", "check", &Options { solver: fw_default, parameters: bounded.clone(), ..Options::default() }).unwrap();
            assert_eq!(out.verdict, expected, "{name}: {:?}", out.problem);
            assert_eq!(out.solver, "finite-words");
            let fq = out.finite_queries.unwrap();
            assert_eq!((fq.strategy, fq.backing, fq.fallback, fq.fallback_used, fq.limit_reached), ("finite-words", 0, None, false, None));
            assert!(fq.diagrams > 0);
            if expected == Verdict::Violation {
                let (x, y): (i32, i32) = (out.raw_inputs[&0].parse().unwrap(), out.raw_inputs[&1].parse().unwrap());
                assert!((0..=191).contains(&x) && (1..=191).contains(&y) && x / y == 3, "{x} / {y}");
            }
            // Forced input-bit exhaustion (16 > 12): diagram-only reports NoVerdict (never Timeout); cadical-finite reconstructs.
            let in_exhausted = check(cp, "Check", "check", &Options { solver: fw_small_inputs, parameters: bounded.clone(), ..Options::default() }).unwrap();
            assert_eq!(in_exhausted.verdict, Verdict::Unverifiable);
            let in_why = in_exhausted.problem.as_deref().unwrap();
            assert!(in_why.contains("12-input-bit limit without a fallback solver"), "{in_why}");
            assert_eq!(crate::jbmc::Ending::of_native(in_exhausted.verdict, in_exhausted.problem.as_deref()), crate::jbmc::Ending::NoVerdict);
            assert_eq!(in_exhausted.finite_queries.unwrap().limit_reached, Some("inputs"));

            let in_reconstructed = check(cp, "Check", "check", &Options { solver: cf_small_inputs, parameters: bounded.clone(), ..Options::default() }).unwrap();
            assert_eq!(in_reconstructed.verdict, expected, "{name}: {:?}", in_reconstructed.problem);
            assert_eq!(in_reconstructed.finite_queries.unwrap().limit_reached, Some("inputs"));
            assert!(in_reconstructed.finite_queries.unwrap().fallback_used);

            // Forced node-limit exhaustion: diagram-only reports NoVerdict (never Timeout), while cadical-finite reconstructs and decides.
            let exhausted = check(cp, "Check", "check", &Options { solver: fw_small_nodes, parameters: bounded.clone(), ..Options::default() }).unwrap();
            assert_eq!(exhausted.verdict, Verdict::Unverifiable);
            let why = exhausted.problem.as_deref().unwrap();
            assert!(why.contains("16-node limit without a fallback solver"), "{why}");
            assert_eq!(crate::jbmc::Ending::of_native(exhausted.verdict, exhausted.problem.as_deref()), crate::jbmc::Ending::NoVerdict);
            assert_eq!(exhausted.finite_queries.unwrap().limit_reached, Some("nodes"));

            let reconstructed = check(cp, "Check", "check", &Options { solver: cf_small_nodes, parameters: bounded.clone(), ..Options::default() }).unwrap();
            assert_eq!(reconstructed.verdict, expected, "{name}: {:?}", reconstructed.problem);
            assert_eq!(reconstructed.solver, "cadical-finite");
            let rfq = reconstructed.finite_queries.unwrap();
            assert_eq!((rfq.strategy, rfq.fallback, rfq.fallback_used, rfq.limit_reached), ("cadical-finite", Some("cadical"), true, Some("nodes")));
            assert!(rfq.backing > 0);
        }

        // Unbounded 64-bit input space (32 + 32): a single 32-bit operand reaches 750,000 nodes at its 18th bit;
        // diagram-only refuses honestly with NoVerdict, while cadical-finite reconstructs and decides both.
        for (name, cp, expected) in [("division", &division, Verdict::Violation), ("product", &product, Verdict::Verified)] {
            let refused = check(cp, "Check", "check", &Options { solver: fw_default, ..Options::default() }).unwrap();
            assert_eq!(refused.verdict, Verdict::Unverifiable);
            let why = refused.problem.as_deref().unwrap();
            assert!(why.contains("limit without a fallback solver"), "{why}");
            assert_eq!(crate::jbmc::Ending::of_native(refused.verdict, refused.problem.as_deref()), crate::jbmc::Ending::NoVerdict);
            assert!(refused.finite_queries.unwrap().limit_reached.is_some());

            let decided = check(cp, "Check", "check", &Options { solver: cf_default, ..Options::default() }).unwrap();
            assert_eq!(decided.verdict, expected, "{name}: {:?}", decided.problem);
            let dfq = decided.finite_queries.unwrap();
            assert_eq!((dfq.strategy, dfq.fallback, dfq.fallback_used), ("cadical-finite", Some("cadical"), true));
            assert!(dfq.limit_reached.is_some());
            if expected == Verdict::Violation {
                let (x, y): (i32, i32) = (decided.raw_inputs[&0].parse().unwrap(), decided.raw_inputs[&1].parse().unwrap());
                assert!(x >= 0 && y != 0 && x.wrapping_div(y) == 3, "{x} / {y}");
            }
        }

        // Clause-transcript certification stays unavailable for term-taking strategies.
        let dir = tempfile::tempdir().unwrap();
        for solver in [fw_default as fn() -> Box<dyn sat::Sat>, cf_default] {
            let err = check(&product, "Check", "check", &Options { solver, parameters: bounded.clone(), transcript: Some(dir.path().join("terms.icnf")), ..Options::default() }).unwrap_err();
            assert!(err.0.contains("it records clauses"), "{}", err.0);
        }
    }
    #[test]
    fn a_multiplication_is_built_in_full_only_when_the_solver_gets_it_wrong() {
        // x * y == x << 3 for y == 8: what holds of every product proves it, with no multiplier.
        let cp = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.iconst(8);
            code.if_icmp(Cond::Ne, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x68); // imul
            code.load(Kind::Int, 0);
            code.iconst(3);
            code.op(0x78); // ishl
            code.if_icmp(Cond::Ne, fail);
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!((out.multiplications, out.refined_multiplications), (1, 0), "{}", out.summary());

        // (x / y) * y == x - x % y: the identity, the same bits on both sides, no product and no circuit.
        let cp = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Eq, ok);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x6c); // idiv
            code.load(Kind::Int, 1);
            code.op(0x68); // imul
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x70); // irem
            code.op(0x64); // isub
            code.if_icmp(Cond::Ne, fail);
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!((out.divisions, out.refined, out.multiplications), (1, 0, 0), "{}", out.summary());

        // x * y == 150000 claimed impossible: refuted with factors whose real product is that, the circuit built
        // if the solver's first guess was not a real product.
        let cp = harness("(II)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x68); // imul
            code.iconst(30_000);
            code.iconst(5);
            code.op(0x68); // imul of constants, folded: 150000
            code.if_icmp(Cond::Eq, fail);
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        let (x, y): (i32, i32) = (out.raw_inputs[&0].parse().unwrap(), out.raw_inputs[&1].parse().unwrap());
        assert_eq!(x.wrapping_mul(y), 150_000, "{x} * {y}");
        assert!(out.refined_multiplications <= 1, "{}", out.summary());
    }

    #[test]
    fn an_array_parameter_has_every_length_up_to_the_bound_and_its_elements_are_inputs() {
        // a.length <= 8 (the default bound) holds; a.length < 8 does not, and the array named is 8 long.
        let cp = harness("([I)V", |code, _, fail| {
            code.load(Kind::Ref, 0);
            code.op(0xbe); // arraylength
            code.iconst(8);
            code.if_icmp(Cond::Gt, fail);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        let cp = harness("([I)V", |code, _, fail| {
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.iconst(8);
            code.if_icmp(Cond::Ge, fail);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        assert_eq!(out.raw_arrays[&0].as_ref().unwrap().len(), 8);

        // a.length == 2 && a[0] + a[1] == 10 is claimed impossible: refuted, with the two elements named, from
        // the first stage.
        let cp = harness("([I)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.iconst(2);
            code.if_icmp(Cond::Ne, ok);
            code.load(Kind::Ref, 0);
            code.iconst(0);
            code.op(0x2e); // iaload
            code.load(Kind::Ref, 0);
            code.iconst(1);
            code.op(0x2e);
            code.op(0x60); // iadd
            code.iconst(10);
            code.if_icmp(Cond::Eq, fail);
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        let a: Vec<i32> = out.raw_arrays[&0].as_ref().unwrap().iter().map(|v| v.parse().unwrap()).collect();
        assert_eq!(a.len(), 2, "{a:?}");
        assert_eq!(a[0] + a[1], 10, "{a:?}");
        assert!(a.iter().all(|v| (0..=20).contains(v)), "{a:?}");
        assert_eq!(out.stage.as_deref(), Some("[0:20]"));
        assert!(out.raw_inputs.is_empty());
    }

    #[test]
    fn an_index_out_of_bounds_is_an_exception_path_and_a_store_is_read_back() {
        // a[i] throws ArrayIndexOutOfBoundsException exactly when i < 0 || i >= a.length.
        let cp = harness("([II)V", |code, writer, fail| {
            let try_start = code.label();
            let try_end = code.label();
            let handler = code.label();
            let ok = code.label();
            let out_of_bounds = code.label();
            code.bind(try_start);
            code.load(Kind::Ref, 0);
            code.load(Kind::Int, 1);
            code.op(0x2e); // iaload
            code.op(0x57); // pop
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Lt, fail); // read although i < 0: impossible
            code.load(Kind::Int, 1);
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.if_icmp(Cond::Ge, fail); // read although i >= a.length: impossible
            code.bind(try_end);
            code.goto(ok);
            code.bind(handler);
            code.op(0x57);
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Lt, out_of_bounds);
            code.load(Kind::Int, 1);
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.if_icmp(Cond::Ge, out_of_bounds);
            code.goto(fail); // thrown although 0 <= i < a.length: impossible
            code.bind(out_of_bounds);
            code.bind(ok);
            let exception = writer.pool.class("java/lang/ArrayIndexOutOfBoundsException");
            code.handler(try_start, try_end, handler, Some(exception));
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);

        // With 0 <= i, j < a.length and i != j: after a[i] = v, a[i] == v and a[j] is what it was.
        let cp = harness("([IIII)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Int, 1);
            code.if_zero(Cond::Lt, ok);
            code.load(Kind::Int, 2);
            code.if_zero(Cond::Lt, ok);
            code.load(Kind::Int, 1);
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.if_icmp(Cond::Ge, ok);
            code.load(Kind::Int, 2);
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.if_icmp(Cond::Ge, ok);
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 2);
            code.if_icmp(Cond::Eq, ok);
            code.load(Kind::Ref, 0);
            code.load(Kind::Int, 2);
            code.op(0x2e);
            code.store(Kind::Int, 4); // b = a[j]
            code.load(Kind::Ref, 0);
            code.load(Kind::Int, 1);
            code.load(Kind::Int, 3);
            code.op(0x4f); // a[i] = v
            code.load(Kind::Ref, 0);
            code.load(Kind::Int, 1);
            code.op(0x2e);
            code.load(Kind::Int, 3);
            code.if_icmp(Cond::Ne, fail); // a[i] != v: impossible
            code.load(Kind::Ref, 0);
            code.load(Kind::Int, 2);
            code.op(0x2e);
            code.load(Kind::Int, 4);
            code.if_icmp(Cond::Ne, fail); // a[j] != b: impossible
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
    }

    /// Phase 5 of `llm-dlc/loops/engine-priorities.md`, enums: an array of references holds an object or null per
    /// cell, an index that is an input splits the path per cell, at a join too and with the paths merged there, and
    /// `clone()` is another array with the same cells.
    #[test]
    fn an_array_of_references_holds_its_objects_and_an_input_index_splits_the_path() {
        // For 0 <= n <= 2: a = new Object[3]; a[0] = "x"; a[1] = a; r = a[n > 0 ? n : 0], the index chosen at a join.
        // r is null exactly when n == 2; b = a.clone() has r at n, and b[0] = b leaves a[0] the literal.
        // `violate` adds `assert r != a`, which n == 1 refutes.
        let build = |violate: bool| {
            harness("(I)V", move |code, w, fail| {
                let (done, zero, index, some, next) = (code.label(), code.label(), code.label(), code.label(), code.label());
                let object = w.pool.class("java/lang/Object");
                let objects = w.pool.class("[Ljava/lang/Object;");
                let x = w.pool.string("x");
                let clone = w.pool.method_ref("[Ljava/lang/Object;", "clone", "()Ljava/lang/Object;");
                code.load(Kind::Int, 0);
                code.if_zero(Cond::Lt, done);
                code.load(Kind::Int, 0);
                code.iconst(2);
                code.if_icmp(Cond::Gt, done);
                code.iconst(3);
                code.op_u16(0xbd, object); // anewarray
                code.store(Kind::Ref, 1);
                code.load(Kind::Ref, 1);
                code.iconst(0);
                code.ldc(x);
                code.op(0x53); // aastore
                code.load(Kind::Ref, 1);
                code.iconst(1);
                code.load(Kind::Ref, 1);
                code.op(0x53);
                code.load(Kind::Ref, 1);
                code.load(Kind::Int, 0);
                code.if_zero(Cond::Le, zero);
                code.load(Kind::Int, 0);
                code.goto(index);
                code.bind(zero);
                code.iconst(0);
                code.bind(index);
                code.op(0x32); // aaload
                code.store(Kind::Ref, 2);
                code.load(Kind::Ref, 2);
                code.if_nonnull(some);
                code.load(Kind::Int, 0);
                code.iconst(2);
                code.if_icmp(Cond::Ne, fail);
                code.goto(next);
                code.bind(some);
                code.load(Kind::Int, 0);
                code.iconst(2);
                code.if_icmp(Cond::Eq, fail);
                code.bind(next);
                code.load(Kind::Ref, 1);
                code.op_u16(0xb6, clone);
                code.op_u16(0xc0, objects); // checkcast
                code.store(Kind::Ref, 3);
                code.load(Kind::Ref, 3);
                code.load(Kind::Int, 0);
                code.op(0x32);
                code.load(Kind::Ref, 2);
                code.if_acmpne(fail);
                code.load(Kind::Ref, 3);
                code.iconst(0);
                code.load(Kind::Ref, 3);
                code.op(0x53);
                code.load(Kind::Ref, 1);
                code.iconst(0);
                code.op(0x32);
                code.ldc(x);
                code.if_acmpne(fail);
                if violate {
                    let fine = code.label();
                    code.load(Kind::Ref, 2);
                    code.load(Kind::Ref, 1);
                    code.if_acmpne(fine);
                    code.goto(fail);
                    code.bind(fine);
                }
                code.bind(done);
            })
        };
        let merged = Options { merge_after: 0, ..Options::default() };
        for options in [Options::default(), merged.clone()] {
            let out = check(&build(false), "Check", "check", &options).unwrap();
            assert_eq!(out.verdict, Verdict::Verified, "merge after {}: {:?} {}", options.merge_after, out.problem, out.summary());
            let out = check(&build(true), "Check", "check", &options).unwrap();
            assert_eq!(out.verdict, Verdict::Violation, "merge after {}: {:?} {}", options.merge_after, out.problem, out.summary());
            assert_eq!(out.raw_inputs.get(&0).map(String::as_str), Some("1"), "{:?}", out.raw_inputs);
        }
        let out = check(&build(false), "Check", "check", &merged).unwrap();
        assert!(out.merges > 0, "the paths met at the index's join and were merged: {}", out.summary());

        // An object stored into an array of another element type (ArrayStoreException) is refused.
        let cp = harness("(I)V", |code, w, _| {
            let strings = w.pool.class("java/lang/String");
            let object = w.pool.class("java/lang/Object");
            let init = w.pool.method_ref("java/lang/Object", "<init>", "()V");
            code.iconst(1);
            code.op_u16(0xbd, strings);
            code.iconst(0);
            code.op_u16(0xbb, object);
            code.op(0x59);
            code.op_u16(0xb7, init);
            code.op(0x53);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
        assert!(out.problem.as_deref().unwrap_or("").contains("ArrayStoreException"), "{:?}", out.problem);
    }

    #[test]
    fn a_new_array_has_its_cells_up_to_the_bound_and_its_length_past_it_and_cells_are_as_wide_as_their_elements() {
        // new int[2][1] gives each row a different identity and independent zeroed cells.
        let matrix = harness("()V", |code, w, fail| {
            let ty = w.pool.class("[[I");
            code.iconst(2);
            code.iconst(1);
            code.op_u16(0xc5, ty);
            code.op(2);
            code.store(Kind::Ref, 0);
            code.load(Kind::Ref, 0);
            code.iconst(0);
            code.op(0x32);
            code.iconst(0);
            code.iconst(1);
            code.op(0x4f);
            code.load(Kind::Ref, 0);
            code.iconst(1);
            code.op(0x32);
            code.iconst(0);
            code.op(0x2e);
            code.if_zero(Cond::Ne, fail);
        });
        assert_eq!(run(&matrix).verdict, Verdict::Verified);
        // A copy as long as the parameter, filled by the harness's loop, reads back the same: the size is the
        // parameter's length, which the first path's condition bounds.
        let cp = harness("([I)V", |code, _, fail| {
            let loop_ = code.label();
            let done = code.label();
            let check = code.label();
            let checked = code.label();
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.op_u8(0xbc, 10); // newarray int
            code.store(Kind::Ref, 1);
            code.iconst(0);
            code.store(Kind::Int, 2);
            code.bind(loop_);
            code.load(Kind::Int, 2);
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.if_icmp(Cond::Ge, done);
            code.load(Kind::Ref, 1);
            code.load(Kind::Int, 2);
            code.load(Kind::Ref, 0);
            code.load(Kind::Int, 2);
            code.op(0x2e);
            code.op(0x4f);
            code.iinc(2, 1);
            code.goto(loop_);
            code.bind(done);
            code.iconst(0);
            code.store(Kind::Int, 2);
            code.bind(check);
            code.load(Kind::Int, 2);
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.if_icmp(Cond::Ge, checked);
            code.load(Kind::Ref, 1);
            code.load(Kind::Int, 2);
            code.op(0x2e);
            code.load(Kind::Ref, 0);
            code.load(Kind::Int, 2);
            code.op(0x2e);
            code.if_icmp(Cond::Ne, fail);
            code.iinc(2, 1);
            code.goto(check);
            code.bind(checked);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?} {:?} {}", out.problem, out.raw_arrays, out.paths);

        // The requested length is known even without individual cells. A negative size throws.
        let as_long_as_asked = |shift: u8, by: i32| harness("(I)V", |code, _, fail| {
            code.load(Kind::Int, 0);
            code.iconst(by);
            code.op(shift);
            code.store(Kind::Int, 1);
            code.load(Kind::Int, 1);
            code.op_u8(0xbc, 10);
            code.store(Kind::Ref, 2);
            code.load(Kind::Ref, 2);
            code.op(0xbe);
            code.load(Kind::Int, 1);
            code.if_icmp(Cond::Ne, fail);
        });
        // An int shifted right by two may be negative. Without its sign and shifted by one it may be a length that no JVM
        // gives an array, and by two it is neither.
        for (shift, by, thrown) in [(0x7a, 2, "NegativeArraySizeException"), (0x7c, 1, "OutOfMemoryError")] {
            let out = run(&as_long_as_asked(shift, by));
            assert_eq!(out.verdict, Verdict::Unverifiable, "{:?}", out.problem);
            assert!(out.problem.as_deref().unwrap_or("").contains(&format!("an uncaught java.lang.{thrown}")), "{:?}", out.problem);
        }
        let out = run(&as_long_as_asked(0x7c, 2));
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
        assert_eq!(out.large_arrays, ["Check.check"]);
        assert!(out.assumed.iter().any(|a| a.contains("has the memory")), "{:?}", out.assumed);
        // A byte array's cell keeps eight bits: 200 stored reads back as -56; a char's sixteen, without sign.
        let cp = harness("([B[C)V", |code, _, fail| {
            let ok = code.label();
            code.load(Kind::Ref, 0);
            code.op(0xbe);
            code.if_zero(Cond::Eq, ok);
            code.load(Kind::Ref, 1);
            code.op(0xbe);
            code.if_zero(Cond::Eq, ok);
            code.load(Kind::Ref, 0);
            code.iconst(0);
            code.iconst(20);
            code.iconst(10);
            code.op(0x68); // imul: 200 folded, since iconst takes a byte
            code.op(0x54); // bastore
            code.load(Kind::Ref, 0);
            code.iconst(0);
            code.op(0x33); // baload
            code.iconst(-56);
            code.if_icmp(Cond::Ne, fail);
            code.load(Kind::Ref, 1);
            code.iconst(0);
            code.op(0x34); // caload
            code.if_zero(Cond::Lt, fail);
            code.load(Kind::Ref, 1);
            code.iconst(0);
            code.iconst(-1);
            code.op(0x55); // castore
            code.load(Kind::Ref, 1);
            code.iconst(0);
            code.op(0x34);
            code.iconst(16);
            code.iconst(16);
            code.op(0x68);
            code.op(0x59); // dup
            code.op(0x68); // imul: 65536 folded
            code.iconst(1);
            code.op(0x64); // isub
            code.if_icmp(Cond::Ne, fail);
            code.bind(ok);
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);
    }

    #[test]
    fn an_overflow_check_calls_into_math() {
        // Math.multiplyExact(a, b) throws exactly when (long) a * b does not fit an int, and returns a * b
        // otherwise: both sides are the engine's own circuits, which fold together.
        let cp = harness("(II)V", |code, writer, fail| {
            let try_start = code.label();
            let try_end = code.label();
            let handler = code.label();
            let ok = code.label();
            let exact = writer.pool.method_ref("java/lang/Math", "multiplyExact", "(II)I");
            let fits = |code: &mut CodeBuilder, target| {
                // (long) a * (long) b == (long) (a * b)  ->  jump to target
                code.load(Kind::Int, 0);
                code.op(0x85); // i2l
                code.load(Kind::Int, 1);
                code.op(0x85);
                code.op(0x69); // lmul
                code.load(Kind::Int, 0);
                code.load(Kind::Int, 1);
                code.op(0x68); // imul
                code.op(0x85);
                code.op(0x94); // lcmp
                code.if_zero(Cond::Eq, target);
            };
            code.bind(try_start);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op_u16(0xb8, exact);
            code.load(Kind::Int, 0);
            code.load(Kind::Int, 1);
            code.op(0x68);
            code.if_icmp(Cond::Ne, fail); // the exact product is the product
            let fine = code.label();
            fits(code, fine);
            code.goto(fail); // returned although the product does not fit
            code.bind(fine);
            code.bind(try_end);
            code.goto(ok);
            code.bind(handler);
            code.op(0x57);
            fits(code, fail); // threw although the product fits
            code.bind(ok);
            let arithmetic = writer.pool.class("java/lang/ArithmeticException");
            code.handler(try_start, try_end, handler, Some(arithmetic));
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Verified, "{:?}", out.problem);

        // addExact on longs: a claim that it never throws is refuted with inputs that overflow.
        let cp = harness("(JJ)V", |code, writer, fail| {
            let try_start = code.label();
            let try_end = code.label();
            let handler = code.label();
            let ok = code.label();
            let exact = writer.pool.method_ref("java/lang/Math", "addExact", "(JJ)J");
            code.bind(try_start);
            code.load(Kind::Long, 0);
            code.load(Kind::Long, 2);
            code.op_u16(0xb8, exact);
            code.op(0x58); // pop2
            code.bind(try_end);
            code.goto(ok);
            code.bind(handler);
            code.op(0x57);
            code.goto(fail);
            code.bind(ok);
            let arithmetic = writer.pool.class("java/lang/ArithmeticException");
            code.handler(try_start, try_end, handler, Some(arithmetic));
        });
        let out = run(&cp);
        assert_eq!(out.verdict, Verdict::Violation, "{:?}", out.problem);
        let a: i64 = out.raw_inputs[&0].parse().unwrap();
        let b: i64 = out.raw_inputs[&2].parse().unwrap();
        assert!(a.checked_add(b).is_none(), "{a} + {b}");
    }

    /// A debug build stops where what a rule gave is wrong at one of the inputs that take its path. One more than a number is
    /// more, but for the greatest one. A build that does not check its steps compares nothing.
    #[test]
    fn a_debug_build_stops_at_a_wrong_result() {
        let mut b = Blaster::new();
        b.checks = true;
        let x = b.fresh(32);
        b.draw(&[], std::slice::from_ref(&x));
        let [one, most] = [1, i64::from(i32::MAX)].map(|n| b.constant(n, 32));
        let (more, less) = (b.add(&x, &one), b.slt(&x, &most));
        let mut said = |conditions: &[Lit]| {
            let asked = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| hold(&mut b, conditions, "a sum", &[&more, &x], |v| v[0] == v[1] + 1)));
            asked.err().map(|said| said.downcast_ref::<String>().unwrap().clone())
        };
        assert_eq!(said(&[less]), None);
        assert_eq!(said(&[]).as_deref(), Some("a sum is wrong on a path where the words are [-2147483648, 2147483647]"));
        let compared = b.step_checks();
        assert!(compared > 1500, "{compared}: the inputs drawn, without the greatest number the first time");
        b.checks = false;
        hold(&mut b, &[], "a sum", &[&more, &x], |v| v[0] == v[1] + 1);
        assert_eq!(b.step_checks(), compared);
    }
}
