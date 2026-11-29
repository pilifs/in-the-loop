package fixture;

import java.util.function.IntConsumer;

public final class Methods {
    public static int a(int input, int[] state) {
        b(input);
        return input;
    }
    public static int b(int input) {
        System.err.println("FIXTURE-BODY b(I)I");
        return input;
    }
    public static int c(int input, IntConsumer callback) {
        callback.accept(input);
        return input;
    }
    public static int d(int input) { return input; }
}
