package org.apache.commons.csv;

import java.io.IOException;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;

/** T6 · The bytes counted behind the reader are the UTF-8 length of the units it gave, however they were asked for. */
public class ReaderStudy {
    /** What the first n units take in UTF-8, written out from the encoding's own ranges. A pair is charged when it is whole. */
    static int bytes(char[] text, int n) {
        int sum = 0;
        for (int i = 0; i < n; i++) {
            char c = text[i];
            if (c < 0x80) sum += 1;
            else if (c < 0x800) sum += 2;
            else if (c < 0xD800 || c > 0xDFFF) sum += 3;
            else if (c > 0xDBFF) sum += 4;
        }
        return sum;
    }

    /** Whether each high surrogate is followed by a low one, and each low one follows a high one. */
    static boolean paired(char[] text) {
        boolean open = false;
        for (char c : text) {
            boolean low = c >= 0xDC00 && c <= 0xDFFF;
            if (low != open) return false;
            open = c >= 0xD800 && c <= 0xDBFF;
        }
        return !open;
    }

    static ExtendedBufferedReader over(char[] text) {
        return new ExtendedBufferedReader(new StringReader(new String(text)), StandardCharsets.UTF_8, true);
    }

    /** T6.1: two bulk reads into any place of an array, which may part a pair. Any text that is not paired is out of the claim. */
    public static boolean bulk(char[] text, int off, int first, int second) throws IOException {
        if (!paired(text)) return true;
        ExtendedBufferedReader in = over(text);
        char[] to = new char[off + 3];
        int at = 0;
        for (int turn = 0; turn < 2; turn++) {
            int asked = turn == 0 ? first : second, left = text.length - at;
            int n = in.read(to, off, asked);
            if (n != (asked == 0 ? 0 : left == 0 ? -1 : Math.min(asked, left))) return false;
            for (int i = 0; i < n; i++) if (to[off + i] != text[at + i]) return false;
            if (n > 0) at += n;
            if (in.getBytesRead() != bytes(text, at)) return false;
        }
        return true;
    }

    /** T6.2: one unit at a time. */
    public static boolean single(char[] text) throws IOException {
        if (!paired(text)) return true;
        ExtendedBufferedReader in = over(text);
        for (int i = 0; i < text.length; i++) if (in.read() != text[i] || in.getBytesRead() != bytes(text, i + 1)) return false;
        return true;
    }

    /** T6.3: a read that reports the end moves neither count. The class says nothing of it. */
    public static boolean atEnd(char[] text) throws IOException {
        if (!paired(text)) return true;
        ExtendedBufferedReader in = over(text);
        for (int i = 0; i < text.length; i++) if (in.read() != text[i]) return false;
        return in.read() == -1 && in.getBytesRead() == bytes(text, text.length) && in.getPosition() == text.length;
    }

    /** Positive control: two ASCII letters at the front of the array. */
    public static boolean control(int asked) throws IOException {
        return bulk(new char[] {'a', 'b'}, 0, asked, 0);
    }

    /** False control: a unit counts for a byte. */
    public static boolean countsUnits(int asked) throws IOException {
        ExtendedBufferedReader in = over(new char[] {'a', 0xE9});
        return in.read(new char[2], 0, asked) == asked && in.getBytesRead() == asked;
    }
}
