import org.springframework.core.env.Profiles;
import java.util.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        String[] inputs = {"dev &","& dev","dev & !prod","dev !prod","dev &&& prod"};
        int[] calls = {0};
        try {
            Profiles p = Profiles.of(inputs[q-1]);
            if (q == 4) return "" + p.matches(n -> { calls[0]++; return false; });
            if (q == 5) return "" + p.matches(n -> n.equals("dev") || n.equals("prod"));
            return p.matches("dev"::equals) + "," + p.matches(n -> false) + (q == 3 ? "," + p.matches(n -> n.equals("dev") || n.equals("prod")) : "");
        } catch (IllegalArgumentException ex) { return "rejected," + calls[0]; }
    }
}
