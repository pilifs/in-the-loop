package values;

import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

/**
 * The boundary cases of every operation the values models implement (lib/tests/values.rs,
 * values::operations): each static method calls one operation on values made from its int arguments, and the test
 * runs it on the JVM, in the interpreter and in the own checker (through a generated method asserting the JVM's
 * outcome), which must all agree. Each operation's evidence record names the methods that sample it, and the
 * exceptions they were seen to throw.
 *
 * A String is made at run time by concatenating chars (never a literal with an isolated surrogate, which the class
 * reader decodes lossily), a list by List.of over items made by their constructor, and a map by HashMap's
 * constructors and put, its keys Strings made the same way.
 */
public final class Operations {
    private Operations() {
    }

    /** The first n of the code units a, b, c as a fresh String, or null for a negative n. */
    static String of(int n, int a, int b, int c) {
        if (n < 0) {
            return null;
        }
        switch (n) {
            case 0:
                return "";
            case 1:
                return "" + (char) a;
            case 2:
                return "" + (char) a + (char) b;
            default:
                return "" + (char) a + (char) b + (char) c;
        }
    }

    // java.lang.String

    static int copiedRange(int unit, int offset, int count) {
        char[] chars = unit < 0 ? null : new char[]{17, (char) unit, 29};
        String value = new String(chars, offset, count);
        chars[1] = 'x';
        return value.isEmpty() ? 0 : value.charAt(0);
    }

    static int codePointAtUnit(int n, int a, int b, int c, int index) {
        return of(n, a, b, c).codePointAt(index);
    }

    static int copiedUnits(int n, int unit, int offset) {
        String s = of(n, unit, 0, 0);
        char[] dst = offset < 0 ? null : new char[] {17, 23, 29};
        s.getChars(0, n < 0 ? 0 : n, dst, Math.max(offset, 0));
        return dst[0] + 31 * dst[1] + 961 * dst[2];
    }

    /** A text read into a buffer far longer than it, and part of the buffer copied into another, each from a known place. */
    static int unitsInLongBuffer(int n, int unit, int count) {
        String s = of(n, unit, 'b', 'c');
        char[] buffer = new char[200];
        for (int i = 0; i < 8; i++) buffer[i] = (char) (17 + i);
        s.getChars(0, count, buffer, 3);
        char[] copy = new char[150];
        copy[139] = copy[140] = copy[143] = copy[144] = 5;
        System.arraycopy(buffer, 2, copy, 140, count + 1);
        int sum = 0;
        for (int i = 0; i < 8; i++) sum = 31 * sum + buffer[i];
        for (int i = 138; i < 146; i++) sum = 31 * sum + copy[i];
        return sum;
    }

    static int separateUnits(int n, int unit) {
        String s = of(n, unit, 0, 0);
        char[] a = s.toCharArray(), b = s.toCharArray();
        if (a == b || a.length != s.length()) return -1;
        if (n == 0) return 0;
        a[0] = 'x';
        return s.charAt(0) == b[0] ? b[0] : -1;
    }

    static int length(int n, int a, int b, int c) {
        return of(n, a, b, c).length();
    }

    static boolean isEmpty(int n, int a, int b, int c) {
        return of(n, a, b, c).isEmpty();
    }

    static boolean isBlank(int n, int a, int b, int c) {
        return of(n, a, b, c).isBlank();
    }

    static int charAt(int n, int a, int b, int c, int i) {
        return of(n, a, b, c).charAt(i);
    }

