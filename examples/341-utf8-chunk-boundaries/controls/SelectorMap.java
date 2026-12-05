package chunks;
public final class SelectorMap {
    public static void main(String[] args) {
        for (int code = 0; code < 5578; code++) {
            Inputs.Input in = Inputs.at(code);
            System.out.println(code + " " + java.util.HexFormat.of().formatHex(in.bytes()) + " " + in.cuts());
        }
    }
}
