/**
 * One actor compares two equal records. The `equals` the compiler gives a record is a call site bound to method
 * handles, and its first test is `Class.isInstance`, a native method that a handle's linker calls with no Java frame.
 */
public final class RecordEquals {
    record Key(String namespace, Object key) {
    }

    static Key held, asked;
    static boolean equal;

    static void setup() {
        new Key("warm", "W").equals(new Key("warm", "W"));      // the call site is linked before the actor starts
        held = new Key("extensions", "K");
        asked = new Key("extensions", "K");
    }

    static void actor0() {
        equal = asked.equals(held);
    }

    static String observe() {
        return "equal=" + equal;
    }
}
