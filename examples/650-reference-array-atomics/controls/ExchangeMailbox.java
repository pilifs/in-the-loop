import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class ExchangeMailbox {
    private static final VarHandle ELEMENT = MethodHandles.arrayElementVarHandle(Object[].class);

    static String take(Object[] cells) {
        String saved = (String) ELEMENT.getAndSet(cells, 1, (Object) null);
        return saved;
    }

    static boolean offer(Object[] cells, Object value) {
        return ELEMENT.compareAndSet(cells, 1, (Object) null, value);
    }

    private static String identity(Object value, String a) {
        return value == null ? "-" : value == a ? "A" : "B";
    }

    public static void main(String[] args) throws Exception {
        try (var resource = ExchangeMailbox.class.getResourceAsStream("ExchangeMailbox.class")) {
            System.out.println("class=" + HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(resource.readAllBytes())));
        }
        String a = new String("A");
        String b = new String("B");
        Object guard = new Object();
        for (boolean occupied : new boolean[]{false, true}) {
            for (String value : new String[]{a, b}) {
                for (boolean offerFirst : new boolean[]{false, true}) {
                    Object[] cells = {guard, occupied ? a : null, guard};
                    String saved;
                    boolean accepted;
                    if (offerFirst) {
                        accepted = offer(cells, value);
                        saved = take(cells);
                    } else {
                        saved = take(cells);
                        accepted = offer(cells, value);
                    }
                    System.out.printf("%b %s %b %s %b %s %b%n", occupied, identity(value, a), offerFirst,
                            identity(saved, a), accepted, identity(cells[1], a), cells[0] == guard && cells[2] == guard);
                }
            }
        }
        Object[] incompatible = {guard, Integer.valueOf(37), guard};
        try {
            take(incompatible);
            throw new AssertionError("expected a narrowed return to fail");
        } catch (ClassCastException expected) {
            System.out.println("cast-failure cleared=" + (incompatible[1] == null));
        }
    }
}
