package fixture;

import java.util.function.IntConsumer;

public final class Methods {
    public static int a(int input, int[] state) {
        b(input);
        state[0]++;
        return input;
    }
    public static int b(int input) {
        System.err.println("FIXTURE-BODY b(I)I");
        return input + 3;
    }
    public static int c(int input, IntConsumer callback) {
        callback.accept(input);
        if (input == 1) {
            callback.accept(input);
            return input + 1;
        }
        return input;
    }
    public static int d(int input) { return input + 4; }
}
