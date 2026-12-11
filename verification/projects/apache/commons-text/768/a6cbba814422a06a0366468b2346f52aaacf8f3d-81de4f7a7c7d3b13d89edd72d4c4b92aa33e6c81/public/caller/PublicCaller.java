import java.util.Collections;
import org.apache.commons.text.StringSubstitutor;
import org.apache.commons.text.matcher.StringMatcher;

public final class PublicCaller {
    private static final class Predecessor implements StringMatcher {
        int position;
        int lower;
        int upper;

        @Override
        public int isMatch(char[] text, int pos, int lo, int hi) {
            position = pos;
            lower = lo;
            upper = hi;
            return lo < pos && pos < hi && text[pos - 1] == '@' && text[pos] == 'x' ? 1 : 0;
        }

        String observation(int length) {
            return length + " / (" + position + "," + lower + "," + upper + ")";
        }
    }

    public static boolean activePredecessor(int selector) {
        if (selector != 0) {
            throw new IllegalArgumentException("Expected selector zero");
        }
        Predecessor matcher = new Predecessor();
        int length = matcher.isMatch((CharSequence) "z@x!", 2, 1, 3);
        return length == 1 && matcher.position == 2 && matcher.lower == 1 && matcher.upper == 3;
    }

    public static void main(String[] args) {
        System.out.println(activePredecessor(Integer.parseInt(args[0])));
    }

    private static final class LiteralPrefix implements StringMatcher {
        @Override
        public int size() {
            return 2;
        }

        @Override
        public int isMatch(char[] text, int pos, int lo, int hi) {
            return lo <= pos && hi - pos >= 2 && text[pos] == '$' && text[pos + 1] == '{' ? 2 : 0;
        }
    }

    private static String replace(String text) {
        StringSubstitutor sub = new StringSubstitutor(Collections.singletonMap("key", "value"));
        sub.setVariablePrefixMatcher(new LiteralPrefix());
        return sub.replace(text);
    }

    public static String observe(String[] args) throws Exception {
        Predecessor matcher = new Predecessor();
        switch (args[0]) {
        case "match":
            return matcher.observation(matcher.isMatch((CharSequence) "z@x!", 2, 1, 3));
        case "lower-bound":
            return matcher.observation(matcher.isMatch((CharSequence) "z@x!", 2, 2, 3));
        case "array":
            return matcher.observation(matcher.isMatch("z@x!".toCharArray(), 2, 1, 3));
        case "other-predecessor":
            return matcher.observation(matcher.isMatch("z!x!".toCharArray(), 2, 1, 3));
        case "substitution":
            return replace("a ${key} b");
        case "no-prefix":
            return replace("a key b");
        case "exterior-reads":
            return ReadWindow.observe(1, 3);
        case "whole-window":
            return ReadWindow.observe(0, 4);
        case "archive":
            return PackagedMatcherTest.invokeRegression();
        case "archive-control":
            return PackagedMatcherTest.member("StringMatcherFactoryTest.class");
        case "other-member":
            return PackagedMatcherTest.member("StringMatcherOnCharArrayTest.class");
        default:
            throw new IllegalArgumentException(args[0]);
        }
    }
}