    /** One String's content against another's: either may be null (the receiver's a NullPointerException). */
    static boolean equalsContent(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c).equals(of(m, d, e, f));
    }

    static boolean equalsItself(int n, int a, int b, int c) {
        String s = of(n, a, b, c);
        return s.equals(s);
    }

    static boolean equalsAnotherClass(int n, int a, int b, int c) {
        return of(n, a, b, c).equals(new Object());
    }

    /** Equal content, two objects: equal, and not the same reference. */
    static boolean equalNotSame(int n, int a, int b, int c) {
        String s = of(n, a, b, c);
        String t = of(n, a, b, c);
        return s.equals(t) && s != t;
    }

    static boolean startsWith(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c).startsWith(of(m, d, e, f));
    }

    static boolean sameButForCase(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c).equalsIgnoreCase(of(m, d, e, f));
    }

    static int orderedButForCase(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c).compareToIgnoreCase(of(m, d, e, f));
    }

    /** The order a map with names of any case is made with: the same one, which takes null for neither. */
    static int orderedByTheComparator(int n, int a, int b, int c, int m, int d, int e, int f) {
        return String.CASE_INSENSITIVE_ORDER.compare(of(n, a, b, c), of(m, d, e, f));
    }

    static boolean prefixAt(int n, int a, int b, int c, int m, int d, int e, int f, int offset) {
        return of(n, a, b, c).startsWith(of(m, d, e, f), offset);
    }

    static boolean endsWith(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c).endsWith(of(m, d, e, f));
    }

    static int indexOfChar(int n, int a, int b, int c, int ch) {
        return of(n, a, b, c).indexOf(ch);
    }

    static int lastIndexOfCharFrom(int n, int a, int b, int c, int ch, int from) {
        return of(n, a, b, c).lastIndexOf(ch, from);
    }

    static int lastIndexOfChar(int n, int a, int b, int c, int ch) {
        return of(n, a, b, c).lastIndexOf(ch);
    }

    static int indexOfCharFrom(int n, int a, int b, int c, int ch, int from) {
        return of(n, a, b, c).indexOf(ch, from);
    }

    static int indexOfString(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c).indexOf(of(m, d, e, f));
    }

    static int indexOfStringFrom(int n, int a, int b, int c, int m, int d, int e, int from) {
        return of(n, a, b, c).indexOf(of(m, d, e, 0), from);
    }

    /**
     * What a method made of s, against the content expected: 0 for another content, 2 for s itself, 3 for the
     * literal "", 1 for any other String of that content.
     */
    static int made(String s, String part, String want) {
        if (!part.equals(want)) {
            return 0;
        }
        return part == s ? 2 : part == "" ? 3 : 1;
    }

    static boolean concatUnits(int n, int first, int m, int last) {
        String left = of(n, first, 0, 0);
        String right = of(m, last, 0, 0);
        String joined = left.concat(right);
        return joined.length() == n + m && (joined == left) == (m == 0)
                && (n == 0 || joined.charAt(0) == (char) first)
                && (m == 0 || joined.charAt(n) == (char) last);
    }

    static int canonicalLiteral(int choice) {
        String value = choice == 0 ? "decimal" : choice == 1 ? "\ud800" : null;
        return value.intern() == value ? 1 : 0;
    }

    static int trimmedUnits(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c).trim().equals(of(m, d, e, f)) ? 1 : 0;
    }

    static int substringFrom(int n, int a, int b, int c, int from, int m, int d, int e, int f) {
        String s = of(n, a, b, c);
        return made(s, s.substring(from), of(m, d, e, f));
    }

    static int substring(int n, int a, int b, int c, int from, int to, int m, int d, int e, int f) {
        String s = of(n, a, b, c);
        return made(s, s.substring(from, to), of(m, d, e, f));
    }

    static int toLowerCase(int n, int a, int b, int c, int m, int d, int e, int f) {
        String s = of(n, a, b, c);
        return made(s, s.toLowerCase(), of(m, d, e, f));
    }

    /** The locales of the lower-casing cases, by index: constants and plain language tags, and null for any other index. */
    static Locale locale(int k) {
        switch (k) {
            case 0:
                return Locale.ROOT;
            case 1:
                return Locale.forLanguageTag("en-US");
            case 2:
                return Locale.forLanguageTag("tr-TR");
            case 3:
                return Locale.forLanguageTag("az-Latn-AZ");
            case 4:
                return Locale.forLanguageTag("lt-LT");
            case 5:
                return Locale.US;
            case 6:
                return Locale.forLanguageTag("TR");
            case 7:
                return Locale.forLanguageTag("tur");
            default:
                return null;
        }
    }

    static int toLowerCaseIn(int k, int n, int a, int b, int c, int m, int d, int e, int f) {
        String s = of(n, a, b, c);
        return made(s, s.toLowerCase(locale(k)), of(m, d, e, f));
    }

    /** Under a default locale the case sets, the second of two: the runner puts the JVM's own back after each case. */
    static int toLowerCaseUnder(int j, int k, int n, int a, int b, int c, int m, int d, int e, int f) {
        Locale.setDefault(locale(j));
        Locale.setDefault(locale(k));
        String s = of(n, a, b, c);
        return made(s, s.toLowerCase(), of(m, d, e, f));
    }

    /** The parts at one character, every one kept: how many for a negative i, else what the ith is. */
    static int split(int n, int a, int b, int c, int i, int m, int d, int e, int f) {
        String s = of(n, a, b, c);
        String[] parts = s.split("\\*", -1);
        return i < 0 ? parts.length : made(s, parts[i], of(m, d, e, f));
    }

    static int splitByNull(int n, int a, int b, int c) {
        return of(n, a, b, c).split(null, -1).length;
    }

    static int splitDefault(int n, int a, int b, int c, int delimiter) {
        String pattern = delimiter == 0 ? ":" : delimiter == 1 ? "\\s+>\\s+" : null;
        return of(n, a, b, c).split(pattern).length;
    }

    /** Whether every code unit, as the int the stream gives, is below the limit. */
    static boolean chars(int n, int a, int b, int c, int limit) {
        return of(n, a, b, c).chars().allMatch(u -> u >= 0 && u < limit);
    }

    /** The UTF-8 encoding: how many bytes for a negative i, else the ith. */
    static int getBytes(int n, int a, int b, int c, int i) {
        byte[] bytes = of(n, a, b, c).getBytes(StandardCharsets.UTF_8);
        return i < 0 ? bytes.length : bytes[i];
    }

    static int getBytesByNull(int n, int a, int b, int c) {
        return of(n, a, b, c).getBytes((Charset) null).length;
    }

    /** The US-ASCII encoding: how many bytes for a negative i, else the ith. */
    static int getBytesAscii(int n, int a, int b, int c, int i) {
        byte[] bytes = of(n, a, b, c).getBytes(StandardCharsets.US_ASCII);
        return i < 0 ? bytes.length : bytes[i];
    }

    /** The UTF-8 encoding by one of the names the JDK takes for it (by `name`: 0 to 3), as getBytes above; -1000
     * where the JDK has no such charset, which it has. */
    static int getBytesNamed(int n, int a, int b, int c, int name, int i) {
        try {
            byte[] bytes = of(n, a, b, c).getBytes(name == 0 ? "UTF-8" : name == 1 ? "utf8" : name == 2 ? "Unicode-1-1-UTF-8" : "uTf-8");
            return i < 0 ? bytes.length : bytes[i];
        } catch (java.io.UnsupportedEncodingException e) {
            return -1000;
        }
    }

    static int getBytesNamedNull(int n, int a, int b, int c) {
        try {
            return of(n, a, b, c).getBytes((String) null).length;
        } catch (java.io.UnsupportedEncodingException e) {
            return -1000;
        }
    }

    /** A constant regular expression of classes, a group of alternatives and counts, against the whole String. */
    static boolean matches(int n, int a, int b, int c) {
        return of(n, a, b, c).matches("[a-c]x{1,2}|(\\d|\\$)[^0-9]?");
    }

    static boolean matchesByNull(int n, int a, int b, int c) {
        return of(n, a, b, c).matches(null);
    }

    /** A String's toString is the String itself: 2. */
    static int toString(int n, int a, int b, int c) {
        String s = of(n, a, b, c);
        return made(s, s.toString(), s);
    }

    /** toString called through Object runs the String's, as the JVM dispatches it. */
    static int toStringAsObject(int n, int a, int b, int c) {
        String s = of(n, a, b, c);
        Object o = s;
        return made(s, o.toString(), s);
    }

    /** The compiler's concatenation of two Strings and a constant, null as "null". */
    static String concatenated(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c) + "-" + of(m, d, e, f);
    }

    /** The compiler's concatenation of a String and a char. */
    static String withChar(int n, int a, int b, int c, int d) {
        return of(n, a, b, c) + (char) d;
    }

    /** A literal's code units: NUL and a supplementary character's pair, which the class file keeps. */
    static int literalUnit(int i) {
        return "A\u0000😀".charAt(i);
    }

    static boolean literalInterned() {
        return "ab" == "a" + "b";
    }

    /** A literal's isolated surrogates, which the class file keeps unit for unit, as it keeps a pair. */
    static int literalLoneSurrogate(int i) {
        return "\uDBFFa\uDC00\uD83D".charAt(i);
    }

    /** Two literals that differ only in an isolated surrogate are two Strings, of two contents. */
    static int literalsOfLoneSurrogates() {
        String high = "\uDBFF";
        String other = "\uDBFE";
        return (high == other ? 4 : 0) + (high.equals(other) ? 2 : 0) + (high == "\uDBFF" ? 1 : 0);
    }

    static int hashCode(int n, int a, int b, int c) {
        return of(n, a, b, c).hashCode();
    }

    /** Of twice the code units, where the sum passes an int. */
    static int hashCodeOfConcatenation(int n, int a, int b, int c) {
        return (of(n, a, b, c) + of(n, a, b, c)).hashCode();
    }

    // java.lang.String, called as the Object or the CharSequence it is: the bytecode names that class, and the JVM
    // runs the String's method.

    static int compareUnits(int n, int a, int b, int c, int m, int d, int e, int f) {
        return of(n, a, b, c).compareTo(of(m, d, e, f));
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    static int compareBridge(int kind) {
        Comparable value = of(1, 0xd800, 0, 0);
        Object other = kind == 0 ? of(1, 0xd802, 0, 0) : kind == 1 ? null : new Object();
        return value.compareTo(other);
    }

    static int hashCodeThroughObject(int n, int a, int b, int c) {
        Object o = of(n, a, b, c);
        return o.hashCode();
    }

    static boolean equalsThroughObject(int n, int a, int b, int c, int m, int d, int e, int f) {
        Object o = of(n, a, b, c);
        return o.equals(of(m, d, e, f));
    }

    static int lengthThroughCharSequence(int n, int a, int b, int c) {
        CharSequence s = of(n, a, b, c);
        return s.length();
    }

    static int charAtThroughCharSequence(int n, int a, int b, int c, int i) {
        CharSequence s = of(n, a, b, c);
        return s.charAt(i);
    }

    static boolean isEmptyThroughCharSequence(int n, int a, int b, int c) {
        CharSequence s = of(n, a, b, c);
        return s.isEmpty();
    }

    // java.util.List: List.of, List.copyOf, size, isEmpty, get, the iterator and the changes they refuse

    /** An element: a mutable application object. */
    static final class Item {
        int value;

        Item(int value) {
            this.value = value;
        }
    }

    /** n distinct items (0 to 10, List.of's fixed forms), item i of value i. */
    static List<Item> items(int n) {
        Item[] m = new Item[10];
        for (int i = 0; i < 10; i++) {
            m[i] = new Item(i);
        }
        switch (n) {
            case 0:
                return List.of();
            case 1:
                return List.of(m[0]);
            case 2:
                return List.of(m[0], m[1]);
            case 3:
                return List.of(m[0], m[1], m[2]);
            case 4:
                return List.of(m[0], m[1], m[2], m[3]);
            case 5:
                return List.of(m[0], m[1], m[2], m[3], m[4]);
            case 6:
                return List.of(m[0], m[1], m[2], m[3], m[4], m[5]);
            case 7:
                return List.of(m[0], m[1], m[2], m[3], m[4], m[5], m[6]);
            case 8:
                return List.of(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7]);
            case 9:
                return List.of(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8]);
            default:
                return List.of(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9]);
        }
    }

    /** List.of over n elements of which the one at index at is null: a NullPointerException where it is one of them. */
    static int ofWithNull(int n, int at) {
        Item x = new Item(0);
        Item a = at == 0 ? null : x;
        Item b = at == 1 ? null : x;
        Item c = at == 2 ? null : x;
        List<Item> l = n == 1 ? List.of(a) : n == 2 ? List.of(a, b) : List.of(a, b, c);
        return l.size();
    }

    /** List.of keeps a duplicate and the identity of its elements: element 1 is element 0's object. */
    static boolean ofKeepsDuplicates(int v) {
        Item x = new Item(v);
        List<Item> l = List.of(x, x, new Item(v));
        return l.size() == 3 && l.get(0) == l.get(1) && l.get(1) != l.get(2);
    }

    static int callerArray(int size, int nullSlot) {
        Item first = new Item(3), other = new Item(5);
        Item[] source = size < 0 ? null : new Item[size];
        if (source != null) {
            for (int i = 0; i < size; i++) source[i] = i == nullSlot ? null : (i % 2 == 0 ? first : other);
        }
        List<Item> list = List.of(source);
        if (size == 0) return list == List.<Item>of() ? 1 : 0;
        source[0] = other;
        first.value = 11;
        return list.get(0) == first && list.get(0).value == 11 && list.get(size - 1) == (size % 2 == 0 ? other : first) ? size : 0;
    }

    static final class Query {
        int calls;
        @Override public boolean equals(Object candidate) {
            calls = calls * 10 + (candidate instanceof Item ? ((Item) candidate).value : 9);
            return candidate instanceof Item && ((Item) candidate).value == 2;
        }
    }

    static int searchOrder(int size, int operation, int mode) {
        Query q = new Query();
        Object first = mode == 2 ? q : new Item(1);
        List<Object> list = size == 0 ? List.of() : size == 1 ? List.of(first)
                : size == 2 ? List.of(first, new Item(2)) : List.of(first, new Item(2), new Item(2));
        Object needle = mode == 0 ? null : q;
        int index = operation == 0 ? (list.contains(needle) ? 1 : 0)
                : operation == 1 ? list.indexOf(needle) : list.lastIndexOf(needle);
        return index * 10000 + q.calls;
    }

    /** An element is the object given, not a copy: a change through the list is seen through the object. */
    static int elementsAreTheObjects(int v) {
        Item x = new Item(0);
        List<Item> l = List.of(x);
        l.get(0).value = v;
        return x.value;
    }

    static boolean emptyIsShared() {
        return List.of() == List.of();
    }

    static boolean otherwiseFresh(int n) {
        Item x = new Item(0);
        return n == 1 ? List.of(x) != List.of(x) : List.of(x, x, x) != List.of(x, x, x);
    }

    static int size(int n) {
        return items(n).size();
    }

    static boolean isEmptyList(int n) {
        return items(n).isEmpty();
    }

    /** Element i's value: IndexOutOfBoundsException out of range for a list of one or two, ArrayIndexOutOfBoundsException otherwise. */
    static int get(int n, int i) {
        return items(n).get(i).value;
    }

    /** The values, in order, by an enhanced for, as a number in base 16. */
    static int iterated(int n) {
        int out = 0;
        for (Item it : items(n)) {
            out = out * 16 + it.value + 1;
        }
        return out;
    }

    /** next() k times: NoSuchElementException past the end. */
    static int nextPastTheEnd(int n, int k) {
        Iterator<Item> it = items(n).iterator();
        int last = -1;
        for (int i = 0; i < k; i++) {
            last = it.next().value;
        }
        return it.hasNext() ? last : -2 - last;
    }

    static boolean add(int n) {
        return items(n).add(new Item(0));
    }

    static int set(int n, int i) {
        return items(n).set(i, new Item(0)).value;
    }

    static int removeAt(int n, int i) {
        return items(n).remove(i).value;
    }

    static int clear(int n) {
        List<Item> l = items(n);
        l.clear();
        return l.size();
    }

    static int iteratorRemove(int n) {
        Iterator<Item> it = items(n).iterator();
        it.next();
        it.remove();
        return 0;
    }

    /** copyOf of a list of the family is the list itself; of null a NullPointerException. */
    static boolean copyOfIsTheList(int n) {
        List<Item> l = n < 0 ? null : items(n);
        return List.copyOf(l) == l;
    }

    // java.util.HashMap: HashMap(), HashMap(int), put, get, containsKey, size and isEmpty, over String keys

    /** The key of index i: a fresh String of one letter, "a" for 0. */
    static String key(int i) {
        return of(1, 'a' + i, 0, 0);
    }

    /** A map of the first n keys, key i to an item of value i, called as the Map it is. */
    static Map<String, Item> map(int n) {
        Map<String, Item> m = new HashMap<>();
        for (int i = 0; i < n; i++) {
            m.put(key(i), new Item(i));
        }
        return m;
    }

    static int mapNew() {
        return new HashMap<String, Item>().size();
    }

    /** An IllegalArgumentException for a negative capacity. */
    static int mapOfCapacity(int capacity) {
        return new HashMap<String, Item>(capacity).size();
    }

    /** A new key's put returns null and adds it: 1, and ten times the size after. */
    static int mapPut(int n) {
        Map<String, Item> m = map(n);
        return (m.put(key(n), new Item(n)) == null ? 1 : 0) + 10 * m.size();
    }

    /** A put of key k over the first n: the value it returns (-1 for none), the one held after, and the size. */
    static int mapPutReplaces(int n, int k) {
        Map<String, Item> m = map(n);
        Item old = m.put(key(k), new Item(7));
        return (old == null ? -1 : old.value) * 100 + m.get(key(k)).value * 10 + m.size();
    }

    /** null is a key like any other: added, replaced, found and counted. */
    static int mapPutNullKey() {
        Map<String, Item> m = map(2);
        int first = m.put(null, new Item(7)) == null ? 1 : 0;
        int second = m.put(null, new Item(8)).value;
        return first * 1000 + second * 100 + m.get(null).value * 10 + m.size();
    }

    /** The value of key k among the first n, -1 where it has none. */
    static int mapGet(int n, int k) {
        Item item = map(n).get(key(k));
        return item == null ? -1 : item.value;
    }

    /** A key is found by content: by another String of the same code units, the empty one and null included. */
    static int mapGetEqualKey(int n, int a, int b, int c) {
        Map<String, Item> m = map(2);
        m.put(of(n, a, b, c), new Item(5));
        return m.get(of(n, a, b, c)).value * 10 + m.size();
    }

    static boolean mapGetNullKey(int n) {
        return map(n).get(null) == null;
    }

    /** A key held with a null value: get returns null, as for a key not held. */
    static boolean mapGetNullValue() {
        Map<String, Item> m = new HashMap<>();
        return m.put("a", null) == null && m.get("a") == null && m.size() == 1;
    }

    /** "Aa" and "BB" have one hash code and are two keys, called on the HashMap itself. */
    static int mapGetCollidingKeys() {
        HashMap<String, Item> m = new HashMap<>(4);
        m.put(of(2, 'A', 'a', 0), new Item(1));
        m.put(of(2, 'B', 'B', 0), new Item(2));
        return m.get(of(2, 'A', 'a', 0)).value * 100 + m.get(of(2, 'B', 'B', 0)).value * 10 + m.size();
    }

    static boolean mapContainsKey(int n, int k) {
        return map(n).containsKey(key(k));
    }

    static boolean mapContainsNullValued() {
        Map<String, Item> m = new HashMap<>();
        m.put("a", null);
        return m.containsKey("a") && !m.containsKey("b") && !m.containsKey(null);
    }

    /** The first n keys, the first put again: counted once. */
    static int mapSize(int n) {
        Map<String, Item> m = map(n);
        if (n > 0) {
            m.put(key(0), new Item(9));
        }
        return m.size();
    }

    static boolean mapIsEmpty(int n) {
        return map(n).isEmpty();
    }

    // The JDK's static calls over references: Objects.requireNonNull and Pattern.compile of a plain constant

    /** The reference itself, or a NullPointerException for null. */
    static int requireNonNull(int n, int a, int b, int c) {
        String s = of(n, a, b, c);
        return Objects.requireNonNull(s) == s ? s.length() : -2;
    }

    static int requireNonNullWithMessage(int n, int a, int b, int c) {
        String s = of(n, a, b, c);
        return Objects.requireNonNull(s, "a String") == s ? s.length() : -2;
    }

    /** A constant regular expression of the plain form compiles; null is a NullPointerException. */
    static boolean patternCompile(int which) {
        String regex;
        switch (which) {
            case 0:
                regex = "//+";
                break;
            case 1:
                regex = "^/a?b*$";
                break;
            case 2:
                regex = "";
                break;
            default:
                regex = null;
        }
        return Pattern.compile(regex) != null;
    }

    static boolean patternsAreFresh() {
        return Pattern.compile("/$") != Pattern.compile("/$");
    }

    /** A constant with a class and a count compiles to a Pattern that says whether it matches all of a String. */
    static boolean patternMatches(int n, int a, int b, int c) {
        return Pattern.compile("\\A[./A-Za-z0-9]{2,3}").matcher(of(n, a, b, c)).matches();
    }
}
