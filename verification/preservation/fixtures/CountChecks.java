import fixture.Methods;
import java.util.ArrayList;
import java.util.List;

public final class CountChecks {
    public static void main(String[] args) {
        for (int input = 0; input <= 1; input++) {
            int[] state = {0};
            int first = Methods.a(input, state);
            int second = Methods.a(input, state);
            List<Integer> events = new ArrayList<>();
            int result = Methods.c(input, events::add);
            System.out.printf("[%d,%d,%d,%d,%d]%n", input, first, second, result, events.size());
        }
    }
}
