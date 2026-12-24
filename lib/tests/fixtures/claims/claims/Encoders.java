package claims;

import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CoderResult;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;

/** What an encoder of UTF-8 makes of text, written out from the encoding's own ranges: the bytes, and how far it got. */
public final class Encoders {
    /** The bytes of a code point. */
    static byte[] bytes(int c) {
        if (c < 0x80) return new byte[] {(byte) c};
        if (c < 0x800) return new byte[] {(byte) (0xC0 | c >> 6), (byte) (0x80 | c & 0x3F)};
        if (c < 0x10000) return new byte[] {(byte) (0xE0 | c >> 12), (byte) (0x80 | c >> 6 & 0x3F), (byte) (0x80 | c & 0x3F)};
        return new byte[] {(byte) (0xF0 | c >> 18), (byte) (0x80 | c >> 12 & 0x3F), (byte) (0x80 | c >> 6 & 0x3F), (byte) (0x80 | c & 0x3F)};
    }

    static boolean high(char c) { return c >= 0xD800 && c < 0xDC00; }

    static boolean low(char c) { return c >= 0xDC00 && c < 0xE000; }

    static boolean same(ByteBuffer out, int at, byte[] want) {
        if (out.limit() < at + want.length) return false;
        for (int i = 0; i < want.length; i++) if (out.get(at + i) != want[i]) return false;
        return true;
    }

    /** One unit: its bytes, or a complaint about half a pair. */
    public static boolean unit(char c) throws CharacterCodingException {
        try {
            ByteBuffer out = StandardCharsets.UTF_8.newEncoder().encode(CharBuffer.wrap(new char[] {c}));
            byte[] want = bytes(c);
            return !high(c) && !low(c) && out.position() == 0 && out.limit() == want.length && same(out, 0, want);
        } catch (MalformedInputException e) {
            return (high(c) || low(c)) && e.getInputLength() == 1;
        }
    }

    /** Two units: a pair is one character of four bytes, and an encoder used before starts afresh. */
    public static boolean two(char a, char b) throws CharacterCodingException {
        CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder();
        if (encoder.encode(CharBuffer.wrap(new char[] {'x'})).limit() != 1) return false;
        boolean pair = high(a) && low(b);
        boolean broken = !pair && (high(a) || low(a) || high(b) || low(b));
        try {
            ByteBuffer out = encoder.encode(CharBuffer.wrap(new char[] {a, b}));
            byte[] first = pair ? bytes(0x10000 + (a - 0xD800 << 10) + b - 0xDC00) : bytes(a);
            byte[] second = pair ? new byte[0] : bytes(b);
            return !broken && out.limit() == first.length + second.length && same(out, 0, first) && same(out, first.length, second);
        } catch (MalformedInputException e) {
            return broken;
        }
    }

    /** Into too little room nothing of a character is written, and nothing of it is taken. */
    public static boolean room(char c, int room) {
        if (high(c) || low(c) || room < 0 || room > 4) return true;
        CharBuffer in = CharBuffer.wrap(new char[] {c});
        ByteBuffer out = ByteBuffer.allocate(room);
        CoderResult result = StandardCharsets.UTF_8.newEncoder().encode(in, out, true);
        boolean fits = bytes(c).length <= room;
        return result.isOverflow() == !fits && result.isUnderflow() == fits && in.position() == (fits ? 1 : 0) && out.position() == (fits ? bytes(c).length : 0);
    }

    /** A String as a buffer gives what the array of its units does, from the place it is opened at. */
    public static boolean overText(char a, char b, int from) {
        if (from < 0 || from > 2) return true;
        String text = new String(new char[] {a, b});
        CharBuffer in = CharBuffer.wrap(text, from, 2);
        if (in.length() != 2 - from || in.position() != from || !in.isReadOnly()) return false;
        if (from < 2 && CharBuffer.wrap(text).charAt(from) != (from == 0 ? a : b)) return false;
        ByteBuffer out = ByteBuffer.allocate(8);
        ByteBuffer want = ByteBuffer.allocate(8);
        CoderResult result = StandardCharsets.UTF_8.newEncoder().encode(in, out, true);
        CoderResult other = StandardCharsets.UTF_8.newEncoder().encode(CharBuffer.wrap(new char[] {a, b}, from, 2 - from), want, true);
        if (result.isMalformed() != other.isMalformed() || out.position() != want.position()) return false;
        for (int i = 0; i < out.position(); i++) if (out.get(i) != want.get(i)) return false;
        return true;
    }

    /** Wrong: a unit is a byte. */
    public static boolean unitIsByte(char c) throws CharacterCodingException {
        return high(c) || low(c) || StandardCharsets.UTF_8.newEncoder().encode(CharBuffer.wrap(new char[] {c})).limit() == 1;
    }

    /** Wrong: what does not fit is taken all the same. */
    public static boolean takesAnyway(char c) {
        if (high(c) || low(c)) return true;
        CharBuffer in = CharBuffer.wrap(new char[] {c});
        StandardCharsets.UTF_8.newEncoder().encode(in, ByteBuffer.allocate(2), true);
        return in.position() == 1;
    }

    public static void main(String[] args) throws CharacterCodingException {
        char[] some = {0, 'a', 0x7F, 0x80, 0xE9, 0x7FF, 0x800, 0x20AC, 0xD7FF, 0xD800, 0xDBFF, 0xDC00, 0xDFFF, 0xE000, 0xFFFF};
        for (char a : some) {
            if (!unit(a)) throw new AssertionError((int) a);
            for (char b : some) if (!two(a, b) || !overText(a, b, 0) || !overText(a, b, 1) || !overText(a, b, 2)) throw new AssertionError((int) a + " " + (int) b);
            for (int room = 0; room < 5; room++) if (!room(a, room)) throw new AssertionError((int) a + " in " + room);
        }
        if (!unitIsByte('a') || unitIsByte('\u00E9') || !takesAnyway('\u00E9') || takesAnyway('\u20AC')) throw new AssertionError();
    }
}
