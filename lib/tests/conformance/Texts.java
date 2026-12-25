/**
 * Which object a method of String gives back where it changes nothing or leaves nothing. {@link #main} prints a line for every
 * text and method with what this JVM says: 0 for the String itself, 1 for the literal "", 2 for another String with the same
 * contents, and 3 for one with others.
 */
public class Texts {
    private static final String[] TEXTS = {"a1b2", "AB", "  ", "", "a", " x ", "\u4e00b1", "aaa", "a1"};
    private static final int METHODS = 33;

    /** Each text is there twice: as a String of its own, and as the literal. */
    static int told(int text, int method) {
        String known = TEXTS[text >> 1], s = (text & 1) == 0 ? new String(known) : known, made = made(s, method);
        return made == s ? 0 : made == "" ? 1 : made.equals(s) ? 2 : 3;
    }

    private static String made(String s, int method) {
        switch (method) {
            case 0: return s.replace('a', 'a');
            case 1: return s.replace('z', 'a');
            case 2: return s.replace('a', 'b');
            case 3: return s.replace("z", "y");
            case 4: return s.replace("z", "yy");
            case 5: return s.replace("zz", "");
            case 6: return s.replace("a", "a");
            case 7: return s.replace("a1", "a1");
            case 8: return s.replace("a1", "");
            case 9: return s.replace("a", "");
            case 10: return s.replace("a1b2c3", "a");
            case 11: return s.replace("\u4e00", "\u4e00");
            case 12: return s.replace("", "-");
            case 13: return s.toUpperCase();
            case 14: return s.toLowerCase();
            case 15: return s.concat("");
            case 16: return "".concat(s);
            case 17: return s.substring(0);
            case 18: return s.substring(0, s.length());
            case 19: return s.substring(s.length());
            case 20: return s.substring(0, s.length() / 2);
            case 21: return (String) s.subSequence(0, s.length());
            case 22: return s.trim();
            case 23: return s.strip();
            case 24: return s.stripLeading();
            case 25: return s.stripTrailing();
            case 26: return s.repeat(0);
            case 27: return s.repeat(1);
            case 28: return s.repeat(2);
            case 29: return s.toString();
            case 30: return String.valueOf((Object) s);
            case 31: return java.util.Objects.toString(s);
            default: return new String(s);
        }
    }

    public static void main(String[] args) {
        for (int text = 0; text < 2 * TEXTS.length; text++)
            for (int method = 0; method < METHODS; method++) System.out.println(text + " " + method + " " + told(text, method));
    }
}
