package claims;

/** What the JDK says of a character, one number a question. A JVM prints its answers, and the interpreter is held to them. */
public final class Characters {
    static final int QUESTIONS = 15;

    static int answer(int question, int unit) {
        char c = (char) unit, other = (char) (unit ^ 0x20);
        switch (question) {
            case 0: return Character.isDigit(c) ? 1 : 0;
            case 1: return Character.isLetter(c) ? 1 : 0;
            case 2: return Character.isLetterOrDigit(c) ? 1 : 0;
            case 3: return Character.isAlphabetic(c) ? 1 : 0;
            case 4: return Character.isWhitespace(c) ? 1 : 0;
            case 5: return Character.isSpaceChar(c) ? 1 : 0;
            case 6: return Character.isUpperCase(c) ? 1 : 0;
            case 7: return Character.isLowerCase(c) ? 1 : 0;
            case 8: return Character.toUpperCase(c);
            case 9: return Character.toLowerCase(c);
            case 10: return Character.getNumericValue(c);
            case 11: return Character.digit(c, 16) + 100 * Character.digit(c, 37) + 10000 * Character.forDigit(unit, 36) + Character.forDigit(1, unit);
            case 12: return ("" + c).equalsIgnoreCase("" + other) ? 1 : 0;
            case 13: return ("a" + c).compareToIgnoreCase("A" + other + "b");
            default: return ("" + c).compareToIgnoreCase("\u00b5");
        }
    }

    /** Every unit below U+0100, then some past it: an Arabic digit, two letters that fold among the ones below, a Greek and a new one. */
    static int unit(int i) {
        return i < 256 ? i : new int[] {0x667, 0x212A, 0x130, 0x3BC, 0xA7CB, 0x100}[i - 256];
    }

    public static void main(String[] args) {
        StringBuilder out = new StringBuilder();
        for (int question = 0; question < QUESTIONS; question++)
            for (int i = 0; i < 262; i++) out.append(question).append(' ').append(unit(i)).append(' ').append(answer(question, unit(i))).append('\n');
        System.out.print(out);
    }
}
